from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from decimal import Decimal, ROUND_HALF_UP
from app.models.expense import Expense, ExpenseSplit
from app.models.group import Group, GroupMember
from app.models.user import User
from app.schemas.expense import ExpenseCreate
from fastapi import HTTPException


def create_expense(db: Session, data: ExpenseCreate) -> Expense:
    # Validate group exists
    group = db.query(Group).filter(Group.id == data.group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail=f"Group with id {data.group_id} not found")

    # Validate payer exists
    payer = db.query(User).filter(User.id == data.paid_by).first()
    if not payer:
        raise HTTPException(status_code=404, detail=f"User with id {data.paid_by} not found")

    # Validate payer is a group member
    payer_membership = db.query(GroupMember).filter(
        GroupMember.group_id == data.group_id,
        GroupMember.user_id == data.paid_by
    ).first()
    if not payer_membership:
        raise HTTPException(status_code=400, detail=f"Payer '{payer.name}' is not a member of this group")

    # ── Concurrency Fix 1: Idempotency Key Check ────────────────────────────
    # If the client sends an idempotency_key we've already seen,
    # return the existing expense instead of creating a duplicate.
    if data.idempotency_key:
        existing = db.query(Expense).filter(
            Expense.idempotency_key == data.idempotency_key
        ).first()
        if existing:
            return existing  # Silently return the already-created expense

    # ── Concurrency Fix 2: Lock group members snapshot with SELECT FOR UPDATE ─
    # We lock the group_members rows for this group before reading them.
    # Any concurrent request trying to ADD a member to this group will WAIT
    # until our transaction commits. This guarantees the member list we split
    # against cannot change mid-transaction.
    members = (
        db.query(GroupMember)
        .filter(GroupMember.group_id == data.group_id)
        .with_for_update()   # <-- ROW-LEVEL LOCK
        .all()
    )

    if not members:
        raise HTTPException(status_code=400, detail="Group has no members")

    # Create the expense
    expense = Expense(
        group_id=data.group_id,
        paid_by=data.paid_by,
        amount=data.amount,
        description=data.description,
        category=data.category or "General",
        idempotency_key=data.idempotency_key
    )
    db.add(expense)
    db.flush()  # Get the expense ID without committing

    # Determine splits using the LOCKED member snapshot
    if data.splits:
        _validate_and_create_custom_splits(db, expense, data, payer, members)
    else:
        _create_equal_splits(db, expense, data.paid_by, members)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # ── Handles the race where two identical idempotency_keys commit simultaneously
        # One wins, one hits the UNIQUE constraint — we return 409 Conflict
        raise HTTPException(
            status_code=409,
            detail="Duplicate request detected. This expense was already recorded."
        )

    db.refresh(expense)
    return expense


def _create_equal_splits(db: Session, expense: Expense, payer_id: int, members: list):
    """Split equally using the pre-locked member snapshot."""
    member_ids = [m.user_id for m in members]
    num_members = len(member_ids)

    per_person = (Decimal(str(expense.amount)) / num_members).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    for user_id in member_ids:
        if user_id == payer_id:
            continue  # Payer doesn't owe themselves
        split = ExpenseSplit(
            expense_id=expense.id,
            user_id=user_id,
            amount_owed=per_person
        )
        db.add(split)


def _validate_and_create_custom_splits(db: Session, expense: Expense, data: ExpenseCreate, payer: User, members: list):
    total_split = sum(s.amount for s in data.splits)
    if total_split != data.amount:
        raise HTTPException(
            status_code=400,
            detail=f"Split amounts ({total_split}) must equal total expense amount ({data.amount})"
        )

    member_ids = {m.user_id for m in members}

    for split_input in data.splits:
        if split_input.user_id not in member_ids:
            raise HTTPException(
                status_code=400,
                detail=f"User id {split_input.user_id} is not a member of this group"
            )
        if split_input.user_id == data.paid_by:
            continue  # Payer doesn't owe themselves
        split = ExpenseSplit(
            expense_id=expense.id,
            user_id=split_input.user_id,
            amount_owed=split_input.amount
        )
        db.add(split)


def get_group_expenses(db: Session, group_id: int):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail=f"Group with id {group_id} not found")

    expenses = db.query(Expense).filter(Expense.group_id == group_id) \
        .order_by(Expense.created_at.desc()).all()

    result = []
    for exp in expenses:
        payer = db.query(User).filter(User.id == exp.paid_by).first()
        result.append({
            "id": exp.id,
            "description": exp.description,
            "amount": exp.amount,
            "paid_by": payer.name if payer else "Unknown",
            "category": exp.category,
            "created_at": exp.created_at
        })
    return result

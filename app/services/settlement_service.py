from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from decimal import Decimal
from app.models.settlement import Settlement
from app.models.group import Group, GroupMember
from app.models.user import User
from app.models.expense import Expense, ExpenseSplit
from app.schemas.settlement import SettlementCreate
from fastapi import HTTPException


def create_settlement(db: Session, data: SettlementCreate) -> dict:
    # Validate group
    group = db.query(Group).filter(Group.id == data.group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail=f"Group with id {data.group_id} not found")

    # Validate payer and payee exist
    payer = db.query(User).filter(User.id == data.payer_id).first()
    if not payer:
        raise HTTPException(status_code=404, detail=f"Payer with id {data.payer_id} not found")

    payee = db.query(User).filter(User.id == data.payee_id).first()
    if not payee:
        raise HTTPException(status_code=404, detail=f"Payee with id {data.payee_id} not found")

    if data.payer_id == data.payee_id:
        raise HTTPException(status_code=400, detail="Payer and payee cannot be the same person")

    # Both must be group members
    for uid, name in [(data.payer_id, payer.name), (data.payee_id, payee.name)]:
        member = db.query(GroupMember).filter(
            GroupMember.group_id == data.group_id,
            GroupMember.user_id == uid
        ).first()
        if not member:
            raise HTTPException(status_code=400, detail=f"'{name}' is not a member of this group")

    # ── Concurrency Fix 1: Idempotency Key Check ────────────────────────────
    if data.idempotency_key:
        existing = db.query(Settlement).filter(
            Settlement.idempotency_key == data.idempotency_key
        ).first()
        if existing:
            return {
                "id": existing.id,
                "payer": payer.name,
                "payee": payee.name,
                "amount": existing.amount,
                "note": existing.note,
                "settled_at": existing.settled_at,
                "message": "Already settled (idempotent response)"
            }

    # ── Concurrency Fix 3: SELECT FOR UPDATE — Pessimistic Locking ──────────
    # We lock the expense_splits rows where this user owes the payee.
    # Why: Two simultaneous settlement requests for the same debt would both
    # read the same outstanding balance, both think the full amount is valid,
    # and both commit — resulting in over-settlement (paying twice).
    #
    # with_for_update() translates to:
    #   SELECT * FROM expense_splits WHERE user_id = ? FOR UPDATE
    #
    # The first request gets the lock and proceeds.
    # The second request WAITS at this line until the first commits.
    # After the first commits, the second reads the updated balance,
    # sees the debt is already cleared, and can reject or adjust.
    outstanding_splits = (
        db.query(ExpenseSplit)
        .join(Expense, Expense.id == ExpenseSplit.expense_id)
        .filter(
            Expense.group_id == data.group_id,
            ExpenseSplit.user_id == data.payer_id,
            Expense.paid_by == data.payee_id
        )
        .with_for_update()   # <-- PESSIMISTIC ROW LOCK
        .all()
    )

    # Calculate total outstanding debt from payer → payee
    total_owed = sum(Decimal(str(s.amount_owed)) for s in outstanding_splits)

    # Also subtract already-settled amounts (within this lock)
    from app.models.settlement import Settlement as SettlementModel
    already_settled = db.query(SettlementModel).filter(
        SettlementModel.group_id == data.group_id,
        SettlementModel.payer_id == data.payer_id,
        SettlementModel.payee_id == data.payee_id,
    ).with_for_update().all()

    total_already_settled = sum(Decimal(str(s.amount)) for s in already_settled)
    net_owed = total_owed - total_already_settled

    # Guard: cannot settle more than what is actually owed
    if Decimal(str(data.amount)) > net_owed + Decimal("0.01"):  # 0.01 tolerance for rounding
        raise HTTPException(
            status_code=400,
            detail=f"{payer.name} only owes {payee.name} ₹{net_owed:.2f}, "
                   f"but tried to settle ₹{data.amount}"
        )

    settlement = Settlement(
        group_id=data.group_id,
        payer_id=data.payer_id,
        payee_id=data.payee_id,
        amount=data.amount,
        note=data.note,
        idempotency_key=data.idempotency_key
    )
    db.add(settlement)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Duplicate settlement detected. This payment was already recorded."
        )

    db.refresh(settlement)

    return {
        "id": settlement.id,
        "payer": payer.name,
        "payee": payee.name,
        "amount": settlement.amount,
        "note": settlement.note,
        "settled_at": settlement.settled_at
    }

from sqlalchemy.orm import Session
from decimal import Decimal
from collections import defaultdict
from app.models.expense import Expense, ExpenseSplit
from app.models.group import GroupMember
from app.models.user import User
from app.models.settlement import Settlement


def get_balances(db: Session, group_id: int = None):
    """
    Calculate net balances across all groups (or a specific group).
    
    Logic:
    - For every ExpenseSplit, the user owes `amount_owed` to the payer.
    - For every Settlement, reduce the debt from payer → payee.
    - Net the debts: if A owes B ₹400 and B owes A ₹100, result is A owes B ₹300.
    """

    # Raw debts: debt[debtor_id][creditor_id] = total_owed
    debt: dict = defaultdict(lambda: defaultdict(Decimal))

    # Build query
    query = db.query(ExpenseSplit).join(Expense, Expense.id == ExpenseSplit.expense_id)
    if group_id:
        query = query.filter(Expense.group_id == group_id)

    splits = query.all()

    for split in splits:
        expense = split.expense
        debtor_id = split.user_id
        creditor_id = expense.paid_by
        if debtor_id != creditor_id:
            debt[debtor_id][creditor_id] += Decimal(str(split.amount_owed))

    # Apply settlements
    settlement_query = db.query(Settlement)
    if group_id:
        settlement_query = settlement_query.filter(Settlement.group_id == group_id)
    settlements = settlement_query.all()

    for s in settlements:
        debt[s.payer_id][s.payee_id] -= Decimal(str(s.amount))

    # Net the debts: simplify A↔B pairs
    user_ids = set(list(debt.keys()) + [uid for d in debt.values() for uid in d.keys()])

    netted: dict = defaultdict(lambda: defaultdict(Decimal))
    processed_pairs = set()

    for a in user_ids:
        for b in user_ids:
            if a == b or (a, b) in processed_pairs or (b, a) in processed_pairs:
                continue
            processed_pairs.add((a, b))

            a_owes_b = debt[a][b]
            b_owes_a = debt[b][a]
            net = a_owes_b - b_owes_a

            if net > 0:
                netted[a][b] = net
            elif net < 0:
                netted[b][a] = -net

    # Build response with names
    result = {}
    for debtor_id, creditors in netted.items():
        debtor = db.query(User).filter(User.id == debtor_id).first()
        if not debtor:
            continue
        owes = {}
        for creditor_id, amount in creditors.items():
            if amount > 0:
                creditor = db.query(User).filter(User.id == creditor_id).first()
                if creditor:
                    owes[creditor.name] = amount
        if owes:
            result[debtor.name] = {"owes": owes}

    return result


def get_smart_settlement_suggestions(db: Session, group_id: int):
    """
    Product Enhancement: Smart settlement suggestions.
    Uses a greedy algorithm to minimize the number of transactions needed
    to settle all debts within a group.
    """
    balances_raw = get_balances(db, group_id=group_id)

    # Convert name-based result to net balance per user
    # net_balance > 0 means user is owed money, < 0 means user owes money
    net: dict = defaultdict(Decimal)

    for debtor_name, data in balances_raw.items():
        for creditor_name, amount in data["owes"].items():
            net[debtor_name] -= amount
            net[creditor_name] += amount

    creditors = sorted([(name, bal) for name, bal in net.items() if bal > 0], key=lambda x: -x[1])
    debtors = sorted([(name, -bal) for name, bal in net.items() if bal < 0], key=lambda x: -x[1])

    suggestions = []
    i, j = 0, 0

    while i < len(debtors) and j < len(creditors):
        debtor, debt_amt = debtors[i]
        creditor, credit_amt = creditors[j]

        settle_amt = min(debt_amt, credit_amt).quantize(Decimal("0.01"))

        if settle_amt > 0:
            suggestions.append({
                "from": debtor,
                "to": creditor,
                "amount": settle_amt
            })

        debt_amt -= settle_amt
        credit_amt -= settle_amt

        debtors[i] = (debtor, debt_amt)
        creditors[j] = (creditor, credit_amt)

        if debt_amt == 0:
            i += 1
        if credit_amt == 0:
            j += 1

    return suggestions

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import balance_service
from typing import Optional

router = APIRouter(prefix="/balances", tags=["Balances"])


@router.get("")
def get_balances(group_id: Optional[int] = Query(None, description="Filter by group ID"), db: Session = Depends(get_db)):
    """
    Returns net balances between users.
    Optionally filter by group_id.
    """
    return balance_service.get_balances(db, group_id=group_id)


@router.get("/suggestions")
def get_settlement_suggestions(group_id: int = Query(..., description="Group ID to get suggestions for"), db: Session = Depends(get_db)):
    """
    Product Enhancement: Smart settlement suggestions.
    Returns the minimum number of transactions to settle all debts in a group.
    """
    suggestions = balance_service.get_smart_settlement_suggestions(db, group_id=group_id)
    return {
        "group_id": group_id,
        "suggestions": suggestions,
        "total_transactions": len(suggestions)
    }

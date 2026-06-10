from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.expense import ExpenseCreate, ExpenseResponse
from app.services import expense_service
from typing import List

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.post("", status_code=201)
def add_expense(data: ExpenseCreate, db: Session = Depends(get_db)):
    expense = expense_service.create_expense(db, data)
    return {
        "id": expense.id,
        "description": expense.description,
        "amount": expense.amount,
        "group_id": expense.group_id,
        "category": expense.category,
        "message": "Expense recorded and splits calculated successfully"
    }


@router.get("/groups/{group_id}", response_model=List[ExpenseResponse])
def list_expenses(group_id: int, db: Session = Depends(get_db)):
    return expense_service.get_group_expenses(db, group_id)

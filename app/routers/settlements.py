from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.settlement import SettlementCreate
from app.services import settlement_service

router = APIRouter(prefix="/settlements", tags=["Settlements"])


@router.post("", status_code=201)
def settle(data: SettlementCreate, db: Session = Depends(get_db)):
    """
    Record a payment settlement between two users in a group.
    This reduces the outstanding balance accordingly.
    """
    return settlement_service.create_settlement(db, data)

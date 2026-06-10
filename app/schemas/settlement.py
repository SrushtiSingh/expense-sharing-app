from pydantic import BaseModel, field_validator
from datetime import datetime
from typing import Optional
from decimal import Decimal


class SettlementCreate(BaseModel):
    group_id: int
    payer_id: int
    payee_id: int
    amount: Decimal
    note: Optional[str] = None
    # ── Concurrency: optional idempotency key ──────────────────────────────
    idempotency_key: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("Settlement amount must be greater than 0")
        return v


class SettlementResponse(BaseModel):
    id: int
    payer: str
    payee: str
    amount: Decimal
    note: Optional[str] = None
    settled_at: datetime

    model_config = {"from_attributes": True}

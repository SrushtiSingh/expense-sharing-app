from pydantic import BaseModel, field_validator
from datetime import datetime
from typing import Optional, List
from decimal import Decimal


class ExpenseSplitInput(BaseModel):
    user_id: int
    amount: Decimal


class ExpenseCreate(BaseModel):
    group_id: int
    paid_by: int
    amount: Decimal
    description: str
    category: Optional[str] = "General"
    splits: Optional[List[ExpenseSplitInput]] = None
    # ── Concurrency: optional idempotency key from client ──────────────────
    # Client should generate a UUID per submission attempt (e.g. uuid4()).
    # Send the same key on retries. Server will return the original response.
    idempotency_key: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        return v

    @field_validator("description")
    @classmethod
    def description_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("Description must not be empty")
        return v.strip()


class ExpenseResponse(BaseModel):
    id: int
    description: str
    amount: Decimal
    paid_by: str
    category: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

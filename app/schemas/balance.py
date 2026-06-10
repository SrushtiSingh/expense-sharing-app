from pydantic import BaseModel
from typing import Dict
from decimal import Decimal


class UserBalance(BaseModel):
    owes: Dict[str, Decimal] = {}


class BalanceResponse(BaseModel):
    balances: Dict[str, UserBalance]

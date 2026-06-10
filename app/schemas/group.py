from pydantic import BaseModel, field_validator
from datetime import datetime
from typing import Optional, List


class GroupCreate(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("Group name must not be empty")
        return v.strip()


class GroupResponse(BaseModel):
    id: int
    name: str
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AddMemberRequest(BaseModel):
    group_id: int
    user_id: int


class GroupMemberResponse(BaseModel):
    id: int
    name: str

    model_config = {"from_attributes": True}

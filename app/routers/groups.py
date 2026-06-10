from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.group import GroupCreate, GroupResponse, AddMemberRequest, GroupMemberResponse
from app.services import group_service
from typing import List

router = APIRouter(prefix="/groups", tags=["Groups"])


@router.post("", response_model=GroupResponse, status_code=201)
def create_group(data: GroupCreate, db: Session = Depends(get_db)):
    return group_service.create_group(db, data)


@router.post("/members", status_code=201)
def add_member(data: AddMemberRequest, db: Session = Depends(get_db)):
    member = group_service.add_member(db, data)
    return {"message": "Member added successfully", "group_id": data.group_id, "user_id": data.user_id}


@router.get("/{group_id}/members", response_model=List[GroupMemberResponse])
def list_members(group_id: int, db: Session = Depends(get_db)):
    return group_service.get_group_members(db, group_id)

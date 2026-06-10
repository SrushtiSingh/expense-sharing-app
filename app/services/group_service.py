from sqlalchemy.orm import Session
from app.models.group import Group, GroupMember
from app.models.user import User
from app.schemas.group import GroupCreate, AddMemberRequest
from fastapi import HTTPException


def create_group(db: Session, data: GroupCreate) -> Group:
    group = Group(name=data.name)
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


def add_member(db: Session, data: AddMemberRequest) -> GroupMember:
    # Validate group exists
    group = db.query(Group).filter(Group.id == data.group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail=f"Group with id {data.group_id} not found")

    # Validate user exists
    user = db.query(User).filter(User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User with id {data.user_id} not found")

    # Check if already a member
    existing = db.query(GroupMember).filter(
        GroupMember.group_id == data.group_id,
        GroupMember.user_id == data.user_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"User '{user.name}' is already a member of group '{group.name}'")

    member = GroupMember(group_id=data.group_id, user_id=data.user_id)
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


def get_group_members(db: Session, group_id: int):
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail=f"Group with id {group_id} not found")

    members = db.query(User).join(GroupMember, GroupMember.user_id == User.id)\
        .filter(GroupMember.group_id == group_id).all()
    return members

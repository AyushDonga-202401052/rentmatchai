import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.db.models import Property, User, UserRole
from app.schemas.admin import (
    AdminProperty,
    AdminPropertyPage,
    AdminUser,
    AdminUserPage,
)
from app.services.account import delete_user_account

router = APIRouter()


@router.get("/users", response_model=AdminUserPage)
def list_users(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminUserPage:
    total = db.query(User).count()
    users = (
        db.query(User)
        .order_by(User.created_at.desc(), User.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    roles_by_user: dict[uuid.UUID, str] = {}
    if users:
        role_rows = (
            db.query(UserRole.user_id, UserRole.role)
            .filter(UserRole.user_id.in_([user.id for user in users]))
            .order_by(UserRole.role)
            .all()
        )
        for user_id, role in role_rows:
            roles_by_user.setdefault(user_id, role)

    return AdminUserPage(
        items=[
            AdminUser(
                id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                email=user.email,
                role=roles_by_user.get(user.id),
                is_active=user.is_active,
                created_at=user.created_at,
            )
            for user in users
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Permanently delete a user account and its owned listings."""
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own admin account.",
        )
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    delete_user_account(db, target_user)
    db.commit()
    return None


@router.delete("/properties/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(
    property_id: uuid.UUID,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Permanently delete a property listing as an administrator."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    db.delete(prop)
    db.commit()
    return None


@router.get("/properties", response_model=AdminPropertyPage)
def list_properties(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> AdminPropertyPage:
    query = db.query(Property, User).join(User, Property.owner_id == User.id)
    total = query.count()
    rows = (
        query.order_by(Property.created_at.desc(), Property.id)
        .offset(skip)
        .limit(limit)
        .all()
    )

    return AdminPropertyPage(
        items=[
            AdminProperty(
                id=property_.id,
                title=property_.title,
                property_type=property_.property_type,
                locality=property_.locality,
                city=property_.city,
                state=property_.state,
                monthly_rent=property_.monthly_rent,
                owner_name=" ".join(
                    part for part in (owner.first_name, owner.last_name) if part
                ),
                status=property_.status,
                created_at=property_.created_at,
            )
            for property_, owner in rows
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Permanently delete a user account and its owned listings."""
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own admin account.",
        )
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    delete_user_account(db, target_user)
    db.commit()
    return None


@router.delete("/properties/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(
    property_id: uuid.UUID,
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Permanently delete a property listing as an administrator."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    db.delete(prop)
    db.commit()
    return None

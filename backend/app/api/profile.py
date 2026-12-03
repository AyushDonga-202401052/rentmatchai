import re
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import (
    get_password_hash,
    validate_password_policy,
    verify_password,
)
from app.api.deps import get_current_user
from app.db.models import User, UserRole, RentalPreference
from app.schemas.user import UserResponse
from app.schemas.profile import ProfileUpdate, PreferenceBase, PreferenceResponse, PasswordChange, MessageResponse
from app.services.account import delete_user_account
from app.services.email import format_user_name, send_password_changed_email

router = APIRouter()

@router.get("/", response_model=UserResponse)
def get_profile(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    role = db.query(UserRole.role).filter(UserRole.user_id == current_user.id).first()
    return {
        **UserResponse.model_validate(current_user).model_dump(),
        "role": role[0] if role else None,
    }

@router.put("/", response_model=UserResponse)
def update_profile(profile_in: ProfileUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    role_row = db.query(UserRole.role).filter(UserRole.user_id == current_user.id).first()
    is_landlord = bool(role_row and role_row[0] == "landlord")

    if profile_in.first_name and profile_in.first_name.strip():
        current_user.first_name = profile_in.first_name.strip()
    if profile_in.last_name is not None:
        current_user.last_name = profile_in.last_name.strip()
    if profile_in.phone is not None:
        cleaned_phone = profile_in.phone.strip()
        if is_landlord and len(re.sub(r"\D", "", cleaned_phone)) < 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Landlord accounts require a valid phone number (at least 10 digits).",
            )
        current_user.phone = cleaned_phone or None

    db.commit()
    db.refresh(current_user)
    return {
        **UserResponse.model_validate(current_user).model_dump(),
        "role": role_row[0] if role_row else None,
    }

@router.post("/change-password", response_model=MessageResponse)
def change_password(
    data: PasswordChange,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the logged-in user's password. Requires the current password."""
    if not current_user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account signs in with Google and has no password to change.",
        )
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    policy_error = validate_password_policy(data.new_password)
    if policy_error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=policy_error,
        )
    if data.new_password == data.current_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    current_user.password_hash = get_password_hash(data.new_password)
    current_user.updated_at = func.now()
    db.commit()

    role_row = db.query(UserRole.role).filter(UserRole.user_id == current_user.id).first()
    background_tasks.add_task(
        send_password_changed_email,
        current_user.email,
        format_user_name(current_user.first_name, current_user.last_name),
        role_row[0] if role_row else "tenant",
    )
    return {"message": "Password changed successfully."}

@router.get("/preferences", response_model=PreferenceResponse)
def get_preferences(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    pref = db.query(RentalPreference).filter(RentalPreference.user_id == current_user.id).first()
    if not pref:
        return PreferenceResponse()
    return pref

@router.put("/preferences", response_model=PreferenceResponse)
def update_preferences(pref_in: PreferenceBase, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    pref = db.query(RentalPreference).filter(RentalPreference.user_id == current_user.id).first()
    budget_min = (
        pref_in.budget_min
        if pref_in.budget_min is not None
        else (pref.budget_min if pref else None)
    )
    budget_max = (
        pref_in.budget_max
        if pref_in.budget_max is not None
        else (pref.budget_max if pref else None)
    )
    if budget_min is not None and budget_max is not None and budget_min > budget_max:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Minimum budget cannot be more than maximum budget.",
        )

    if not pref:
        pref = RentalPreference(user_id=current_user.id)
        db.add(pref)
    
    if pref_in.property_type is not None: pref.property_type = pref_in.property_type
    if pref_in.budget_min is not None: pref.budget_min = pref_in.budget_min
    if pref_in.budget_max is not None: pref.budget_max = pref_in.budget_max
    if pref_in.city is not None: pref.city = pref_in.city
    if pref_in.furnishing_status is not None: pref.furnishing_status = pref_in.furnishing_status
    
    db.commit()
    db.refresh(pref)
    return pref


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Permanently delete the authenticated tenant or landlord account."""
    is_admin = (
        db.query(UserRole)
        .filter(UserRole.user_id == current_user.id, UserRole.role == "admin")
        .first()
        is not None
    )
    if is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin accounts cannot be self-deleted.",
        )

    delete_user_account(db, current_user)
    db.commit()
    return None
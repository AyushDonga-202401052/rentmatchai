from datetime import datetime, timedelta, timezone
import logging
import secrets
from typing import Literal
import socket
import urllib3.util.connection as urllib3_conn

# Force IPv4 socket connection to prevent IPv6 DNS/connect timeouts when validating Google tokens
urllib3_conn.allowed_gai_family = lambda: socket.AF_INET

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import select, func, update

from requests.adapters import HTTPAdapter
from google.auth.exceptions import GoogleAuthError, TransportError
from google.oauth2 import id_token
from google.auth.transport import requests

class TimeoutHTTPAdapter(HTTPAdapter):
    def send(self, request, **kwargs):
        kwargs.setdefault('timeout', 10)
        return super().send(request, **kwargs)

# Import your database connection and security logic
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_password_hash,
    hash_otp,
    validate_password_policy,
    verify_otp_hash,
    verify_password,
)

# Import your partner's models and your schemas
from app.db.models import EmailVerificationOtp, PasswordResetOtp, User, UserRole
from app.schemas.user import UserCreate, UserResponse
from app.schemas.auth import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    SendEmailOtpRequest,
    Token,
    VerifyOtpRequest,
    VerifyOtpResponse,
)
from app.schemas.profile import MessageResponse
from app.services.email import (
    EmailDeliveryError,
    format_user_name,
    send_email_verification_otp_email,
    send_password_changed_email,
    send_password_reset_otp_email,
    send_welcome_email,
)

router = APIRouter()
logger = logging.getLogger(__name__)


class GoogleAuthRequest(BaseModel):
    token: str
    role: Literal["tenant", "landlord"] = "tenant"
    mode: Literal["signin", "signup"] = "signin"


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    user_in: UserCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    policy_error = validate_password_policy(user_in.password)
    if policy_error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=policy_error,
        )

    normalized_email = user_in.email.strip().lower()

    # 1. Check if email already exists using the lowercase index
    stmt = select(User).where(func.lower(User.email) == normalized_email)
    existing_user = db.execute(stmt).scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="A user with this email already exists.",
        )

    # 2. Require a verified, unexpired email OTP before allowing account creation
    now = datetime.now(timezone.utc)
    otp_record = _verify_active_otp_or_raise(
        db,
        EmailVerificationOtp,
        normalized_email,
        user_in.otp.strip(),
        now,
        purpose="signup",
    )
    if not otp_record.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please verify your email OTP before creating an account.",
        )

    # 3. Create the User record matching schema columns
    db_user = User(
        email=normalized_email,
        password_hash=get_password_hash(user_in.password),
        first_name=user_in.first_name.strip(),
        last_name=user_in.last_name.strip(),
        phone=user_in.phone.strip() if user_in.phone else None,
    )
    db.add(db_user)
    db.flush() # Flushes to generate the UUID without fully committing yet

    # 4. Create the Role record in secondary table & consume all open signup OTPs
    db_role = UserRole(
        user_id=db_user.id,
        role=user_in.role
    )
    db.add(db_role)
    db.execute(
        update(EmailVerificationOtp)
        .where(
            EmailVerificationOtp.email == normalized_email,
            EmailVerificationOtp.used_at.is_(None),
        )
        .values(used_at=now)
    )

    # 5. Save atomically
    db.commit()
    db.refresh(db_user)

    background_tasks.add_task(
        send_welcome_email,
        db_user.email,
        format_user_name(db_user.first_name, db_user.last_name),
        user_in.role,
    )

    return db_user


@router.post("/login", response_model=Token)
def login(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    # 1. Find user by email
    stmt = select(User).where(func.lower(User.email) == form_data.username.lower())
    user = db.execute(stmt).scalar_one_or_none()
    
    # 2. Verify existence and password
    if not user or not user.password_hash or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Incorrect email or password"
        )
        
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Inactive user account"
        )
        
    # 3. Generate JWT Token
    access_token = create_access_token(subject=str(user.id))
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/logout")
def logout():
    return {"message": "Successfully logged out. The frontend client must now delete the JWT token from local storage."}

@router.post("/google", response_model=Token)
def google_auth(
    auth_in: GoogleAuthRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    client_id = settings.GOOGLE_CLIENT_ID
    if not client_id:
        raise HTTPException(status_code=500, detail="Server OAuth configuration missing")

    try:
        session = requests.requests.Session()
        session.mount('https://', TimeoutHTTPAdapter())
        req = requests.Request(session=session)
        idinfo = id_token.verify_oauth2_token(
            auth_in.token,
            req,
            client_id
        )
    except TransportError as e:
        logger.warning("Google token verification unavailable: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not reach Google to verify the sign-in. Please try again.",
        ) from e
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired Google token: {str(e)}",
        ) from e
    except GoogleAuthError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired Google token: {str(e)}",
        ) from e
    except Exception as e:
        logger.exception("Unexpected error while verifying Google sign-in")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred while verifying Google sign-in.",
        ) from e

    email = idinfo.get("email")
    google_sub = idinfo.get("sub")
    if (
        not isinstance(email, str)
        or not email.strip()
        or idinfo.get("email_verified") is not True
        or not isinstance(google_sub, str)
        or not google_sub
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google account must have a verified email address",
        )

    user = db.execute(
        select(User).where(User.google_sub == google_sub)
    ).scalar_one_or_none()
    if user is None:
        user = db.execute(
            select(User).where(func.lower(User.email) == email.lower())
        ).scalar_one_or_none()

    if user and user.google_sub and user.google_sub != google_sub:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already linked to another Google account",
        )
    if user and not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )
    if user is None and auth_in.mode == "signin":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "No account found with this Google account. Please create a new account "
                "using the Create Account option."
            ),
        )

    display_name = idinfo.get("name", "")
    name_parts = display_name.split() if isinstance(display_name, str) else []
    first_name = (idinfo.get("given_name") or (name_parts[0] if name_parts else email.split("@", 1)[0]))
    last_name = idinfo.get("family_name") or (" ".join(name_parts[1:]) if len(name_parts) > 1 else "")

    if not user:
        user = User(
            email=email.lower(),
            password_hash=None,
            google_sub=google_sub,
            first_name=first_name.strip()[:100] or "Google",
            last_name=last_name.strip()[:100],
            phone=None,
        )
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role=auth_in.role))
        db.commit()
        db.refresh(user)
        background_tasks.add_task(
            send_welcome_email,
            user.email,
            format_user_name(user.first_name, user.last_name),
            auth_in.role,
        )
    else:
        changed = False
        if not user.google_sub:
            user.google_sub = google_sub
            changed = True
        # If user previously had placeholder "User" as last name, clean it up
        if user.last_name == "User" and (not idinfo.get("family_name") or len(name_parts) <= 1):
            user.last_name = last_name.strip()[:100]
            changed = True
        if changed:
            db.commit()
            db.refresh(user)

    access_token = create_access_token(subject=str(user.id))
    return {"access_token": access_token, "token_type": "bearer"}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _get_latest_active_otp(db: Session, model, normalized_email: str):
    stmt = (
        select(model)
        .where(
            model.email == normalized_email,
            model.used_at.is_(None),
        )
        .order_by(model.created_at.desc())
        .limit(1)
    )
    return db.execute(stmt).scalar_one_or_none()


def _verify_active_otp_or_raise(
    db: Session,
    model,
    normalized_email: str,
    otp: str,
    now: datetime,
    *,
    purpose: str = "",
):
    record = _get_latest_active_otp(db, model, normalized_email)
    if record is None or _as_utc(record.expires_at) <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    if record.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many failed verification attempts. Please request a new code.",
        )

    if not verify_otp_hash(normalized_email, otp, record.otp_hash, purpose=purpose):
        record.attempts += 1
        db.commit()
        if record.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Too many failed verification attempts. Please request a new code.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    return record


def _enforce_otp_resend_cooldown(latest, now: datetime) -> None:
    if latest is not None and _as_utc(latest.expires_at) > now:
        elapsed = (now - _as_utc(latest.created_at)).total_seconds()
        remaining = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed)
        if remaining > 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {remaining}s before requesting a new verification code.",
            )


def _reject_google_only_password_reset(user: User) -> None:
    if user.google_sub and not user.password_hash:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Your account is registered using Google Sign-In. Please continue using "
                "Google to access your account. Password reset is not available for "
                "Google-authenticated accounts."
            ),
        )


@router.post("/send-email-otp", response_model=MessageResponse)
def send_signup_email_otp(payload: SendEmailOtpRequest, db: Session = Depends(get_db)):
    """Generate and email a 6-digit verification OTP before creating a new account."""
    normalized_email = payload.email.strip().lower()
    existing_user = db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    ).scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    latest = _get_latest_active_otp(db, EmailVerificationOtp, normalized_email)
    _enforce_otp_resend_cooldown(latest, now)

    otp = f"{secrets.randbelow(1_000_000):06d}"
    db.execute(
        update(EmailVerificationOtp)
        .where(
            EmailVerificationOtp.email == normalized_email,
            EmailVerificationOtp.used_at.is_(None),
        )
        .values(used_at=now)
    )
    record = EmailVerificationOtp(
        email=normalized_email,
        otp_hash=hash_otp(normalized_email, otp, purpose="signup"),
        expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        created_at=now,
    )
    db.add(record)
    db.flush()

    try:
        send_email_verification_otp_email(
            normalized_email,
            otp,
            settings.OTP_EXPIRE_MINUTES,
            user_name=format_user_name(payload.first_name, payload.last_name),
            role=payload.role,
        )
    except EmailDeliveryError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    db.commit()
    return {"message": "A 6-digit verification code has been sent to your email."}


@router.post("/verify-email-otp", response_model=VerifyOtpResponse)
def verify_signup_email_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    """Verify the 6-digit signup email OTP before completing registration."""
    normalized_email = payload.email.strip().lower()
    now = datetime.now(timezone.utc)
    record = _verify_active_otp_or_raise(
        db,
        EmailVerificationOtp,
        normalized_email,
        payload.otp.strip(),
        now,
        purpose="signup",
    )

    if not record.is_verified:
        record.is_verified = True
        db.commit()

    return {"valid": True, "message": "Email address verified successfully."}


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Generate and email a 6-digit password reset OTP for an active account."""
    normalized_email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    ).scalar_one_or_none()

    generic_response = {
        "message": "If an account exists for this email, a 6-digit verification code has been sent."
    }
    if not user or not user.is_active:
        return generic_response
    _reject_google_only_password_reset(user)

    now = datetime.now(timezone.utc)
    latest = _get_latest_active_otp(db, PasswordResetOtp, normalized_email)
    _enforce_otp_resend_cooldown(latest, now)

    otp = f"{secrets.randbelow(1_000_000):06d}"

    # Retire prior unused OTPs so only the latest code remains active.
    db.execute(
        update(PasswordResetOtp)
        .where(
            PasswordResetOtp.user_id == user.id,
            PasswordResetOtp.used_at.is_(None),
        )
        .values(used_at=now)
    )
    record = PasswordResetOtp(
        user_id=user.id,
        email=normalized_email,
        otp_hash=hash_otp(normalized_email, otp),
        expires_at=now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        created_at=now,
    )
    db.add(record)
    db.flush()

    try:
        send_password_reset_otp_email(
            normalized_email,
            otp,
            settings.OTP_EXPIRE_MINUTES,
            user_name=format_user_name(user.first_name, user.last_name),
        )
    except EmailDeliveryError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    db.commit()
    return generic_response


@router.post("/verify-otp", response_model=VerifyOtpResponse)
def verify_password_reset_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    """Verify that the submitted 6-digit OTP matches the active reset request."""
    normalized_email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    ).scalar_one_or_none()
    if user is not None:
        _reject_google_only_password_reset(user)
    now = datetime.now(timezone.utc)
    record = _verify_active_otp_or_raise(db, PasswordResetOtp, normalized_email, payload.otp.strip(), now)

    if not record.is_verified:
        record.is_verified = True
        db.commit()

    return {"valid": True, "message": "Verification code verified."}


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Reset the user's password after verifying the active 6-digit OTP."""
    normalized_email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    ).scalar_one_or_none()
    if user is not None:
        _reject_google_only_password_reset(user)

    policy_error = validate_password_policy(payload.new_password)
    if policy_error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=policy_error,
        )

    now = datetime.now(timezone.utc)
    record = _verify_active_otp_or_raise(db, PasswordResetOtp, normalized_email, payload.otp.strip(), now)

    user = db.get(User, record.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is unavailable for password reset.",
        )
    _reject_google_only_password_reset(user)

    user.password_hash = get_password_hash(payload.new_password)
    user.updated_at = now
    db.execute(
        update(PasswordResetOtp)
        .where(
            PasswordResetOtp.user_id == user.id,
            PasswordResetOtp.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.commit()

    role_row = db.execute(select(UserRole.role).where(UserRole.user_id == user.id)).scalar_one_or_none()
    background_tasks.add_task(
        send_password_changed_email,
        user.email,
        format_user_name(user.first_name, user.last_name),
        role_row or "tenant",
    )
    return {"message": "Password has been reset successfully."}
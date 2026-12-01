from datetime import datetime, timedelta
import hashlib
import hmac
from typing import Optional
from passlib.context import CryptContext
from jose import jwt

from app.core.config import settings

# Read security settings from Pydantic Settings (which loads backend/.env)
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

# Same minimum as registration (UserCreate); bcrypt only uses the first 72 bytes of a password
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72

# Tell Passlib to use the industry-standard bcrypt hashing algorithm
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def validate_password_policy(password: str) -> Optional[str]:
    """Returns a user-facing error message if password violates length limits, else None."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"New password must be at least {MIN_PASSWORD_LENGTH} characters."
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return "New password is too long (maximum 72 characters)."
    return None


def hash_otp(email: str, otp: str, purpose: str = "") -> str:
    """Computes an HMAC-SHA256 digest bound to the normalized email, purpose, and OTP."""
    prefix = f"{purpose}:" if purpose else ""
    payload = f"{prefix}{email.strip().lower()}:{otp.strip()}".encode("utf-8")
    return hmac.new(SECRET_KEY.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_otp_hash(email: str, otp: str, expected_hash: str, purpose: str = "") -> bool:
    """Constant-time verification of a submitted OTP against its stored HMAC digest."""
    return hmac.compare_digest(hash_otp(email, otp, purpose=purpose), expected_hash)

def get_password_hash(password: str) -> str:
    """Hashes a plain text password."""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain text password against the hashed version."""
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(subject: str, expires_delta: Optional[timedelta] = None) -> str:
    """Generates a JWT login token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode = {"exp": expire, "sub": str(subject)}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
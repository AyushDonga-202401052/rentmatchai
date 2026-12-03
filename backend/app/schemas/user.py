import re
import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, model_validator

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    phone: Optional[str] = None
    role: str = Field(default="tenant", pattern="^(tenant|landlord)$")
    otp: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")

    @model_validator(mode="after")
    def validate_landlord_phone(self):
        cleaned_digits = re.sub(r"\D", "", self.phone or "")
        if self.role == "landlord" and len(cleaned_digits) < 10:
            raise ValueError("A valid WhatsApp / phone number (at least 10 digits) is required for landlords.")
        return self

class UserResponse(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: Optional[str] = ""
    email: EmailStr
    phone: Optional[str] = None
    role: Optional[str] = None
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
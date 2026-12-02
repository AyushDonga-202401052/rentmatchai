from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, model_validator

class ProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None

class PreferenceBase(BaseModel):
    property_type: Optional[str] = None
    budget_min: Optional[Decimal] = Field(default=None, ge=0)
    budget_max: Optional[Decimal] = Field(default=None, ge=0)
    city: Optional[str] = None
    furnishing_status: Optional[str] = None

    @model_validator(mode="after")
    def validate_budget_range(self):
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_min > self.budget_max
        ):
            raise ValueError("Minimum budget cannot be more than maximum budget.")
        return self


class PreferenceResponse(PreferenceBase):
    class Config:
        from_attributes = True

class PasswordChange(BaseModel):
    # length/strength rules are checked in the route so the frontend gets one readable message
    current_password: str
    new_password: str

class MessageResponse(BaseModel):
    message: str
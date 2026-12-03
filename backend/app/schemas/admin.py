from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel


class AdminUser(BaseModel):
    id: uuid.UUID
    first_name: str
    last_name: str | None
    email: str
    role: str | None
    is_active: bool
    created_at: datetime


class AdminProperty(BaseModel):
    id: uuid.UUID
    title: str
    property_type: str
    locality: str | None
    city: str
    state: str
    monthly_rent: Decimal
    owner_name: str
    status: str
    created_at: datetime


class AdminUserPage(BaseModel):
    items: list[AdminUser]
    total: int
    skip: int
    limit: int


class AdminPropertyPage(BaseModel):
    items: list[AdminProperty]
    total: int
    skip: int
    limit: int

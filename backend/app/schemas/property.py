from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import List, Literal, Optional
from uuid import UUID
from decimal import Decimal
from datetime import date, datetime
import re

PropertyType = Literal["apartment", "house", "studio", "pg", "room", "other"]
ListingType = Literal["rent", "lease"]
FurnishingStatus = Literal["furnished", "semi-furnished", "unfurnished"]
PropertyStatus = Literal["draft", "published", "rented", "archived"]
PhotoCategory = Literal["all", "washroom", "hall", "kitchen", "outdoor"]


def normalize_amenity_list(values: Optional[List[str]]) -> Optional[List[str]]:
    if values is None:
        return None
    cleaned: List[str] = []
    seen: set[str] = set()
    for raw in values:
        if not isinstance(raw, str):
            continue
        name = re.sub(r"\s+", " ", raw.strip())
        if not name:
            continue
        key = name.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(name[:100])
    return cleaned
def _normalize_postal_code(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class PropertyBase(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    property_type: PropertyType
    listing_type: ListingType = "rent"
    monthly_rent: Decimal = Field(gt=0)
    security_deposit: Optional[Decimal] = Field(default=None, ge=0)
    bedrooms: int = Field(default=1, ge=0, le=32767)
    bathrooms: Decimal = Field(default=Decimal("1.0"), ge=0)
    area_sqft: Optional[Decimal] = Field(default=None, gt=0)
    furnishing_status: Optional[FurnishingStatus] = None
    address_line: Optional[str] = Field(default=None, max_length=255)
    locality: Optional[str] = Field(default=None, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=12)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    available_from: Optional[date] = None

    @field_validator("title", "description", "city", "state")
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field must not be blank.")
        return value

    @field_validator("postal_code")
    @classmethod
    def normalize_postal_code(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_postal_code(value)

    @model_validator(mode="after")
    def validate_coordinate_pair(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be provided together.")
        return self


class ThumbnailUploadResponse(BaseModel):
    id: UUID
    image_url: str
    category: PhotoCategory = "all"
    format: str = "webp"
    width: int
    height: int
    size_bytes: int


class PropertyPhotoItem(BaseModel):
    id: Optional[UUID] = None
    image_url: str
    category: PhotoCategory = "all"
    display_order: int = 0


class PropertyCreate(PropertyBase):
    uploaded_image_id: Optional[UUID] = None
    image_url: Optional[str] = None
    uploaded_photo_ids: List[UUID] = Field(default_factory=list)
    amenities: List[str] = Field(default_factory=list)

    @field_validator("amenities", mode="before")
    @classmethod
    def clean_amenities(cls, value):
        if value is None:
            return []
        return normalize_amenity_list(value) or []


class PropertyUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = Field(default=None, min_length=1)
    property_type: Optional[PropertyType] = None
    listing_type: Optional[ListingType] = None
    monthly_rent: Optional[Decimal] = Field(default=None, gt=0)
    security_deposit: Optional[Decimal] = Field(default=None, ge=0)
    bedrooms: Optional[int] = Field(default=None, ge=0, le=32767)
    bathrooms: Optional[Decimal] = Field(default=None, ge=0)
    area_sqft: Optional[Decimal] = Field(default=None, gt=0)
    furnishing_status: Optional[FurnishingStatus] = None
    address_line: Optional[str] = Field(default=None, max_length=255)
    locality: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, min_length=1, max_length=100)
    state: Optional[str] = Field(default=None, min_length=1, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=12)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    status: Optional[PropertyStatus] = None
    available_from: Optional[date] = None
    uploaded_image_id: Optional[UUID] = None
    image_url: Optional[str] = None
    uploaded_photo_ids: Optional[List[UUID]] = None
    retained_photo_ids: Optional[List[UUID]] = None
    amenities: Optional[List[str]] = None

    @field_validator("amenities", mode="before")
    @classmethod
    def clean_amenities(cls, value):
        return normalize_amenity_list(value)

    @model_validator(mode="before")
    @classmethod
    def reject_null_non_nullable_fields(cls, values):
        if isinstance(values, dict):
            non_nullable_fields = {
                "title",
                "description",
                "property_type",
                "listing_type",
                "monthly_rent",
                "bedrooms",
                "bathrooms",
                "city",
                "state",
                "status",
            }
            for field in non_nullable_fields:
                if field in values and values[field] is None:
                    raise ValueError(f"{field} cannot be null.")
        return values

    @field_validator("title", "description", "city", "state")
    @classmethod
    def reject_blank_text(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and not value.strip():
            raise ValueError("Field must not be blank.")
        return value

    @field_validator("postal_code")
    @classmethod
    def normalize_postal_code(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_postal_code(value)


class PropertyResponse(PropertyBase):
    id: UUID
    owner_id: UUID
    owner_name: Optional[str] = None
    owner_phone: Optional[str] = None
    status: str
    image_url: Optional[str] = None
    gallery_images: List[PropertyPhotoItem] = Field(default_factory=list)
    amenities: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class ShortlistSyncRequest(BaseModel):
    property_ids: List[UUID] = Field(default_factory=list, max_length=200)
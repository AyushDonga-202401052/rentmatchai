from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class ParsedSearchFilters(BaseModel):
    intent: Literal["search", "compare", "rent_trends", "visit_questions"] = "search"
    localities: list[str] = Field(default_factory=list)
    city: Optional[str] = None
    bedrooms: Optional[int] = Field(default=None, ge=0, le=10)
    budget_min: Optional[float] = Field(default=None, ge=0)
    budget_max: Optional[float] = Field(default=None, ge=0)
    furnishing_status: Optional[Literal["furnished", "semi-furnished", "unfurnished"]] = None
    property_type: Optional[Literal["apartment", "house", "studio", "pg", "room", "other"]] = None
    landmark: Optional[str] = None
    property_name: Optional[str] = None
    keywords: list[str] = Field(default_factory=list)

    @field_validator("localities", "keywords", mode="before")
    @classmethod
    def ensure_string_list(cls, value):
        if value is None:
            return []
        if isinstance(value, str):
            return [v.strip() for v in value.split(",") if v.strip()]
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        return []

    @field_validator("furnishing_status", mode="before")
    @classmethod
    def normalize_furnishing(cls, value):
        if not value or not isinstance(value, str):
            return None
        norm = value.strip().lower()
        if "semi" in norm:
            return "semi-furnished"
        if "unfurnished" in norm:
            return "unfurnished"
        if "furnished" in norm:
            return "furnished"
        return None

    @field_validator("property_type", mode="before")
    @classmethod
    def normalize_property_type(cls, value):
        if not value or not isinstance(value, str):
            return None
        norm = value.strip().lower()
        if norm in {"apartment", "flat", "bhk", "penthouse"}:
            return "apartment"
        if norm in {"house", "villa", "independent", "independent floor", "bungalow"}:
            return "house"
        if "studio" in norm:
            return "studio"
        if norm in {"pg", "hostel"}:
            return "pg"
        if "room" in norm:
            return "room"
        if norm == "other":
            return "other"
        return None

    @model_validator(mode="after")
    def validate_budget_range(self):
        if self.budget_min is not None and self.budget_max is not None and self.budget_min > self.budget_max:
            self.budget_min, self.budget_max = self.budget_max, self.budget_min
        return self


class PropertyMatchCard(BaseModel):
    id: str
    title: str
    price: str
    monthly_rent: float
    location: str
    locality: Optional[str] = None
    city: str
    beds: str
    bedrooms: int
    furnishing_status: Optional[str] = None
    property_type: str
    matchScore: int = Field(ge=0, le=100)
    semanticScore: Optional[int] = Field(default=None, ge=0, le=100)
    badge: Optional[str] = None
    match_reasons: list[str] = Field(default_factory=list)


class VisitQuestionCandidate(BaseModel):
    id: str
    title: str
    location: str
    price: str


class VisitQuestionsBlock(BaseModel):
    property_id: Optional[str] = None
    property_title: Optional[str] = None
    shortlisted: bool = False
    questions: list[str] = Field(default_factory=list)
    candidates: list[VisitQuestionCandidate] = Field(default_factory=list)


class SearchMessageResponse(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    timestamp: str
    created_at: datetime
    parsed_filters: Optional[ParsedSearchFilters] = None
    properties: list[PropertyMatchCard] = Field(default_factory=list)
    visit_questions: Optional[VisitQuestionsBlock] = None


class SearchHistoryItemResponse(BaseModel):
    id: UUID
    title: str
    preview_prompt: str
    category: Literal["Today", "Yesterday", "Previous 7 Days", "Older"]
    timestamp: str
    created_at: datetime
    updated_at: datetime


class SearchSessionDetailResponse(SearchHistoryItemResponse):
    messages: list[SearchMessageResponse] = Field(default_factory=list)


class SearchSessionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    preview_prompt: str = Field(..., min_length=1, max_length=2000)

    @field_validator("title", "preview_prompt")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class AISearchQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[UUID] = None
    property_id: Optional[UUID] = None
    min_match_score: int = Field(default=50, ge=0, le=100)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Search query cannot be empty.")
        return cleaned


class AISearchQueryResponse(BaseModel):
    session: SearchHistoryItemResponse
    user_message: SearchMessageResponse
    assistant_message: SearchMessageResponse
    applied_min_match_score: int
    highest_available_score: Optional[int] = None
    suggested_threshold: Optional[int] = None
    suggested_match_count: int = 0

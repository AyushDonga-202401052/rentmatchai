from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


VisitQuestionText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
]


class VisitQuestionGenerationResponse(BaseModel):
    questions: list[Annotated[str, StringConstraints(min_length=15, max_length=250)]] = Field(
        min_length=3,
        max_length=8,
    )


class SaveVisitQuestionsRequest(BaseModel):
    questions: list[VisitQuestionText] = Field(min_length=1, max_length=10)


class SavedVisitQuestionResponse(BaseModel):
    id: UUID
    property_id: UUID
    question_text: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from decimal import Decimal

from app.core.database import get_db
from app.api.deps import get_current_user
from app.db.models import Amenity, Property, PropertyAmenity, SavedVisitQuestion, User
from app.schemas.property import PropertyCreate, PropertyUpdate, PropertyResponse
from app.schemas.visit_questions import (
    SaveVisitQuestionsRequest,
    SavedVisitQuestionResponse,
    VisitQuestionGenerationResponse,
)
from app.services.visit_questions import generate_visit_questions

router = APIRouter()

def _get_property_or_404(property_id: UUID, db: Session) -> Property:
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop


@router.post(
    "/{property_id}/visit-questions/generate",
    response_model=VisitQuestionGenerationResponse,
)
def generate_property_visit_questions(property_id: UUID, db: Session = Depends(get_db)):
    """Generate questions from a public listing without saving them."""
    prop = _get_property_or_404(property_id, db)
    amenities = [
        row[0]
        for row in db.query(Amenity.name)
        .join(PropertyAmenity, PropertyAmenity.amenity_id == Amenity.id)
        .filter(PropertyAmenity.property_id == property_id)
        .all()
    ]
    return generate_visit_questions(prop, amenities)


@router.get(
    "/{property_id}/visit-questions/saved",
    response_model=List[SavedVisitQuestionResponse],
)
def get_saved_visit_questions(
    property_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_property_or_404(property_id, db)
    return (
        db.query(SavedVisitQuestion)
        .filter(
            SavedVisitQuestion.property_id == property_id,
            SavedVisitQuestion.user_id == current_user.id,
        )
        .order_by(SavedVisitQuestion.created_at.asc(), SavedVisitQuestion.id.asc())
        .all()
    )


@router.post(
    "/{property_id}/visit-questions/saved",
    response_model=List[SavedVisitQuestionResponse],
)
def save_visit_questions(
    property_id: UUID,
    request: SaveVisitQuestionsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_property_or_404(property_id, db)
    unique_questions = list(dict.fromkeys(question.strip() for question in request.questions))
    db.execute(
        insert(SavedVisitQuestion)
        .values(
            [
                {
                    "user_id": current_user.id,
                    "property_id": property_id,
                    "question_text": question,
                }
                for question in unique_questions
            ]
        )
        .on_conflict_do_nothing(
            constraint="uq_saved_visit_questions_user_property_text",
        )
    )
    db.commit()
    return (
        db.query(SavedVisitQuestion)
        .filter(
            SavedVisitQuestion.property_id == property_id,
            SavedVisitQuestion.user_id == current_user.id,
        )
        .order_by(SavedVisitQuestion.created_at.asc(), SavedVisitQuestion.id.asc())
        .all()
    )


@router.delete(
    "/{property_id}/visit-questions/saved/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_saved_visit_question(
    property_id: UUID,
    question_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _get_property_or_404(property_id, db)
    question = (
        db.query(SavedVisitQuestion)
        .filter(
            SavedVisitQuestion.id == question_id,
            SavedVisitQuestion.property_id == property_id,
            SavedVisitQuestion.user_id == current_user.id,
        )
        .first()
    )
    if question is None:
        raise HTTPException(status_code=404, detail="Saved visit question not found")
    db.delete(question)
    db.commit()
    return None


@router.get("/", response_model=List[PropertyResponse])
def get_properties(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(10, ge=1, le=100, description="Pagination limit"),
    city: Optional[str] = None,
    property_type: Optional[str] = None,
    budget_min: Optional[Decimal] = None,
    budget_max: Optional[Decimal] = None,
    status: Optional[str] = "published"
):
    """Fetch a list of properties with optional filters and pagination."""
    query = db.query(Property)
    
    if status:
        query = query.filter(Property.status == status)
    if city:
        query = query.filter(Property.city.ilike(f"%{city}%"))
    if property_type:
        query = query.filter(Property.property_type == property_type)
    if budget_min is not None:
        query = query.filter(Property.monthly_rent >= budget_min)
    if budget_max is not None:
        query = query.filter(Property.monthly_rent <= budget_max)
        
    return query.offset(skip).limit(limit).all()

@router.get("/mine", response_model=List[PropertyResponse])
def get_my_properties(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Fetch all listings owned by the authenticated user, regardless of status."""
    return db.query(Property).filter(Property.owner_id == current_user.id).all()

@router.get("/{property_id}", response_model=PropertyResponse)
def get_property(property_id: UUID, db: Session = Depends(get_db)):
    """Fetch a single property by its UUID."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop

@router.post("/", response_model=PropertyResponse, status_code=status.HTTP_201_CREATED)
def create_property(
    property_in: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new property listing. Requires login."""
    new_prop = Property(**property_in.model_dump(), owner_id=current_user.id, status="published")
    db.add(new_prop)
    db.commit()
    db.refresh(new_prop)
    return new_prop

@router.put("/{property_id}", response_model=PropertyResponse)
def update_property(
    property_id: UUID,
    property_in: PropertyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update an existing property listing. Only the owner can do this."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if prop.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to edit this property")
        
    update_data = property_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(prop, key, value)
        
    db.commit()
    db.refresh(prop)
    return prop

@router.delete("/{property_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_property(
    property_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete a property listing. Only the owner can do this."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if prop.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this property")
        
    db.delete(prop)
    db.commit()
    return None
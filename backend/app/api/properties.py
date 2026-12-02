from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID
from decimal import Decimal

from app.core.database import get_db
from app.api.deps import get_current_user
from app.db.models import (
    Amenity,
    Property,
    PropertyAmenity,
    PropertyImage,
    SavedProperty,
    SavedVisitQuestion,
    UploadedImage,
    User,
    UserRole,
)
from app.schemas.property import (
    PropertyCreate,
    PropertyResponse,
    PropertyUpdate,
    ShortlistSyncRequest,
    ThumbnailUploadResponse,
)
from app.schemas.visit_questions import (
    SaveVisitQuestionsRequest,
    SavedVisitQuestionResponse,
    VisitQuestionGenerationResponse,
)
from app.services.images import compress_image_to_webp, to_webp_data_uri
from app.services.visit_questions import generate_visit_questions

router = APIRouter()

def _get_property_or_404(property_id: UUID, db: Session) -> Property:
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return prop


def _is_property_shortlisted(db: Session, user_id: UUID, property_id: UUID) -> bool:
    return (
        db.query(SavedProperty)
        .filter(
            SavedProperty.user_id == user_id,
            SavedProperty.property_id == property_id,
        )
        .first()
        is not None
    )


def _get_shortlist_ids(db: Session, user_id: UUID) -> List[UUID]:
    rows = (
        db.query(SavedProperty.property_id)
        .filter(SavedProperty.user_id == user_id)
        .order_by(SavedProperty.created_at.desc())
        .all()
    )
    return [row[0] for row in rows]


def _require_shortlisted_property(db: Session, user_id: UUID, property_id: UUID) -> Property:
    prop = _get_property_or_404(property_id, db)
    if not _is_property_shortlisted(db, user_id, property_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only generate and save visit questions for properties you have shortlisted.",
        )
    return prop


def _insert_ignore_shortlist(db: Session, user_id: UUID, property_ids: List[UUID]) -> None:
    unique_ids = list(dict.fromkeys(property_ids))
    if not unique_ids:
        return
    valid_ids = [
        row[0]
        for row in db.query(Property.id).filter(Property.id.in_(unique_ids)).all()
    ]
    if not valid_ids:
        return
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(
            insert(SavedProperty)
            .values([{"user_id": user_id, "property_id": pid} for pid in valid_ids])
            .on_conflict_do_nothing(index_elements=["user_id", "property_id"])
        )
    else:
        existing = {
            row[0]
            for row in db.query(SavedProperty.property_id)
            .filter(
                SavedProperty.user_id == user_id,
                SavedProperty.property_id.in_(valid_ids),
            )
            .all()
        }
        for pid in valid_ids:
            if pid not in existing:
                db.add(SavedProperty(user_id=user_id, property_id=pid))


def _upsert_property_image_slot(
    db: Session,
    property_id: UUID,
    display_order: int,
    image_url: str,
) -> None:
    existing = (
        db.query(PropertyImage)
        .filter(
            PropertyImage.property_id == property_id,
            PropertyImage.display_order == display_order,
        )
        .first()
    )
    if existing:
        existing.image_url = image_url
    else:
        db.add(
            PropertyImage(
                property_id=property_id,
                display_order=display_order,
                image_url=image_url,
            )
        )


def _persist_property_images(
    db: Session,
    prop: Property,
    current_user: User,
    uploaded_image_id: Optional[UUID],
    image_url: Optional[str],
    external_image_url: Optional[str],
) -> None:
    primary_url: Optional[str] = None
    if uploaded_image_id is not None:
        uploaded = (
            db.query(UploadedImage)
            .filter(
                UploadedImage.id == uploaded_image_id,
                UploadedImage.uploader_id == current_user.id,
            )
            .first()
        )
        if not uploaded:
            raise HTTPException(status_code=404, detail="Uploaded thumbnail image not found.")
        uploaded.property_id = prop.id
        primary_url = uploaded.data_uri
    elif image_url and image_url.strip():
        primary_url = image_url.strip()

    clean_external = external_image_url.strip() if external_image_url and external_image_url.strip() else None

    if primary_url:
        _upsert_property_image_slot(db, prop.id, 0, primary_url)
    elif clean_external:
        _upsert_property_image_slot(db, prop.id, 0, clean_external)

    if clean_external and primary_url and clean_external != primary_url:
        _upsert_property_image_slot(db, prop.id, 1, clean_external)


def _serialize_properties_with_images(db: Session, props: List[Property]) -> List[PropertyResponse]:
    if not props:
        return []
    prop_ids = [p.id for p in props]
    rows = (
        db.query(PropertyImage)
        .filter(PropertyImage.property_id.in_(prop_ids))
        .order_by(PropertyImage.display_order.asc(), PropertyImage.created_at.desc())
        .all()
    )
    images_by_prop: dict[UUID, list[PropertyImage]] = {}
    for row in rows:
        images_by_prop.setdefault(row.property_id, []).append(row)

    responses: List[PropertyResponse] = []
    for prop in props:
        resp = PropertyResponse.model_validate(prop)
        img_rows = images_by_prop.get(prop.id, [])
        if img_rows:
            resp.image_url = img_rows[0].image_url
            external_row = next((r for r in img_rows if not r.image_url.startswith("data:")), None)
            if external_row:
                resp.external_image_url = external_row.image_url
        responses.append(resp)
    return responses


@router.post("/thumbnail/upload", response_model=ThumbnailUploadResponse)
async def upload_property_thumbnail(
    file: UploadFile = File(...),
    property_id: Optional[UUID] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Convert an uploaded property thumbnail to compressed WebP and save it in the database."""
    target_prop: Optional[Property] = None
    if property_id is not None:
        target_prop = _get_property_or_404(property_id, db)
        if target_prop.owner_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized to edit this property")

    raw_bytes = await file.read()
    try:
        webp_bytes, width, height = compress_image_to_webp(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    data_uri = to_webp_data_uri(webp_bytes)
    uploaded = UploadedImage(
        uploader_id=current_user.id,
        property_id=target_prop.id if target_prop else None,
        mime_type="image/webp",
        width=width,
        height=height,
        size_bytes=len(webp_bytes),
        data_uri=data_uri,
    )
    db.add(uploaded)
    if target_prop is not None:
        _upsert_property_image_slot(db, target_prop.id, 0, data_uri)
    db.commit()
    db.refresh(uploaded)

    return ThumbnailUploadResponse(
        id=uploaded.id,
        image_url=uploaded.data_uri,
        format="webp",
        width=uploaded.width,
        height=uploaded.height,
        size_bytes=uploaded.size_bytes,
    )


@router.get("/shortlist", response_model=List[UUID])
def list_shortlisted_properties(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return property IDs shortlisted by the authenticated user."""
    return _get_shortlist_ids(db, current_user.id)


@router.post("/shortlist/sync", response_model=List[UUID])
def sync_shortlisted_properties(
    payload: ShortlistSyncRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Merge locally shortlisted property IDs into the user's persisted shortlist."""
    _insert_ignore_shortlist(db, current_user.id, payload.property_ids)
    db.commit()
    return _get_shortlist_ids(db, current_user.id)


@router.post("/{property_id}/shortlist", response_model=List[UUID])
def add_to_shortlist(
    property_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save a property to the authenticated user's shortlist."""
    _get_property_or_404(property_id, db)
    _insert_ignore_shortlist(db, current_user.id, [property_id])
    db.commit()
    return _get_shortlist_ids(db, current_user.id)


@router.delete("/{property_id}/shortlist", response_model=List[UUID])
def remove_from_shortlist(
    property_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove a property from the authenticated user's shortlist."""
    db.query(SavedProperty).filter(
        SavedProperty.user_id == current_user.id,
        SavedProperty.property_id == property_id,
    ).delete(synchronize_session=False)
    db.commit()
    return _get_shortlist_ids(db, current_user.id)


@router.post(
    "/{property_id}/visit-questions/generate",
    response_model=VisitQuestionGenerationResponse,
)
def generate_property_visit_questions(
    property_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate landlord visit questions for a property shortlisted by the authenticated user."""
    prop = _require_shortlisted_property(db, current_user.id, property_id)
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
    _require_shortlisted_property(db, current_user.id, property_id)
    unique_questions = list(dict.fromkeys(question.strip() for question in request.questions))
    if db.bind and db.bind.dialect.name == "postgresql":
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
    else:
        existing = {
            row[0]
            for row in db.query(SavedVisitQuestion.question_text)
            .filter(
                SavedVisitQuestion.user_id == current_user.id,
                SavedVisitQuestion.property_id == property_id,
            )
            .all()
        }
        for question in unique_questions:
            if question not in existing:
                db.add(
                    SavedVisitQuestion(
                        user_id=current_user.id,
                        property_id=property_id,
                        question_text=question,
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
        
    return _serialize_properties_with_images(db, query.offset(skip).limit(limit).all())

@router.get("/mine", response_model=List[PropertyResponse])
def get_my_properties(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Fetch all listings owned by the authenticated user, regardless of status."""
    props = db.query(Property).filter(Property.owner_id == current_user.id).all()
    return _serialize_properties_with_images(db, props)

@router.get("/{property_id}", response_model=PropertyResponse)
def get_property(property_id: UUID, db: Session = Depends(get_db)):
    """Fetch a single property by its UUID."""
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return _serialize_properties_with_images(db, [prop])[0]

@router.post("/", response_model=PropertyResponse, status_code=status.HTTP_201_CREATED)
def create_property(
    property_in: PropertyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new property listing. Requires the landlord role."""
    is_landlord = (
        db.query(UserRole)
        .filter(
            UserRole.user_id == current_user.id,
            UserRole.role == "landlord",
        )
        .first()
        is not None
    )
    if not is_landlord:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only landlords can create property listings.",
        )

    data = property_in.model_dump()
    uploaded_image_id = data.pop("uploaded_image_id", None)
    image_url = data.pop("image_url", None)
    external_image_url = data.pop("external_image_url", None)

    new_prop = Property(**data, owner_id=current_user.id, status="published")
    db.add(new_prop)
    db.flush()
    _persist_property_images(db, new_prop, current_user, uploaded_image_id, image_url, external_image_url)
    db.commit()
    db.refresh(new_prop)
    return _serialize_properties_with_images(db, [new_prop])[0]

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
    latitude = update_data.get("latitude", prop.latitude)
    longitude = update_data.get("longitude", prop.longitude)
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Latitude and longitude must be provided together.",
        )
    image_fields_present = any(
        field in update_data for field in ("uploaded_image_id", "image_url", "external_image_url")
    )
    uploaded_image_id = update_data.pop("uploaded_image_id", None)
    image_url = update_data.pop("image_url", None)
    external_image_url = update_data.pop("external_image_url", None)

    for key, value in update_data.items():
        setattr(prop, key, value)

    if image_fields_present:
        _persist_property_images(db, prop, current_user, uploaded_image_id, image_url, external_image_url)
        
    db.commit()
    db.refresh(prop)
    return _serialize_properties_with_images(db, [prop])[0]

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
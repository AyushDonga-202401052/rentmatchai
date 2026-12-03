import re
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from typing import List, Optional
from uuid import UUID, uuid4
from datetime import datetime, timezone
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
    PhotoCategory,
    PropertyCreate,
    PropertyPhotoItem,
    PropertyResponse,
    PropertyUpdate,
    ShortlistSyncRequest,
    ThumbnailUploadResponse,
    normalize_amenity_list,
)
from app.schemas.visit_questions import (
    SaveVisitQuestionsRequest,
    SavedVisitQuestionResponse,
    VisitQuestionGenerationResponse,
)
from app.services.embeddings import (
    EMBEDDING_MODEL,
    build_property_embedding_text,
    generate_embedding,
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
    category: PhotoCategory = "all",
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
        existing.category = category
    else:
        db.add(
            PropertyImage(
                property_id=property_id,
                display_order=display_order,
                image_url=image_url,
                category=category,
            )
        )


def _persist_property_images(
    db: Session,
    prop: Property,
    current_user: User,
    uploaded_image_id: Optional[UUID],
    image_url: Optional[str],
    uploaded_photo_ids: Optional[List[UUID]] = None,
    retained_photo_ids: Optional[List[UUID]] = None,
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

    if primary_url:
        _upsert_property_image_slot(db, prop.id, 0, primary_url, "all")
        db.flush()

    if retained_photo_ids is not None:
        keep_ids = set(retained_photo_ids)
        extra_rows = (
            db.query(PropertyImage)
            .filter(
                PropertyImage.property_id == prop.id,
                PropertyImage.display_order > 0,
            )
            .all()
        )
        for row in extra_rows:
            if row.id not in keep_ids:
                db.delete(row)
        db.flush()

    new_ids = list(dict.fromkeys(uploaded_photo_ids or []))
    if new_ids:
        existing_orders = [
            row[0]
            for row in db.query(PropertyImage.display_order)
            .filter(PropertyImage.property_id == prop.id)
            .all()
        ]
        next_order = max(existing_orders, default=0) + 1
        existing_pairs = {
            (row[0] or "all", row[1])
            for row in db.query(PropertyImage.category, PropertyImage.image_url)
            .filter(PropertyImage.property_id == prop.id, PropertyImage.display_order > 0)
            .all()
        }
        uploaded_rows = (
            db.query(UploadedImage)
            .filter(
                UploadedImage.id.in_(new_ids),
                UploadedImage.uploader_id == current_user.id,
            )
            .all()
        )
        uploaded_by_id = {row.id: row for row in uploaded_rows}
        for photo_id in new_ids:
            if uploaded_image_id and photo_id == uploaded_image_id:
                continue
            uploaded_photo = uploaded_by_id.get(photo_id)
            if not uploaded_photo:
                raise HTTPException(status_code=404, detail="Uploaded property photo not found.")
            uploaded_photo.property_id = prop.id
            photo_cat = uploaded_photo.category or "all"
            if (photo_cat, uploaded_photo.data_uri) in existing_pairs:
                continue
            db.add(
                PropertyImage(
                    property_id=prop.id,
                    image_url=uploaded_photo.data_uri,
                    category=photo_cat,
                    display_order=next_order,
                )
            )
            existing_pairs.add((photo_cat, uploaded_photo.data_uri))
            next_order += 1


def _parse_amenity_query(raw_values: Optional[List[str]]) -> List[str]:
    if not raw_values:
        return []
    tokens: List[str] = []
    for entry in raw_values:
        for part in entry.split(","):
            tokens.append(part)
    return normalize_amenity_list(tokens) or []


def _sync_property_amenities(db: Session, property_id: UUID, amenity_names: List[str]) -> None:
    normalized = normalize_amenity_list(amenity_names) or []

    db.query(PropertyAmenity).filter(PropertyAmenity.property_id == property_id).delete(
        synchronize_session=False
    )
    if not normalized:
        return

    lower_names = [name.lower() for name in normalized]
    existing_rows = (
        db.query(Amenity)
        .filter(func.lower(Amenity.name).in_(lower_names))
        .all()
    )
    amenities_by_lower = {row.name.lower(): row for row in existing_rows}

    now = datetime.now(timezone.utc)
    for name in normalized:
        key = name.lower()
        if key not in amenities_by_lower:
            new_amenity = Amenity(id=uuid4(), name=name, created_at=now)
            db.add(new_amenity)
            amenities_by_lower[key] = new_amenity
    db.flush()

    for name in normalized:
        amenity_obj = amenities_by_lower[name.lower()]
        db.add(PropertyAmenity(property_id=property_id, amenity_id=amenity_obj.id))


def _refresh_property_embedding(db: Session, prop: Property) -> None:
    """Compute and store the semantic embedding vector for a property; clear stale vectors on failure."""
    try:
        amenity_names = [
            row[0]
            for row in db.query(Amenity.name)
            .join(PropertyAmenity, PropertyAmenity.amenity_id == Amenity.id)
            .filter(PropertyAmenity.property_id == prop.id)
            .order_by(Amenity.name.asc())
            .all()
        ]
        emb_text = build_property_embedding_text(prop, amenity_names)
        vector = generate_embedding(emb_text)
        if vector is not None:
            prop.embedding = vector
            prop.embedding_model = EMBEDDING_MODEL
        else:
            prop.embedding = None
            prop.embedding_model = None
    except Exception:  # noqa: BLE001 - embedding errors must never fail property CRUD
        prop.embedding = None
        prop.embedding_model = None


def _serialize_properties_with_images(db: Session, props: List[Property]) -> List[PropertyResponse]:
    if not props:
        return []
    prop_ids = [p.id for p in props]
    owner_ids = list({p.owner_id for p in props})
    rows = (
        db.query(PropertyImage)
        .filter(PropertyImage.property_id.in_(prop_ids))
        .order_by(PropertyImage.display_order.asc(), PropertyImage.created_at.asc())
        .all()
    )
    images_by_prop: dict[UUID, list[PropertyImage]] = {}
    for row in rows:
        images_by_prop.setdefault(row.property_id, []).append(row)

    amenity_rows = (
        db.query(PropertyAmenity.property_id, Amenity.name)
        .join(Amenity, Amenity.id == PropertyAmenity.amenity_id)
        .filter(PropertyAmenity.property_id.in_(prop_ids))
        .order_by(Amenity.name.asc())
        .all()
    )
    amenities_by_prop: dict[UUID, list[str]] = {}
    for prop_id, amenity_name in amenity_rows:
        amenities_by_prop.setdefault(prop_id, []).append(amenity_name)

    owners = db.query(User).filter(User.id.in_(owner_ids)).all()
    owners_by_id = {u.id: u for u in owners}

    responses: List[PropertyResponse] = []
    for prop in props:
        resp = PropertyResponse.model_validate(prop)
        owner = owners_by_id.get(prop.owner_id)
        if owner:
            safe_last = owner.last_name if owner.last_name and owner.last_name != "User" else ""
            full_name = " ".join(part for part in [owner.first_name, safe_last] if part).strip()
            resp.owner_name = full_name or "Property Owner"
            resp.owner_phone = owner.phone
        resp.amenities = amenities_by_prop.get(prop.id, [])
        img_rows = images_by_prop.get(prop.id, [])
        if img_rows:
            resp.image_url = img_rows[0].image_url
            resp.gallery_images = [
                PropertyPhotoItem(
                    id=row.id,
                    image_url=row.image_url,
                    category=(row.category or "all"),  # type: ignore[arg-type]
                    display_order=row.display_order,
                )
                for row in img_rows
            ]
        responses.append(resp)
    return responses


def _process_and_store_upload(
    db: Session,
    current_user: User,
    raw_bytes: bytes,
    category: PhotoCategory = "all",
    target_prop: Optional[Property] = None,
) -> UploadedImage:
    try:
        webp_bytes, width, height = compress_image_to_webp(raw_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    data_uri = to_webp_data_uri(webp_bytes)
    uploaded = UploadedImage(
        uploader_id=current_user.id,
        property_id=target_prop.id if target_prop else None,
        mime_type="image/webp",
        category=category,
        width=width,
        height=height,
        size_bytes=len(webp_bytes),
        data_uri=data_uri,
    )
    db.add(uploaded)
    return uploaded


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
    uploaded = _process_and_store_upload(db, current_user, raw_bytes, category="all", target_prop=target_prop)
    if target_prop is not None:
        _upsert_property_image_slot(db, target_prop.id, 0, uploaded.data_uri, "all")
    db.commit()
    db.refresh(uploaded)

    return ThumbnailUploadResponse(
        id=uploaded.id,
        image_url=uploaded.data_uri,
        category="all",
        format="webp",
        width=uploaded.width,
        height=uploaded.height,
        size_bytes=uploaded.size_bytes,
    )


@router.post("/photos/upload", response_model=ThumbnailUploadResponse)
async def upload_property_photo(
    file: UploadFile = File(...),
    category: PhotoCategory = Form("all"),
    property_id: Optional[UUID] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload a categorized property photo (All photos, Washroom, Hall, Kitchen, Outdoor) as compressed WebP."""
    target_prop: Optional[Property] = None
    if property_id is not None:
        target_prop = _get_property_or_404(property_id, db)
        if target_prop.owner_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized to edit this property")

    raw_bytes = await file.read()
    uploaded = _process_and_store_upload(db, current_user, raw_bytes, category=category, target_prop=target_prop)
    if target_prop is not None:
        existing_orders = [
            row[0]
            for row in db.query(PropertyImage.display_order)
            .filter(PropertyImage.property_id == target_prop.id)
            .all()
        ]
        next_order = max(existing_orders, default=0) + 1
        db.add(
            PropertyImage(
                property_id=target_prop.id,
                display_order=next_order,
                image_url=uploaded.data_uri,
                category=category,
            )
        )
    db.commit()
    db.refresh(uploaded)

    return ThumbnailUploadResponse(
        id=uploaded.id,
        image_url=uploaded.data_uri,
        category=uploaded.category,  # type: ignore[arg-type]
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
    status: Optional[str] = "published",
    amenities: Optional[List[str]] = Query(
        default=None,
        description="Filter by amenities (comma-separated or repeated query params)",
    ),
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

    requested_amenities = _parse_amenity_query(amenities)
    for req_amenity in requested_amenities:
        req_lower = req_amenity.lower()
        req_compact = req_lower.replace("-", "").replace(" ", "")
        amenity_match_exists = (
            db.query(PropertyAmenity.property_id)
            .join(Amenity, Amenity.id == PropertyAmenity.amenity_id)
            .filter(
                PropertyAmenity.property_id == Property.id,
                or_(
                    func.lower(Amenity.name) == req_lower,
                    func.replace(func.replace(func.lower(Amenity.name), "-", ""), " ", "") == req_compact,
                ),
            )
            .exists()
        )
        query = query.filter(amenity_match_exists)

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
    if len(re.sub(r"\D", "", current_user.phone or "")) < 10:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please add your WhatsApp / phone number before adding a property.",
        )

    data = property_in.model_dump()
    uploaded_image_id = data.pop("uploaded_image_id", None)
    image_url = data.pop("image_url", None)
    uploaded_photo_ids = data.pop("uploaded_photo_ids", None)
    amenities_in = data.pop("amenities", [])

    new_prop = Property(**data, owner_id=current_user.id, status="published")
    db.add(new_prop)
    db.flush()
    if amenities_in:
        _sync_property_amenities(db, new_prop.id, amenities_in)
    _persist_property_images(
        db,
        new_prop,
        current_user,
        uploaded_image_id,
        image_url,
        uploaded_photo_ids=uploaded_photo_ids,
    )
    _refresh_property_embedding(db, new_prop)
    db.commit()
    db.refresh(new_prop)
    return _serialize_properties_with_images(db, [new_prop])[0]

@router.put("/{property_id}", response_model=PropertyResponse)
@router.patch("/{property_id}", response_model=PropertyResponse)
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
        field in update_data
        for field in ("uploaded_image_id", "image_url", "uploaded_photo_ids", "retained_photo_ids")
    )
    uploaded_image_id = update_data.pop("uploaded_image_id", None)
    image_url = update_data.pop("image_url", None)
    uploaded_photo_ids = update_data.pop("uploaded_photo_ids", None)
    retained_photo_ids = update_data.pop("retained_photo_ids", None)
    has_amenities = "amenities" in update_data
    amenities_in = update_data.pop("amenities", None)

    for key, value in update_data.items():
        setattr(prop, key, value)

    if has_amenities and amenities_in is not None:
        _sync_property_amenities(db, prop.id, amenities_in)

    if image_fields_present:
        _persist_property_images(
            db,
            prop,
            current_user,
            uploaded_image_id,
            image_url,
            uploaded_photo_ids=uploaded_photo_ids,
            retained_photo_ids=retained_photo_ids,
        )

    if update_data or has_amenities:
        _refresh_property_embedding(db, prop)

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
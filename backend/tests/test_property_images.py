"""Unit and API tests for property WebP thumbnail compression, DB persistence, and external link storage."""
from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import uuid

from fastapi.testclient import TestClient
from PIL import Image
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.database import get_db
from app.db.models import Property, PropertyImage, UploadedImage, User, UserRole
from app.main import app


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


def _attach_defaults(model_cls, has_updated_at: bool = True):
    @event.listens_for(model_cls, "before_insert")
    def _set_defaults(_mapper, _connection, target):
        now = datetime.now(timezone.utc)
        if hasattr(model_cls, "id") and getattr(target, "id", None) is None:
            target.id = uuid.uuid4()
        if getattr(target, "created_at", None) is None:
            target.created_at = now
        if has_updated_at and getattr(target, "updated_at", None) is None:
            target.updated_at = now


_attach_defaults(User, has_updated_at=True)
_attach_defaults(Property, has_updated_at=True)
_attach_defaults(UploadedImage, has_updated_at=False)
_attach_defaults(PropertyImage, has_updated_at=False)


def _setup_sqlite_schema(conn) -> None:
    conn.execute(text("""
        CREATE TABLE users (
            id CHAR(36) PRIMARY KEY,
            first_name VARCHAR(100) NOT NULL,
            last_name VARCHAR(100),
            email VARCHAR(255) NOT NULL,
            password_hash TEXT,
            google_sub VARCHAR(255),
            phone VARCHAR(20),
            is_active BOOLEAN NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE user_roles (
            user_id CHAR(36) NOT NULL,
            role VARCHAR(20) NOT NULL,
            created_at DATETIME NOT NULL,
            PRIMARY KEY (user_id, role)
        )
    """))
    conn.execute(text("""
        CREATE TABLE properties (
            id CHAR(36) PRIMARY KEY,
            owner_id CHAR(36) NOT NULL,
            title VARCHAR(150) NOT NULL,
            description TEXT NOT NULL,
            property_type VARCHAR(30) NOT NULL,
            listing_type VARCHAR(20) NOT NULL DEFAULT 'rent',
            monthly_rent NUMERIC(12,2) NOT NULL,
            security_deposit NUMERIC(12,2),
            bedrooms SMALLINT NOT NULL DEFAULT 1,
            bathrooms NUMERIC(3,1) NOT NULL DEFAULT 1,
            area_sqft NUMERIC(10,2),
            furnishing_status VARCHAR(20),
            address_line VARCHAR(255),
            locality VARCHAR(100),
            city VARCHAR(100) NOT NULL,
            state VARCHAR(100) NOT NULL,
            postal_code VARCHAR(12),
            latitude FLOAT,
            longitude FLOAT,
            status VARCHAR(20) NOT NULL DEFAULT 'draft',
            available_from DATE,
            embedding JSON,
            embedding_model VARCHAR(100),
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE property_images (
            id CHAR(36) PRIMARY KEY,
            property_id CHAR(36) NOT NULL,
            image_url TEXT NOT NULL,
            category VARCHAR(30) NOT NULL DEFAULT 'all',
            display_order INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE uploaded_images (
            id CHAR(36) PRIMARY KEY,
            uploader_id CHAR(36) NOT NULL,
            property_id CHAR(36),
            mime_type VARCHAR(50) NOT NULL DEFAULT 'image/webp',
            category VARCHAR(30) NOT NULL DEFAULT 'all',
            width INTEGER NOT NULL,
            height INTEGER NOT NULL,
            size_bytes INTEGER NOT NULL,
            data_uri TEXT NOT NULL,
            created_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE amenities (
            id CHAR(36) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            category VARCHAR(50),
            created_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE property_amenities (
            property_id CHAR(36) NOT NULL,
            amenity_id CHAR(36) NOT NULL,
            PRIMARY KEY (property_id, amenity_id)
        )
    """))


def _make_png_bytes(width: int = 1600, height: int = 1200) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (width, height), color=(232, 81, 14))
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def image_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        _setup_sqlite_schema(conn)

    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    user = User(
        id=uuid.uuid4(),
        first_name="Landlord",
        last_name="Tester",
        email="landlord-img@rentmatch.ai",
        password_hash="hashed",
        phone="+91 98765 43210",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.add(UserRole(user_id=user.id, role="landlord"))
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    def override_get_user():
        return user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_user

    client = TestClient(app)
    yield client, db, user
    app.dependency_overrides.clear()
    db.close()


def test_upload_thumbnail_converts_compresses_webp_and_persists_with_property(image_env):
    client, db, user = image_env
    raw_png = _make_png_bytes(1600, 1200)

    # 1. Invalid upload rejected cleanly
    bad_res = client.post(
        "/api/v1/properties/thumbnail/upload",
        files={"file": ("broken.txt", b"not-an-image", "text/plain")},
    )
    assert bad_res.status_code == 400

    # 2. Valid PNG upload converts to resized compressed WebP and saves UploadedImage row
    up_res = client.post(
        "/api/v1/properties/thumbnail/upload",
        files={"file": ("home.png", raw_png, "image/png")},
    )
    assert up_res.status_code == 200, up_res.text
    up_data = up_res.json()
    assert up_data["format"] == "webp"
    assert up_data["width"] == 1280
    assert up_data["height"] == 960
    assert up_data["image_url"].startswith("data:image/webp;base64,")

    uploaded_row = db.query(UploadedImage).filter(UploadedImage.id == uuid.UUID(up_data["id"])).first()
    assert uploaded_row is not None
    assert uploaded_row.uploader_id == user.id

    # 3. Upload categorized property photos (washroom, kitchen, outdoor)
    wash_res = client.post(
        "/api/v1/properties/photos/upload",
        data={"category": "washroom"},
        files={"file": ("washroom.png", raw_png, "image/png")},
    )
    assert wash_res.status_code == 200, wash_res.text
    wash_data = wash_res.json()
    assert wash_data["category"] == "washroom"

    kitchen_res = client.post(
        "/api/v1/properties/photos/upload",
        data={"category": "kitchen"},
        files={"file": ("kitchen.png", raw_png, "image/png")},
    )
    assert kitchen_res.status_code == 200, kitchen_res.text
    kitchen_data = kitchen_res.json()
    assert kitchen_data["category"] == "kitchen"

    # 4. Create property referencing uploaded thumbnail + categorized property photos
    create_res = client.post(
        "/api/v1/properties/",
        json={
            "title": "Sunlit 2 BHK in Kudasan",
            "description": "Spacious corner flat with balcony and covered parking.",
            "property_type": "apartment",
            "monthly_rent": 18500,
            "security_deposit": 37000,
            "bedrooms": 2,
            "bathrooms": 2,
            "city": "Gandhinagar",
            "state": "Gujarat",
            "locality": "Kudasan",
            "uploaded_image_id": up_data["id"],
            "uploaded_photo_ids": [wash_data["id"], kitchen_data["id"]],
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    assert created["image_url"] == up_data["image_url"]
    assert created["owner_name"] == "Landlord Tester"
    assert created["owner_phone"] == "+91 98765 43210"
    assert [g["category"] for g in created["gallery_images"]] == ["all", "washroom", "kitchen"]

    # Confirm PropertyImage rows stored in DB
    imgs = (
        db.query(PropertyImage)
        .filter(PropertyImage.property_id == uuid.UUID(created["id"]))
        .order_by(PropertyImage.display_order.asc())
        .all()
    )
    assert len(imgs) == 3
    assert [row.category for row in imgs] == ["all", "washroom", "kitchen"]
    assert imgs[0].image_url.startswith("data:image/webp;base64,")

    # 5. Update property retaining only the washroom photo and adding an outdoor photo
    outdoor_res = client.post(
        "/api/v1/properties/photos/upload",
        data={"category": "outdoor"},
        files={"file": ("outdoor.png", raw_png, "image/png")},
    )
    assert outdoor_res.status_code == 200
    outdoor_data = outdoor_res.json()

    wash_img_id = created["gallery_images"][1]["id"]
    update_res = client.put(
        f"/api/v1/properties/{created['id']}",
        json={
            "retained_photo_ids": [wash_img_id],
            "uploaded_photo_ids": [outdoor_data["id"]],
        },
    )
    assert update_res.status_code == 200, update_res.text
    updated = update_res.json()
    assert [g["category"] for g in updated["gallery_images"]] == ["all", "washroom", "outdoor"]


def test_tenant_cannot_create_listing(image_env):
    client, db, _landlord = image_env
    tenant = User(
        id=uuid.uuid4(),
        first_name="Tenant",
        last_name="Tester",
        email="tenant@rentmatch.ai",
        password_hash="hashed",
        is_active=True,
    )
    db.add(tenant)
    db.flush()
    db.add(UserRole(user_id=tenant.id, role="tenant"))
    db.commit()
    app.dependency_overrides[get_current_user] = lambda: tenant

    response = client.post(
        "/api/v1/properties/",
        json={
            "title": "Tenant listing attempt",
            "description": "A valid property description for authorization testing.",
            "property_type": "apartment",
            "monthly_rent": 18500,
            "bedrooms": 2,
            "bathrooms": 1,
            "city": "Gandhinagar",
            "state": "Gujarat",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only landlords can create property listings."
    assert db.query(Property).count() == 0


def test_landlord_without_phone_cannot_create_property(image_env):
    client, db, landlord = image_env
    landlord.phone = None
    db.commit()

    response = client.post(
        "/api/v1/properties/",
        json={
            "title": "Blocked Without Phone",
            "description": "A valid property description for phone gating test.",
            "property_type": "apartment",
            "monthly_rent": 18500,
            "bedrooms": 2,
            "bathrooms": 1,
            "city": "Gandhinagar",
            "state": "Gujarat",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Please add your WhatsApp / phone number before adding a property."
    assert db.query(Property).count() == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("monthly_rent", 0),
        ("property_type", "castle"),
        ("bedrooms", -1),
        ("latitude", 95),
        ("furnishing_status", "half"),
    ],
)
def test_create_property_rejects_invalid_values(image_env, field, value):
    client, db, _user = image_env
    payload = {
        "title": "Valid Listing",
        "description": "A valid property description for schema validation.",
        "property_type": "apartment",
        "monthly_rent": 18500,
        "bedrooms": 2,
        "bathrooms": 1,
        "city": "Gandhinagar",
        "state": "Gujarat",
    }
    payload[field] = value
    if field == "latitude":
        payload["longitude"] = 72.6

    response = client.post("/api/v1/properties/", json=payload)

    assert response.status_code == 422
    assert any(field in str(error["loc"]) for error in response.json()["detail"])
    assert db.query(Property).count() == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("monthly_rent", 0),
        ("property_type", "castle"),
        ("bedrooms", -1),
        ("latitude", 95),
        ("furnishing_status", "half"),
    ],
)
def test_update_property_rejects_invalid_values(image_env, field, value):
    client, db, _user = image_env
    create_response = client.post(
        "/api/v1/properties/",
        json={
            "title": "Valid Listing",
            "description": "A valid property description for schema validation.",
            "property_type": "apartment",
            "monthly_rent": 18500,
            "bedrooms": 2,
            "bathrooms": 1,
            "city": "Gandhinagar",
            "state": "Gujarat",
        },
    )
    assert create_response.status_code == 201, create_response.text
    property_id = create_response.json()["id"]
    payload = {field: value}
    if field == "latitude":
        payload["longitude"] = 72.6

    response = client.put(f"/api/v1/properties/{property_id}", json=payload)

    assert response.status_code == 422
    assert any(field in str(error["loc"]) for error in response.json()["detail"])
    db.expire_all()
    assert db.query(Property).filter(Property.id == uuid.UUID(property_id)).one().monthly_rent == 18500


def test_property_coordinates_must_be_provided_as_a_pair(image_env):
    client, db, _user = image_env
    payload = {
        "title": "Coordinate Listing",
        "description": "A valid property description for coordinate validation.",
        "property_type": "apartment",
        "monthly_rent": 18500,
        "bedrooms": 2,
        "bathrooms": 1,
        "city": "Gandhinagar",
        "state": "Gujarat",
        "latitude": 23.2,
    }

    create_response = client.post("/api/v1/properties/", json=payload)

    assert create_response.status_code == 422
    assert "Latitude and longitude must be provided together." in create_response.text
    assert db.query(Property).count() == 0

    payload.pop("latitude")
    create_response = client.post("/api/v1/properties/", json=payload)
    assert create_response.status_code == 201, create_response.text
    property_id = create_response.json()["id"]

    update_response = client.put(
        f"/api/v1/properties/{property_id}",
        json={"latitude": 23.2},
    )

    assert update_response.status_code == 422
    assert "Latitude and longitude must be provided together." in update_response.text
    assert db.query(Property).filter(Property.id == uuid.UUID(property_id)).one().latitude is None

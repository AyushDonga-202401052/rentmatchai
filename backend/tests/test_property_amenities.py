"""Tests for property amenities persistence, serialization, and filtering (FR-07, FR-11, FR-13)."""
from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.database import get_db
from app.db.models import Amenity, Property, PropertyAmenity, PropertyImage, UploadedImage, User, UserRole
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
_attach_defaults(Amenity, has_updated_at=False)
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


@pytest.fixture()
def amenity_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        _setup_sqlite_schema(conn)

    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    landlord = User(
        id=uuid.uuid4(),
        first_name="Rajesh",
        last_name="Sharma",
        email="landlord-amen@rentmatch.ai",
        password_hash="hashed",
        phone="+91 98765 43210",
        is_active=True,
    )
    db.add(landlord)
    db.commit()
    db.add(UserRole(user_id=landlord.id, role="landlord"))
    # Seed starter amenity "Wi-Fi" to verify case-insensitive reuse
    db.add(Amenity(id=uuid.uuid4(), name="Wi-Fi", category="utilities"))
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    def override_get_current_user():
        return landlord

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    with TestClient(app) as client:
        yield client, db, landlord

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def _base_payload(**overrides):
    data = {
        "title": "Sunlit 2 BHK in Kudasan",
        "description": "Spacious apartment with modern amenities and direct owner lease.",
        "property_type": "apartment",
        "monthly_rent": 20000,
        "bedrooms": 2,
        "bathrooms": 2,
        "furnishing_status": "furnished",
        "locality": "Kudasan",
        "city": "Gandhinagar",
        "state": "Gujarat",
        "amenities": ["  Wi-Fi ", "Parking", "parking", "RO Water", ""],
    }
    data.update(overrides)
    return data


def test_create_update_and_read_property_amenities(amenity_env):
    client, db, _landlord = amenity_env

    # Create property with messy/duplicate amenities
    create_res = client.post("/api/v1/properties/", json=_base_payload())
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    prop_id = created["id"]

    # Normalized, deduplicated, ordered alphabetically when serialized
    assert created["amenities"] == ["Parking", "RO Water", "Wi-Fi"]
    # Existing "Wi-Fi" row was reused rather than duplicated
    assert db.query(Amenity).filter(Amenity.name.ilike("wi-fi")).count() == 1

    # Detail GET returns persisted amenities
    detail_res = client.get(f"/api/v1/properties/{prop_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["amenities"] == ["Parking", "RO Water", "Wi-Fi"]

    # List GET & /mine return persisted amenities
    list_res = client.get("/api/v1/properties/?limit=20")
    assert list_res.status_code == 200
    assert list_res.json()[0]["amenities"] == ["Parking", "RO Water", "Wi-Fi"]

    mine_res = client.get("/api/v1/properties/mine")
    assert mine_res.status_code == 200
    assert mine_res.json()[0]["amenities"] == ["Parking", "RO Water", "Wi-Fi"]

    # Partial PATCH without amenities preserves existing amenities
    patch_status = client.patch(f"/api/v1/properties/{prop_id}", json={"monthly_rent": 21000})
    assert patch_status.status_code == 200
    assert patch_status.json()["amenities"] == ["Parking", "RO Water", "Wi-Fi"]

    # PUT with updated amenities replaces links cleanly
    put_res = client.put(
        f"/api/v1/properties/{prop_id}",
        json={"amenities": ["Gym", "EV Charging", "Wi-Fi"]},
    )
    assert put_res.status_code == 200
    assert put_res.json()["amenities"] == ["EV Charging", "Gym", "Wi-Fi"]

    # Clearing amenities via PATCH works
    clear_res = client.patch(f"/api/v1/properties/{prop_id}", json={"amenities": []})
    assert clear_res.status_code == 200
    assert clear_res.json()["amenities"] == []


def test_filter_properties_by_single_and_multiple_amenities(amenity_env):
    client, _db, _landlord = amenity_env

    p1 = client.post(
        "/api/v1/properties/",
        json=_base_payload(title="Prop Alpha WiFi Parking", amenities=["Wi-Fi", "Parking", "Security"]),
    ).json()
    p2 = client.post(
        "/api/v1/properties/",
        json=_base_payload(title="Prop Beta WiFi Gym", amenities=["Wi-Fi", "Gym"]),
    ).json()
    p3 = client.post(
        "/api/v1/properties/",
        json=_base_payload(title="Prop Gamma Basic", amenities=["Balcony"]),
    ).json()

    # Single amenity filter (case-insensitive + WiFi -> Wi-Fi)
    r_wifi = client.get("/api/v1/properties/?amenities=wifi")
    assert r_wifi.status_code == 200
    ids_wifi = {item["id"] for item in r_wifi.json()}
    assert ids_wifi == {p1["id"], p2["id"]}

    # Comma-separated multi-amenity filter (AND semantics)
    r_both = client.get("/api/v1/properties/?amenities=WiFi,PARKING")
    assert r_both.status_code == 200
    assert [item["id"] for item in r_both.json()] == [p1["id"]]

    # Repeated query parameter format
    r_rep = client.get("/api/v1/properties/?amenities=wi-fi&amenities=gym")
    assert r_rep.status_code == 200
    assert [item["id"] for item in r_rep.json()] == [p2["id"]]

    # Non-existent combination returns empty list (not p3)
    r_none = client.get("/api/v1/properties/?amenities=Balcony,Gym")
    assert r_none.status_code == 200
    assert r_none.json() == []
    assert p3["id"] not in ids_wifi

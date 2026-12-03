"""Tests for strict city/location filtering, query parsing, and Location > Budget > Specs priority."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import json
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.database import get_db
from app.db.models import Property, User
from app.main import app
from app.services.ai_search import fallback_parse_query, parse_query_to_filters
from app.services.embeddings import EMBEDDING_MODEL


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_type, _compiler, **_kw):
    return "JSON"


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
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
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
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE amenities (
            id CHAR(36) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            category VARCHAR(50),
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE property_amenities (
            property_id CHAR(36) NOT NULL,
            amenity_id CHAR(36) NOT NULL,
            PRIMARY KEY (property_id, amenity_id)
        )
    """))
    conn.execute(text("""
        CREATE TABLE rental_preferences (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL UNIQUE,
            property_type VARCHAR(30),
            budget_min NUMERIC(12,2),
            budget_max NUMERIC(12,2),
            city VARCHAR(100),
            furnishing_status VARCHAR(20),
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE search_sessions (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL,
            title VARCHAR(150) NOT NULL,
            preview_prompt TEXT NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE search_messages (
            id CHAR(36) PRIMARY KEY,
            session_id CHAR(36) NOT NULL,
            role VARCHAR(20) NOT NULL,
            content TEXT NOT NULL,
            parsed_filters JSON,
            matched_properties JSON,
            visit_questions JSON,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE saved_properties (
            user_id CHAR(36) NOT NULL,
            property_id CHAR(36) NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_id, property_id)
        )
    """))
    conn.execute(text("""
        CREATE TABLE saved_visit_questions (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL,
            property_id CHAR(36) NOT NULL,
            question_text VARCHAR(500) NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))


@pytest.fixture()
def multi_city_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        _setup_sqlite_schema(conn)

    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = SessionLocal()
    now = datetime.now(timezone.utc)

    tenant = User(
        id=uuid.uuid4(),
        first_name="Diya",
        last_name="Patel",
        email="tenant-priority@rentmatch.ai",
        password_hash="hashed",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    owner = User(
        id=uuid.uuid4(),
        first_name="Karan",
        last_name="Mehta",
        email="owner-priority@rentmatch.ai",
        password_hash="hashed",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([tenant, owner])
    db.flush()

    props = [
        # Ahmedabad listings
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="Thaltej Sunrise 2 BHK",
            description="Furnished 2 BHK flat in Thaltej with balcony.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("20000.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Thaltej",
            city="Ahmedabad",
            state="Gujarat",
            status="published",
            embedding=[0.6, 0.8],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="Navrangpura Cozy 1 BHK",
            description="Budget 1 BHK semi-furnished flat in Navrangpura.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("18000.00"),
            bedrooms=1,
            bathrooms=Decimal("1.0"),
            furnishing_status="semi-furnished",
            locality="Navrangpura",
            city="Ahmedabad",
            state="Gujarat",
            status="published",
            embedding=[0.5, 0.866],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="Bodakdev Skyline 2 BHK",
            description="Premium furnished 2 BHK apartment in Bodakdev.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("32000.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Bodakdev",
            city="Ahmedabad",
            state="Gujarat",
            status="published",
            embedding=[0.7, 0.714],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
        # Non-Ahmedabad listings with high specs / perfect cosine vectors to verify no leakage
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="Gandhinagar Infocity 2 BHK",
            description="Furnished 2 BHK flat in Infocity Gandhinagar.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("19000.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Infocity",
            city="Gandhinagar",
            state="Gujarat",
            status="published",
            embedding=[1.0, 0.0],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="Surat Vesu 2 BHK",
            description="Furnished 2 BHK home in Vesu Surat.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("18500.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Vesu",
            city="Surat",
            state="Gujarat",
            status="published",
            embedding=[1.0, 0.0],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=owner.id,
            title="SoMa Loft 2 BHK",
            description="Furnished 2 BHK loft in San Francisco.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("21000.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="SoMa",
            city="San Francisco",
            state="California",
            status="published",
            embedding=[1.0, 0.0],
            embedding_model=EMBEDDING_MODEL,
            created_at=now,
            updated_at=now,
        ),
    ]
    db.add_all(props)
    db.commit()

    def override_get_db():
        yield db

    def override_current_user():
        return tenant

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_current_user

    with TestClient(app) as client:
        yield client, db

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def test_query_parser_extracts_city_and_avoids_false_positives():
    f1 = fallback_parse_query("2BHK furnished in ahmedabad")
    assert f1.city == "Ahmedabad"
    assert f1.bedrooms == 2
    assert f1.furnishing_status == "furnished"

    f2 = fallback_parse_query("studio near thaltej under 18k")
    assert f2.city == "Ahmedabad"
    assert "Thaltej" in f2.localities

    f3 = fallback_parse_query("1 BHK at surat with balcony")
    assert f3.city == "Surat"
    assert f3.bedrooms == 1
    assert "balcony" in f3.keywords

    f4 = fallback_parse_query("2 BHK flat in good condition under 20k")
    assert f4.city is None
    assert f4.bedrooms == 2

    # Verify parse_query_to_filters preserves explicitly named city even if LLM omits or hallucinates Gandhinagar
    bad_llm_json = json.dumps({
        "intent": "search",
        "localities": [],
        "city": "Gandhinagar",
        "bedrooms": 2,
        "furnishing_status": "furnished",
    })
    with patch("app.services.ai_search._call_llm", return_value=bad_llm_json):
        parsed = parse_query_to_filters("2BHK furnished in ahmedabad")
    assert parsed.city == "Ahmedabad"
    assert parsed.bedrooms == 2
    assert parsed.furnishing_status == "furnished"


def test_strict_city_filtering_excludes_other_cities(multi_city_env):
    client, _db = multi_city_env

    # Even with higher cosine similarity (1.0 vs 0.6/0.7) on Gandhinagar/Surat/San Francisco,
    # only Ahmedabad properties can be returned.
    with (
        patch("app.services.ai_search._call_llm", return_value=None),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2BHK furnished in ahmedabad"},
        )

    assert resp.status_code == 200, resp.text
    assistant = resp.json()["assistant_message"]
    cards = assistant["properties"]
    assert len(cards) >= 2
    assert all(c["city"] == "Ahmedabad" for c in cards)
    returned_cities = {c["city"] for c in cards}
    assert returned_cities == {"Ahmedabad"}
    assert assistant["parsed_filters"]["city"] == "Ahmedabad"
    assert "Ahmedabad" in assistant["content"]


def test_priority_hierarchy_location_then_budget_then_specs(multi_city_env):
    client, _db = multi_city_env

    with (
        patch("app.services.ai_search._call_llm", return_value=None),
        patch("app.services.ai_search.generate_embedding", return_value=None),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK furnished in ahmedabad under ₹22,000"},
        )

    assert resp.status_code == 200, resp.text
    cards = resp.json()["assistant_message"]["properties"]
    titles = [c["title"] for c in cards]

    # Strict city scope: only Ahmedabad results
    assert all(c["city"] == "Ahmedabad" for c in cards)
    # 1) Exact match in budget + exact 2 BHK + furnished ranks #1
    assert titles[0] == "Thaltej Sunrise 2 BHK"
    # 2) In-budget mismatched 1 BHK semi-furnished outranks over-budget exact 2 BHK furnished
    assert "Navrangpura Cozy 1 BHK" in titles
    assert "Bodakdev Skyline 2 BHK" in titles
    assert titles.index("Navrangpura Cozy 1 BHK") < titles.index("Bodakdev Skyline 2 BHK")


def test_zero_match_city_returns_empty_without_leaking_other_cities(multi_city_env):
    client, _db = multi_city_env

    with (
        patch("app.services.ai_search._call_llm", return_value=None),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2BHK furnished in Jaipur"},
        )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assistant = body["assistant_message"]
    assert assistant["properties"] == []
    assert body["highest_available_score"] is None
    assert assistant["parsed_filters"]["city"] == "Jaipur"
    assert "Jaipur" in assistant["content"]


def test_city_filtering_compatible_with_hybrid_semantic_and_smart_recovery(multi_city_env):
    client, _db = multi_city_env

    # Low threshold check: hybrid semantic scores populate on Ahmedabad cards only
    with (
        patch("app.services.ai_search._call_llm", return_value=None),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        res_ok = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK furnished in ahmedabad under ₹22,000", "min_match_score": 50},
        )
    assert res_ok.status_code == 200
    cards = res_ok.json()["assistant_message"]["properties"]
    assert len(cards) == 3
    assert all(c["city"] == "Ahmedabad" for c in cards)
    assert all(c["semanticScore"] is not None for c in cards)
    # Thaltej Sunrise 2 BHK: rule=100, semantic=60 -> 70 + 18 = 88
    assert cards[0]["title"] == "Thaltej Sunrise 2 BHK"
    assert cards[0]["semanticScore"] == 60
    assert cards[0]["matchScore"] == 88

    # High threshold check: smart recovery computes against Ahmedabad candidates only (top=88 -> suggested=85)
    with (
        patch("app.services.ai_search._call_llm", return_value=None),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        res_rec = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK furnished in ahmedabad under ₹22,000", "min_match_score": 95},
        )
    assert res_rec.status_code == 200
    rec_body = res_rec.json()
    assert rec_body["assistant_message"]["properties"] == []
    assert rec_body["applied_min_match_score"] == 95
    assert rec_body["highest_available_score"] == 88
    assert rec_body["suggested_threshold"] == 85
    assert rec_body["suggested_match_count"] == 1

"""Unit and API integration tests for AI Search and persistent Search History."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import uuid
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.database import get_db
from app.db.models import Amenity, Property, PropertyAmenity, RentalPreference, SavedProperty, SavedVisitQuestion, SearchMessage, SearchSession, User
from app.main import app
from app.schemas.ai_search import ParsedSearchFilters
from app.services.ai_search import (
    derive_session_title,
    fallback_parse_query,
    format_history_metadata,
    parse_query_to_filters,
)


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
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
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
    conn.execute(text("""
        CREATE TABLE rental_preferences (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL UNIQUE,
            property_type VARCHAR(30),
            budget_min NUMERIC(12,2),
            budget_max NUMERIC(12,2),
            city VARCHAR(100),
            furnishing_status VARCHAR(20),
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE search_sessions (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL,
            title VARCHAR(150) NOT NULL,
            preview_prompt TEXT NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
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
            created_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE saved_properties (
            user_id CHAR(36) NOT NULL,
            property_id CHAR(36) NOT NULL,
            created_at DATETIME NOT NULL,
            PRIMARY KEY (user_id, property_id)
        )
    """))
    conn.execute(text("""
        CREATE TABLE saved_visit_questions (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL,
            property_id CHAR(36) NOT NULL,
            question_text VARCHAR(500) NOT NULL,
            created_at DATETIME NOT NULL
        )
    """))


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
_attach_defaults(RentalPreference, has_updated_at=True)
_attach_defaults(SearchSession, has_updated_at=True)
_attach_defaults(SearchMessage, has_updated_at=False)
_attach_defaults(SavedProperty, has_updated_at=False)
_attach_defaults(SavedVisitQuestion, has_updated_at=False)


@pytest.fixture()
def test_env():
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
        first_name="Ananya",
        last_name="Patel",
        email="tenant@rentmatch.ai",
        password_hash="hashed",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    other_user = User(
        id=uuid.uuid4(),
        first_name="Vikram",
        last_name="Mehta",
        email="other@rentmatch.ai",
        password_hash="hashed",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([tenant, other_user])
    db.flush()

    props = [
        Property(
            id=uuid.uuid4(),
            owner_id=other_user.id,
            title="Shivalik Parkview 2 BHK",
            description="Fully furnished 2 BHK flat with covered car parking and 24/7 security in gated society.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("21500.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Kudasan",
            city="Gandhinagar",
            state="Gujarat",
            status="published",
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=other_user.id,
            title="Infocity Greens Studio",
            description="Compact furnished studio near Infocity IT Park and DA-IICT with Wi-Fi.",
            property_type="studio",
            listing_type="rent",
            monthly_rent=Decimal("13500.00"),
            bedrooms=1,
            bathrooms=Decimal("1.0"),
            furnishing_status="furnished",
            locality="Infocity",
            city="Gandhinagar",
            state="Gujarat",
            status="published",
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=other_user.id,
            title="Sargasan Family 3 BHK",
            description="Spacious 3 BHK family residence with EV charging and covered parking.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("26000.00"),
            bedrooms=3,
            bathrooms=Decimal("2.0"),
            furnishing_status="semi-furnished",
            locality="Sargasan",
            city="Gandhinagar",
            state="Gujarat",
            status="published",
        ),
        Property(
            id=uuid.uuid4(),
            owner_id=other_user.id,
            title="Archived Raysan 2 BHK",
            description="Inactive listing that should never appear in AI search.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal("15000.00"),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished",
            locality="Raysan",
            city="Gandhinagar",
            state="Gujarat",
            status="archived",
        ),
    ]
    db.add_all(props)
    db.commit()

    current_user_box = {"user": tenant}

    def override_get_db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    def override_get_current_user():
        return current_user_box["user"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    with TestClient(app) as client:
        yield client, db, tenant, other_user, current_user_box

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


# ------------------------------------------------------------------ unit tests
def test_fallback_parser_extracts_constraints():
    filters = fallback_parse_query("2 BHK furnished near Infocity under ₹22,000 with parking")
    assert filters.intent == "search"
    assert filters.bedrooms == 2
    assert filters.furnishing_status == "furnished"
    assert filters.budget_max == 22000.0
    assert "Infocity" in filters.localities
    assert "parking" in filters.keywords


def test_fallback_parser_detects_compare_and_trends():
    f1 = fallback_parse_query("Compare average rental rates between Kudasan, Raysan, and Sargasan")
    assert f1.intent in ("compare", "rent_trends")
    assert set(["Kudasan", "Raysan", "Sargasan"]).issubset(set(f1.localities))

    f2 = fallback_parse_query("1bhk under 15k near pdpu")
    assert f2.bedrooms == 1
    assert f2.budget_max == 15000.0
    assert "PDEU" in f2.localities


def test_parsed_filters_normalizes_inverted_budget_and_aliases():
    f = ParsedSearchFilters(
        budget_min=25000,
        budget_max=15000,
        furnishing_status="Fully Furnished",  # type: ignore[arg-type]
        property_type="flat",  # type: ignore[arg-type]
    )
    assert f.budget_min == 15000
    assert f.budget_max == 25000
    assert f.furnishing_status == "furnished"
    assert f.property_type == "apartment"


def test_parse_query_falls_back_when_llm_returns_invalid_json_or_times_out():
    with patch("app.services.ai_search._call_llm", return_value="not valid json {{{"):
        f = parse_query_to_filters("2 BHK semi-furnished in Kudasan under 20k")
        assert f.bedrooms == 2
        assert f.furnishing_status == "semi-furnished"
        assert f.budget_max == 20000.0
        assert "Kudasan" in f.localities

    with patch("app.services.ai_search.settings") as mock_settings:
        mock_settings.GEMINI_API_KEY = "fake-key"
        mock_settings.GEMINI_MODEL = "gemini-2.5-flash"
        mock_settings.OPENAI_API_KEY = None
        mock_settings.LLM_TIMEOUT_SECONDS = 0.1
        with patch("httpx.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.post.side_effect = httpx.TimeoutException("timed out")
            mock_client_cls.return_value = mock_client

            f_timeout = parse_query_to_filters("3 BHK near Sargasan under 30k")
            assert f_timeout.bedrooms == 3
            assert f_timeout.budget_max == 30000.0
            assert "Sargasan" in f_timeout.localities


def test_parse_query_uses_llm_json_when_valid():
    llm_json = json.dumps({
        "intent": "search",
        "localities": ["Kudasan"],
        "city": "Gandhinagar",
        "bedrooms": 2,
        "budget_min": None,
        "budget_max": 22000,
        "furnishing_status": "furnished",
        "property_type": "apartment",
        "landmark": "Infocity",
        "keywords": ["gated", "security"],
    })
    with patch("app.services.ai_search._call_llm", return_value=llm_json):
        f = parse_query_to_filters("Family 2 BHK near Infocity under 22k")
        assert f.bedrooms == 2
        assert f.landmark == "Infocity"
        assert "Kudasan" in f.localities
        assert "security" in f.keywords


def test_history_metadata_and_title_helpers():
    now = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    cat_today, ts_today = format_history_metadata(now - timedelta(seconds=20), now=now)
    assert cat_today == "Today" and ts_today == "Just now"

    cat_yest, ts_yest = format_history_metadata(now - timedelta(days=1), now=now)
    assert cat_yest == "Yesterday" and ts_yest == "Yesterday"

    cat_week, ts_week = format_history_metadata(now - timedelta(days=3), now=now)
    assert cat_week == "Previous 7 Days" and "3 days ago" == ts_week

    assert derive_session_title("   2 BHK furnished near Infocity?  ") == "2 BHK furnished near Infocity"


# ------------------------------------------------------------------ API tests
def test_ai_search_query_and_history_crud_end_to_end(test_env):
    client, _db, _tenant, other_user, current_user_box = test_env

    # 1. Run natural-language search (creates a new persistent session)
    res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished near Kudasan under ₹22,000"},
    )
    assert res.status_code == 200, res.text
    data = res.json()

    session_id = data["session"]["id"]
    assert data["session"]["category"] == "Today"
    assert data["user_message"]["role"] == "user"
    assert data["assistant_message"]["role"] == "assistant"

    cards = data["assistant_message"]["properties"]
    assert len(cards) >= 1
    assert cards[0]["title"] == "Shivalik Parkview 2 BHK"
    assert cards[0]["badge"] == "TOP MATCH"
    assert cards[0]["matchScore"] >= 85
    # Archived listing must never appear
    assert all(c["title"] != "Archived Raysan 2 BHK" for c in cards)

    # 2. Follow-up message in same session
    follow_res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "Compare rental rates between Kudasan and Sargasan", "session_id": session_id},
    )
    assert follow_res.status_code == 200
    assert follow_res.json()["session"]["id"] == session_id
    assert "Kudasan" in follow_res.json()["assistant_message"]["content"]

    # 3. List history (with and without filter)
    hist_res = client.get("/api/v1/ai-search/history")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) == 1
    assert hist_res.json()[0]["id"] == session_id

    filtered_res = client.get("/api/v1/ai-search/history?q=Kudasan")
    assert filtered_res.status_code == 200 and len(filtered_res.json()) == 1

    # 4. Fetch single session detail (should have 4 persisted messages)
    detail_res = client.get(f"/api/v1/ai-search/history/{session_id}")
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 4

    # 5. Explicitly save a new session via POST /history
    save_res = client.post(
        "/api/v1/ai-search/history",
        json={"title": "Saved Studio Search", "preview_prompt": "Studio near Infocity"},
    )
    assert save_res.status_code == 201
    saved_id = save_res.json()["id"]

    # 6. Ownership isolation: another user cannot read or delete tenant's session
    current_user_box["user"] = other_user
    assert client.get(f"/api/v1/ai-search/history/{session_id}").status_code == 403
    assert client.delete(f"/api/v1/ai-search/history/{session_id}").status_code == 403
    assert client.get("/api/v1/ai-search/history").json() == []

    # 7. Switch back to tenant: delete single session & clear all
    current_user_box["user"] = _tenant
    assert client.delete(f"/api/v1/ai-search/history/{saved_id}").status_code == 204
    assert len(client.get("/api/v1/ai-search/history").json()) == 1

    assert client.delete("/api/v1/ai-search/history").status_code == 204
    assert client.get("/api/v1/ai-search/history").json() == []
    assert client.get(f"/api/v1/ai-search/history/{session_id}").status_code == 404


def test_ai_search_requires_authentication(test_env):
    client, *_ = test_env
    app.dependency_overrides.pop(get_current_user, None)
    assert client.post("/api/v1/ai-search/query", json={"query": "2 BHK"}).status_code == 401
    assert client.get("/api/v1/ai-search/history").status_code == 401
    assert client.delete("/api/v1/ai-search/history").status_code == 401


def test_ai_search_cors_preflight_allows_frontend_origins(test_env):
    client, *_ = test_env
    for origin in ("http://localhost:3000", "http://127.0.0.1:3000", "https://rentmatch.vercel.app"):
        resp = client.options(
            "/api/v1/ai-search/query",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == origin
        assert "authorization" in resp.headers.get("access-control-allow-headers", "").lower()


def test_ai_search_excludes_50_or_lower_and_returns_empty_with_suggestions(test_env):
    client, *_ = test_env
    # Impossible constraints for all seeded fixtures (all score <= 50%)
    res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "4 BHK unfurnished house in Adalaj under ₹5,000 with pool"},
    )
    assert res.status_code == 200, res.text
    assistant = res.json()["assistant_message"]
    assert assistant["properties"] == []
    assert "50%" in assistant["content"]
    assert "budget" in assistant["content"].lower() or "adalaj" in assistant["content"].lower()


def test_ai_search_returns_all_matches_above_50_strictly_sorted_no_top5_cap(test_env):
    client, db, _tenant, other_user, _box = test_env

    # Add 6 more matching 2 BHK Kudasan listings so total matches > 50% exceed 5
    extra_props = [
        Property(
            id=uuid.uuid4(),
            owner_id=other_user.id,
            title=f"Kudasan Match Home {i}",
            description="2 BHK flat in Kudasan with parking and security.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=Decimal(str(18000 + i * 500)),
            bedrooms=2,
            bathrooms=Decimal("2.0"),
            furnishing_status="furnished" if i % 2 == 0 else "semi-furnished",
            locality="Kudasan",
            city="Gandhinagar",
            state="Gujarat",
            status="published",
        )
        for i in range(1, 7)
    ]
    # Add a poor match (<= 50%) that must be excluded
    poor_match = Property(
        id=uuid.uuid4(),
        owner_id=other_user.id,
        title="Expensive Adalaj 5 BHK Villa",
        description="Unfurnished 5 BHK villa far from Kudasan.",
        property_type="house",
        listing_type="rent",
        monthly_rent=Decimal("65000.00"),
        bedrooms=5,
        bathrooms=Decimal("4.0"),
        furnishing_status="unfurnished",
        locality="Adalaj",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
    )
    db.add_all([*extra_props, poor_match])
    db.commit()

    res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished apartment in Kudasan under ₹22,000 with parking"},
    )
    assert res.status_code == 200, res.text
    cards = res.json()["assistant_message"]["properties"]

    # Must return more than 5 matches (no top-5 cap)
    assert len(cards) > 5
    # Every returned property must be strictly > 50% and poor match excluded
    assert all(c["matchScore"] > 50 for c in cards)
    assert all(c["title"] != "Expensive Adalaj 5 BHK Villa" for c in cards)

    # Strictly sorted descending by matchScore, and ascending by monthly_rent on ties
    for prev, curr in zip(cards, cards[1:]):
        assert prev["matchScore"] >= curr["matchScore"]
        if prev["matchScore"] == curr["matchScore"]:
            assert prev["monthly_rent"] <= curr["monthly_rent"]

    # TOP MATCH badge only on index 0
    assert cards[0]["badge"] == "TOP MATCH"
    assert all(c["badge"] is None for c in cards[1:])


def test_min_match_score_defaults_to_50_and_supports_custom_threshold(test_env):
    client, db, _tenant, other_user, _box = test_env

    # Add a partial match in Kudasan that scores between 50 and 75 (over budget & semi-furnished)
    partial_prop = Property(
        id=uuid.uuid4(),
        owner_id=other_user.id,
        title="Kudasan Mid-Match Flat",
        description="2 BHK flat in Kudasan.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("28000.00"),  # over 15% above 22000 -> 0/35 budget (scores ~62%)
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="semi-furnished",  # 5/10 furnishing
        locality="Kudasan",  # 25/25 locality
        city="Gandhinagar",
        state="Gujarat",
        status="published",
    )
    db.add(partial_prop)
    db.commit()

    query = "2 BHK furnished apartment in Kudasan under ₹22,000"

    # (a) Omitting min_match_score defaults to 50
    default_res = client.post("/api/v1/ai-search/query", json={"query": query})
    assert default_res.status_code == 200, default_res.text
    default_data = default_res.json()
    assert default_data["applied_min_match_score"] == 50
    default_cards = default_data["assistant_message"]["properties"]
    assert any(c["title"] == "Kudasan Mid-Match Flat" for c in default_cards)
    assert all(c["matchScore"] > 50 for c in default_cards)

    # (b) Custom min_match_score=75 strictly returns only listings scoring > 75
    strict_res = client.post("/api/v1/ai-search/query", json={"query": query, "min_match_score": 75})
    assert strict_res.status_code == 200, strict_res.text
    strict_data = strict_res.json()
    assert strict_data["applied_min_match_score"] == 75
    strict_cards = strict_data["assistant_message"]["properties"]
    assert len(strict_cards) >= 1
    assert all(c["matchScore"] > 75 for c in strict_cards)
    assert all(c["title"] != "Kudasan Mid-Match Flat" for c in strict_cards)


def test_min_match_score_smart_recovery_when_zero_results(test_env):
    client, *_ = test_env

    # Query where top seeded listing ("Shivalik Parkview 2 BHK") scores < 99 (or test with 99 threshold)
    # Using "2 BHK furnished in Raysan under ₹22,000" -> Kudasan/Infocity listings score around 60-80%, none > 95%
    res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished house in Raysan under ₹22,000 with pool", "min_match_score": 95},
    )
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["applied_min_match_score"] == 95
    assert data["assistant_message"]["properties"] == []

    highest = data["highest_available_score"]
    suggested = data["suggested_threshold"]
    suggested_count = data["suggested_match_count"]

    assert highest is not None and highest <= 95
    assert suggested is not None and suggested % 5 == 0
    assert suggested < highest
    assert suggested == max(0, ((highest - 1) // 5) * 5)
    assert suggested_count >= 1

    reply = data["assistant_message"]["content"]
    assert "95%" in reply
    assert f"{highest}%" in reply
    assert f"{suggested}%" in reply
    assert str(suggested_count) in reply

    # Verify querying with the suggested_threshold actually returns suggested_count properties
    retry_res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished house in Raysan under ₹22,000 with pool", "min_match_score": suggested},
    )
    assert retry_res.status_code == 200
    assert len(retry_res.json()["assistant_message"]["properties"]) == suggested_count


def test_smart_recovery_multiple_of_5_boundaries():
    from app.services.ai_search import _compute_smart_recovery

    assert _compute_smart_recovery([(78, 10000.0, None, [], None)]) == (78, 75, 1)  # type: ignore[arg-type]
    assert _compute_smart_recovery([(75, 10000.0, None, [], None)]) == (75, 70, 1)  # type: ignore[arg-type]
    assert _compute_smart_recovery([(5, 10000.0, None, [], None)]) == (5, 0, 1)  # type: ignore[arg-type]
    assert _compute_smart_recovery([(0, 10000.0, None, [], None)]) == (0, 0, 0)  # type: ignore[arg-type]
    assert _compute_smart_recovery([]) == (None, None, 0)


def test_min_match_score_validation_rejects_out_of_range(test_env):
    client, *_ = test_env
    assert client.post("/api/v1/ai-search/query", json={"query": "2 BHK", "min_match_score": -1}).status_code == 422
    assert client.post("/api/v1/ai-search/query", json={"query": "2 BHK", "min_match_score": 101}).status_code == 422


def test_ai_search_extracts_expanded_amenities_and_avoids_substring_false_positives():
    f = fallback_parse_query(
        "Quiet peaceful bachelor-friendly 2 BHK with WiFi, AC, elevator, washing machine, fridge, RO water, and pet-friendly"
    )
    kws = set(f.keywords)
    assert {"quiet", "bachelor", "wi-fi", "air conditioning", "lift", "washing machine", "fridge", "ro water", "pet friendly"}.issubset(kws)

    # Ensure word-boundary matching does NOT falsely trigger 'ac' from 'spacious' or 'ro' from 'bedroom'
    f_clean = fallback_parse_query("Spacious 2 bedroom flat in Kudasan")
    assert "air conditioning" not in f_clean.keywords
    assert "ro water" not in f_clean.keywords


def test_ai_search_scores_persisted_property_amenities(test_env):
    client, db, _tenant, other_user, _box = test_env

    # Two identical Kudasan 2 BHK listings in title/description; only one has persisted Wi-Fi + Lift + Power Backup amenities
    prop_with_amenities = Property(
        id=uuid.uuid4(),
        owner_id=other_user.id,
        title="Kudasan Prime 2 BHK",
        description="Modern 2 BHK residence in Kudasan.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("20000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Kudasan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
    )
    prop_without_amenities = Property(
        id=uuid.uuid4(),
        owner_id=other_user.id,
        title="Kudasan Plain 2 BHK",
        description="Modern 2 BHK residence in Kudasan.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("19500.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Kudasan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
    )
    db.add_all([prop_with_amenities, prop_without_amenities])
    db.flush()

    now = datetime.now(timezone.utc)
    for name in ("Wi-Fi", "Lift", "Power Backup"):
        amen = Amenity(id=uuid.uuid4(), name=name, created_at=now)
        db.add(amen)
        db.flush()
        db.add(PropertyAmenity(property_id=prop_with_amenities.id, amenity_id=amen.id))
    db.commit()

    res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished in Kudasan under ₹22,000 with WiFi, elevator, and power backup"},
    )
    assert res.status_code == 200, res.text
    cards = res.json()["assistant_message"]["properties"]
    assert cards[0]["title"] == "Kudasan Prime 2 BHK"
    assert cards[0]["matchScore"] > next(c["matchScore"] for c in cards if c["title"] == "Kudasan Plain 2 BHK")


def test_shortlist_and_visit_questions_in_ai_search(test_env):
    client, db, *_ = test_env
    props = db.query(Property).filter(Property.status == "published").all()
    assert len(props) >= 2
    p1, p2 = props[0], props[1]

    # 1. Non-shortlisted property cannot generate or save visit questions directly or via AI Search
    gen_denied = client.post(f"/api/v1/properties/{p1.id}/visit-questions/generate")
    assert gen_denied.status_code == 403

    save_denied = client.post(
        f"/api/v1/properties/{p1.id}/visit-questions/saved",
        json={"questions": ["Are maintenance charges included in the rent?"]},
    )
    assert save_denied.status_code == 403

    ai_denied = client.post(
        "/api/v1/ai-search/query",
        json={"query": f"What questions should I ask the landlord for {p1.title}?", "min_match_score": 50},
    )
    assert ai_denied.status_code == 200, ai_denied.text
    denied_msg = ai_denied.json()["assistant_message"]
    assert denied_msg["parsed_filters"]["intent"] == "visit_questions"
    assert denied_msg["properties"] == []
    assert denied_msg["visit_questions"]["shortlisted"] is False
    assert denied_msg["visit_questions"]["property_id"] == str(p1.id)
    assert denied_msg["visit_questions"]["questions"] == []

    # 2. Shortlist p1 via API and ask AI Search for visit questions about p1 with a prompt focus
    add_res = client.post(f"/api/v1/properties/{p1.id}/shortlist")
    assert add_res.status_code == 200
    assert str(p1.id) in add_res.json()

    ai_ok = client.post(
        "/api/v1/ai-search/query",
        json={
            "query": f"Give me questions to ask the landlord about water supply and parking for {p1.title}",
            "session_id": ai_denied.json()["session"]["id"],
        },
    )
    assert ai_ok.status_code == 200, ai_ok.text
    ok_data = ai_ok.json()
    ok_msg = ok_data["assistant_message"]
    assert ok_msg["properties"] == []
    vq = ok_msg["visit_questions"]
    assert vq["shortlisted"] is True
    assert vq["property_id"] == str(p1.id)
    assert len(vq["questions"]) >= 3
    assert any("water" in q.lower() or "parking" in q.lower() for q in vq["questions"])

    # 3. Verify normal property search in same session still lists matching properties
    search_res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "2 BHK furnished in Kudasan", "session_id": ok_data["session"]["id"]},
    )
    assert search_res.status_code == 200
    search_msg = search_res.json()["assistant_message"]
    assert search_msg["parsed_filters"]["intent"] == "search"
    assert len(search_msg["properties"]) >= 1
    assert search_msg["visit_questions"] is None

    # 4. Save one generated question from AI Search and confirm persisted on property & session history
    chosen_q = vq["questions"][0]
    save_ok = client.post(
        f"/api/v1/properties/{p1.id}/visit-questions/saved",
        json={"questions": [chosen_q]},
    )
    assert save_ok.status_code == 200
    assert any(item["question_text"] == chosen_q for item in save_ok.json())

    hist_res = client.get(f"/api/v1/ai-search/history/{ok_data['session']['id']}")
    assert hist_res.status_code == 200
    assistant_msgs = [m for m in hist_res.json()["messages"] if m["role"] == "assistant"]
    assert any(m.get("visit_questions") and m["visit_questions"]["questions"] == vq["questions"] for m in assistant_msgs)

    # 5. Un-shortlist p1 -> shortlist list drops p1
    del_res = client.delete(f"/api/v1/properties/{p1.id}/shortlist")
    assert del_res.status_code == 200
    assert str(p1.id) not in del_res.json()

    # 6. Multi-shortlist prompt without property name offers candidates
    client.post("/api/v1/properties/shortlist/sync", json={"property_ids": [str(p1.id), str(p2.id)]})
    multi_res = client.post(
        "/api/v1/ai-search/query",
        json={"query": "What questions should I ask the landlord during my visit?"},
    )
    assert multi_res.status_code == 200
    multi_vq = multi_res.json()["assistant_message"]["visit_questions"]
    assert multi_vq["shortlisted"] is False
    assert len(multi_vq["candidates"]) == 2

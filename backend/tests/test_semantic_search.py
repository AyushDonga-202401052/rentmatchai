"""Unit and integration tests for FR-16 semantic similarity search and embeddings."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import uuid
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.db.models import Amenity, Property, PropertyAmenity, User, UserRole
from app.main import app
from app.schemas.ai_search import ParsedSearchFilters
from app.services.ai_search import search_and_score_properties
from app.services.embeddings import (
    EMBEDDING_MODEL,
    build_property_embedding_text,
    cosine_similarity,
    generate_embedding,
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
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE user_roles (
            user_id CHAR(36) NOT NULL,
            role VARCHAR(20) NOT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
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
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))
    conn.execute(text("""
        CREATE TABLE property_images (
            id CHAR(36) PRIMARY KEY,
            property_id CHAR(36) NOT NULL,
            image_url TEXT NOT NULL,
            category VARCHAR(30) NOT NULL DEFAULT 'all',
            display_order INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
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
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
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
            property_id CHAR(36) PRIMARY KEY,
            amenity_id CHAR(36) NOT NULL
        )
    """))
    # Recreate property_amenities with composite PK so multiple amenities per property work cleanly
    conn.execute(text("DROP TABLE property_amenities"))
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
def sem_env():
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

    landlord = User(
        id=uuid.uuid4(),
        first_name="Aarav",
        last_name="Shah",
        email="landlord-sem@rentmatch.ai",
        password_hash="hashed",
        phone="+91 98765 43210",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(landlord)
    db.flush()
    db.add(UserRole(user_id=landlord.id, role="landlord", created_at=now))
    db.commit()

    def override_get_db():
        yield db

    def override_current_user():
        return landlord

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_current_user

    client = TestClient(app)
    yield client, db, landlord

    app.dependency_overrides.clear()
    db.close()


def test_cosine_similarity_edge_cases():
    assert cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(1.0)
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)
    assert cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(0.0)
    assert cosine_similarity([], []) == 0.0
    assert cosine_similarity([1.0, 0.0], [1.0]) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0


def test_build_property_embedding_text_includes_details():
    prop = Property(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        title="Sunlit Academic Retreat",
        description="Peaceful corner apartment with dedicated reading nook.",
        property_type="apartment",
        monthly_rent=Decimal("18500.00"),
        bedrooms=2,
        furnishing_status="furnished",
        locality="Kudasan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
    )
    text_repr = build_property_embedding_text(prop, ["Wi-Fi", "Power Backup"])

    assert "Sunlit Academic Retreat" in text_repr
    assert "2 BHK apartment, furnished" in text_repr
    assert "Kudasan, Gandhinagar" in text_repr
    assert "mid-range" in text_repr
    assert "Wi-Fi, Power Backup" in text_repr
    assert "dedicated reading nook" in text_repr


def test_auto_embedding_on_property_create_and_update(sem_env):
    client, db, _landlord = sem_env

    create_payload = {
        "title": "Oakwood Scholar Loft",
        "description": "Sunlit top-floor home ideal for remote researchers.",
        "property_type": "apartment",
        "monthly_rent": 19500,
        "bedrooms": 2,
        "bathrooms": 2,
        "furnishing_status": "furnished",
        "locality": "Infocity",
        "city": "Gandhinagar",
        "state": "Gujarat",
        "status": "published",
        "amenities": ["Wi-Fi", "Study Table"],
    }

    with patch("app.api.properties.generate_embedding", return_value=[0.6, 0.8, 0.0]) as mock_gen:
        resp = client.post("/api/v1/properties", json=create_payload)
        assert resp.status_code == 201
        mock_gen.assert_called_once()

    prop_id = uuid.UUID(resp.json()["id"])
    created_prop = db.query(Property).filter(Property.id == prop_id).one()
    assert created_prop.embedding == [0.6, 0.8, 0.0]
    assert created_prop.embedding_model == EMBEDDING_MODEL

    with patch("app.api.properties.generate_embedding", return_value=[0.0, 0.0, 1.0]) as mock_gen_update:
        upd = client.put(
            f"/api/v1/properties/{prop_id}",
            json={"description": "Newly added private courtyard and EV charger."},
        )
        assert upd.status_code == 200
        mock_gen_update.assert_called_once()

    db.refresh(created_prop)
    assert created_prop.embedding == [0.0, 0.0, 1.0]
    assert created_prop.embedding_model == EMBEDDING_MODEL


def test_semantic_retrieval_matches_vague_query_without_exact_keywords(sem_env):
    client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    calm_home = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Serene Library Residence",
        description="Sunlit reading room and acoustic windows away from traffic.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("19000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Sector 7",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        embedding=[1.0, 0.0, 0.0],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    party_loft = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Commercial Hub Hangout",
        description="Vibrant nightlife street near bustling food plaza.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("18000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Sargasan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        embedding=[0.0, 1.0, 0.0],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    db.add_all([calm_home, party_loft])
    db.commit()

    # Purely descriptive query with zero hard filters extracted
    with (
        patch("app.api.ai_search.parse_query_to_filters", return_value=ParsedSearchFilters()),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0, 0.0]),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "quiet place for studying"},
        )

    assert resp.status_code == 200
    body = resp.json()
    props = body["assistant_message"]["properties"]
    assert len(props) == 1
    assert props[0]["id"] == str(calm_home.id)
    assert props[0]["semanticScore"] == 100
    # 80% semantic (100) + 20% baseline (88) = 98
    assert props[0]["matchScore"] == 98
    assert "Semantic similarity: 100%" in props[0]["match_reasons"]


def test_hybrid_budget_and_semantic_ranking(sem_env):
    client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    aligned_prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Tranquil Desk Villa",
        description="Calm garden-facing rooms tailored for deep focus.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("21000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Kudasan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        # cosine similarity with [1.0, 0.0] is 0.90 -> semanticScore = 90
        embedding=[0.9, 0.43589],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    unaligned_prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Standard Metro Flat",
        description="Regular flat near shopping arcade.",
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
        # cosine similarity with [1.0, 0.0] is 0.20 -> semanticScore = 20
        embedding=[0.2, 0.9798],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    db.add_all([aligned_prop, unaligned_prop])
    db.commit()

    structured_filters = ParsedSearchFilters(budget_max=22000.0, bedrooms=2)
    with (
        patch("app.api.ai_search.parse_query_to_filters", return_value=structured_filters),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK under 22000 peaceful workspace"},
        )

    assert resp.status_code == 200
    props = resp.json()["assistant_message"]["properties"]
    assert len(props) == 2
    assert props[0]["id"] == str(aligned_prop.id)
    assert props[0]["semanticScore"] == 90
    # 70% deterministic (100) + 30% semantic (90) = 97
    assert props[0]["matchScore"] == 97
    assert props[1]["id"] == str(unaligned_prop.id)
    assert props[1]["semanticScore"] == 20
    # 70% deterministic (100) + 30% semantic (20) = 76
    assert props[1]["matchScore"] == 76


def test_graceful_fallback_when_embedding_returns_none(sem_env):
    client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Infocity Breeze 2 BHK",
        description="Furnished 2 BHK near Infocity Gate.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("20000.00"),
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
    )
    db.add(prop)
    db.commit()

    structured_filters = ParsedSearchFilters(budget_max=22000.0, bedrooms=2)
    with (
        patch("app.api.ai_search.parse_query_to_filters", return_value=structured_filters),
        patch("app.services.ai_search.generate_embedding", return_value=None),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK under 22000"},
        )

    assert resp.status_code == 200
    props = resp.json()["assistant_message"]["properties"]
    assert len(props) == 1
    assert props[0]["matchScore"] == 100
    assert props[0]["semanticScore"] is None


def test_semantic_hybrid_respects_min_match_score_and_smart_recovery(sem_env):
    client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="PDPU Courtyard 2 BHK",
        description="Neat 2 BHK flat near PDPU Road.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("21000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Raisan",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        # cosine similarity with [1.0, 0.0] is ~0.53 -> semanticScore = 53
        # 70% * 100 + 30% * 53 = 85.9 -> 86
        embedding=[0.53, 0.847998],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    db.add(prop)
    db.commit()

    structured_filters = ParsedSearchFilters(budget_max=22000.0, bedrooms=2)
    with (
        patch("app.api.ai_search.parse_query_to_filters", return_value=structured_filters),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]),
    ):
        resp = client.post(
            "/api/v1/ai-search/query",
            json={"query": "2 BHK under 22000", "min_match_score": 95},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["assistant_message"]["properties"] == []
    assert body["applied_min_match_score"] == 95
    assert body["highest_available_score"] == 86
    assert body["suggested_threshold"] == 85
    assert body["suggested_match_count"] == 1


def test_generate_embedding_passes_api_key_via_header_and_sanitizes_logs(caplog):
    secret_key = "test-secret-gemini-key-xyz"
    mock_response = MagicMock()
    mock_response.json.return_value = {"embedding": {"values": [0.1, 0.2, 0.3]}}
    mock_response.raise_for_status.return_value = None

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_response

    with (
        patch.object(settings, "GEMINI_API_KEY", secret_key),
        patch("app.services.embeddings.httpx.Client", return_value=mock_client),
    ):
        vec = generate_embedding("quiet sunny 2 BHK")

    assert vec == [0.1, 0.2, 0.3]
    mock_client.post.assert_called_once()
    called_url = mock_client.post.call_args.args[0]
    called_headers = mock_client.post.call_args.kwargs.get("headers") or {}
    assert "key=" not in called_url
    assert secret_key not in called_url
    assert called_headers.get("x-goog-api-key") == secret_key

    # Verify HTTPStatusError warning log never leaks the secret key or raw URL/headers
    err_response = httpx.Response(
        status_code=403,
        request=httpx.Request("POST", called_url, headers=called_headers),
    )
    mock_client.post.side_effect = httpx.HTTPStatusError(
        f"Forbidden for {secret_key}",
        request=err_response.request,
        response=err_response,
    )
    with (
        caplog.at_level("WARNING", logger="rentmatch.embeddings"),
        patch.object(settings, "GEMINI_API_KEY", secret_key),
        patch("app.services.embeddings.httpx.Client", return_value=mock_client),
    ):
        failed_vec = generate_embedding("quiet sunny 2 BHK")

    assert failed_vec is None
    assert "403" in caplog.text
    assert secret_key not in caplog.text


def test_search_does_not_lazily_embed_missing_properties(sem_env):
    _client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    prop_without_vec_1 = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Sector 21 Unembedded 2 BHK",
        description="Furnished apartment near park.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("19000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Sector 21",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        embedding=None,
        embedding_model=None,
        created_at=now,
        updated_at=now,
    )
    prop_without_vec_2 = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Kudasan Unembedded 2 BHK",
        description="Spacious corner 2 BHK flat.",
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
        embedding=None,
        embedding_model=None,
        created_at=now,
        updated_at=now,
    )
    db.add_all([prop_without_vec_1, prop_without_vec_2])
    db.commit()

    filters = ParsedSearchFilters(budget_max=22000.0, bedrooms=2)
    with (
        patch.object(settings, "GEMINI_API_KEY", "test-key"),
        patch("app.services.ai_search.generate_embedding", return_value=[1.0, 0.0]) as mock_gen,
    ):
        outcome = search_and_score_properties(
            db=db,
            filters=filters,
            user_id=landlord.id,
            query_text="2 BHK under 22000",
        )

    # Must only call generate_embedding once (for the user's search query), never per listing
    mock_gen.assert_called_once_with("2 BHK under 22000")
    assert len(outcome.cards) == 2
    assert all(card.semanticScore is None for card in outcome.cards)
    assert all(card.matchScore == 100 for card in outcome.cards)
    db.refresh(prop_without_vec_1)
    db.refresh(prop_without_vec_2)
    assert prop_without_vec_1.embedding is None
    assert prop_without_vec_2.embedding is None


def test_update_clears_stale_embedding_when_reembedding_fails(sem_env):
    client, db, landlord = sem_env
    now = datetime.now(timezone.utc)

    prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Stale Vector Test Flat",
        description="Initial furnished flat.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=Decimal("18000.00"),
        bedrooms=2,
        bathrooms=Decimal("2.0"),
        furnishing_status="furnished",
        locality="Infocity",
        city="Gandhinagar",
        state="Gujarat",
        status="published",
        embedding=[0.4, 0.6, 0.7],
        embedding_model=EMBEDDING_MODEL,
        created_at=now,
        updated_at=now,
    )
    db.add(prop)
    db.commit()

    with patch("app.api.properties.generate_embedding", return_value=None) as mock_gen:
        resp = client.put(
            f"/api/v1/properties/{prop.id}",
            json={"monthly_rent": 24000, "description": "Renovated luxury suite."},
        )
        assert resp.status_code == 200
        mock_gen.assert_called_once()

    db.refresh(prop)
    assert prop.embedding is None
    assert prop.embedding_model is None

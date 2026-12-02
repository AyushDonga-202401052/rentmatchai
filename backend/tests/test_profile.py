"""Profile preference validation tests."""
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
from app.db.models import RentalPreference, User
from app.main import app


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


@event.listens_for(RentalPreference, "before_insert")
def _set_preference_defaults(_mapper, _connection, preference):
    now = datetime.now(timezone.utc)
    if preference.id is None:
        preference.id = uuid.uuid4()
    if preference.created_at is None:
        preference.created_at = now
    if preference.updated_at is None:
        preference.updated_at = now


@pytest.fixture()
def profile_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE rental_preferences (
                id CHAR(36) PRIMARY KEY,
                user_id CHAR(36) NOT NULL UNIQUE,
                property_type VARCHAR(30),
                budget_min NUMERIC(12, 2),
                budget_max NUMERIC(12, 2),
                city VARCHAR(100),
                furnishing_status VARCHAR(20),
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
        """))

    session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = session_factory()
    now = datetime.now(timezone.utc)
    user = User(
        id=uuid.uuid4(),
        first_name="Preference",
        last_name="Tester",
        email="preference@example.com",
        is_active=True,
        created_at=now,
        updated_at=now,
    )

    def override_get_db():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as client:
        yield client, db, user
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def test_preferences_budget_min_above_max_gets_a_422(profile_env):
    client, db, _user = profile_env

    response = client.put(
        "/api/v1/profile/preferences",
        json={"budget_min": 30000, "budget_max": 10000},
    )

    assert response.status_code == 422
    assert "Minimum budget cannot be more than maximum budget." in response.text
    assert db.query(RentalPreference).count() == 0


@pytest.mark.parametrize(
    ("initial", "partial_update"),
    [
        (
            {"budget_min": 5000, "budget_max": 10000},
            {"budget_min": 30000},
        ),
        (
            {"budget_min": 30000, "budget_max": 40000},
            {"budget_max": 10000},
        ),
    ],
)
def test_preferences_partial_update_checks_saved_budget(profile_env, initial, partial_update):
    client, db, _user = profile_env
    initial_response = client.put("/api/v1/profile/preferences", json=initial)
    assert initial_response.status_code == 200, initial_response.text

    response = client.put("/api/v1/profile/preferences", json=partial_update)

    assert response.status_code == 422
    assert "Minimum budget cannot be more than maximum budget." in response.text
    db.expire_all()
    saved = db.query(RentalPreference).one()
    assert saved.budget_min == initial["budget_min"]
    assert saved.budget_max == initial["budget_max"]


def test_preferences_reject_negative_budgets(profile_env):
    client, _db, _user = profile_env

    response = client.put("/api/v1/profile/preferences", json={"budget_min": -1})

    assert response.status_code == 422

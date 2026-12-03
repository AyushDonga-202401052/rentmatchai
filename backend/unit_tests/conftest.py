"""Shared set-up: a real PostgreSQL test database built with the project's Alembic migrations.

Set UNIT_DATABASE_URL to use another server. The database name must end in _test.
No outside service is called: all AI, email, Google and Maps keys are blanked.
"""
import os
import uuid

URL = os.environ.get("UNIT_DATABASE_URL", "postgresql+psycopg2://rentmatch:rentmatch@127.0.0.1:5432/rentmatch_unit_test")
assert URL.endswith("_test"), "refusing to run: the database name must end in _test"
os.environ["DATABASE_URL"] = URL
os.environ["SECRET_KEY"] = "unit-test-secret-key-0123456789abcdef0123"
os.environ["ENVIRONMENT"] = "development"

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings

OUTSIDE = ("GEMINI_API_KEY", "OPENAI_API_KEY", "GOOGLE_MAPS_API_KEY", "RESEND_API_KEY", "GOOGLE_CLIENT_ID",
           "RESEND_FROM_EMAIL", "RESEND_FORGET_OTP_TEMPLATE_ID", "RESEND_WELCOME_TEMPLATE_ID",
           "RESEND_EMAIL_OTP_TEMPLATE_ID", "RESEND_PASSWORD_CHANGED_TEMPLATE_ID")


def _make_database():
    url = make_url(URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


_make_database()
backend = Path(__file__).resolve().parents[1]
cfg = Config(str(backend / "alembic.ini"))
cfg.set_main_option("script_location", str(backend / "alembic"))
command.upgrade(cfg, "head")

from app.core import database
from app.core.security import create_access_token, get_password_hash
from app.db import models
from app.main import app

PASSWORD = "Passw0rd123"
_HASH = get_password_hash(PASSWORD)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in OUTSIDE:
        monkeypatch.setattr(settings, name, None)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    yield
    app.dependency_overrides.clear()
    with database.engine.begin() as conn:
        names = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'")).scalars().all()
        conn.execute(text("TRUNCATE " + ", ".join(f'"{n}"' for n in names) + " CASCADE"))


@pytest.fixture
def db():
    session = database.SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def make_user(db):
    def make(role="tenant", email=None, phone="9876543210", **fields):
        fields.setdefault("password_hash", _HASH)
        fields.setdefault("first_name", "Test")
        fields.setdefault("last_name", "Person")
        user = models.User(email=email or f"{uuid.uuid4().hex[:8]}@example.com", phone=phone, **fields)
        db.add(user)
        db.flush()
        if role:
            db.add(models.UserRole(user_id=user.id, role=role))
        db.commit()
        db.refresh(user)
        user.headers = {"Authorization": f"Bearer {create_access_token(str(user.id))}"}
        return user
    return make


@pytest.fixture
def make_property(db, make_user):
    def make(owner=None, amenities=(), **fields):
        owner = owner or make_user("landlord")
        data = dict(title="Sunny flat", description="A bright home", property_type="apartment", monthly_rent=15000,
                    bedrooms=2, city="Gandhinagar", state="Gujarat", locality="Kudasan",
                    furnishing_status="furnished", status="published")
        data.update(fields)
        prop = models.Property(owner_id=owner.id, **data)
        db.add(prop)
        db.flush()
        for name in amenities:
            amenity = db.query(models.Amenity).filter(models.Amenity.name == name).first()
            if amenity is None:
                amenity = models.Amenity(name=name)
                db.add(amenity)
                db.flush()
            db.add(models.PropertyAmenity(property_id=prop.id, amenity_id=amenity.id))
        db.commit()
        db.refresh(prop)
        return prop
    return make


class FakeResponse:
    def __init__(self, data=None, status=200, error=None):
        self.data, self.status_code, self.error, self.text = data, status, error, "body"

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.data


@pytest.fixture
def fake_http(monkeypatch):
    """Replace httpx.Client; give it one response (or exception) per call."""
    import httpx

    def install(*replies):
        calls, queue = [], list(replies)

        class Client:
            def __init__(self, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def _reply(self, url, **kwargs):
                calls.append((url, kwargs))
                reply = queue.pop(0)
                if isinstance(reply, Exception):
                    raise reply
                return reply

            get = post = _reply

        monkeypatch.setattr(httpx, "Client", Client)
        return calls
    return install

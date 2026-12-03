from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_current_user
from app.core.database import get_db
from app.db.models import Base, Property, User, UserRole
from app.main import app


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


@pytest.fixture()
def admin_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine,
        tables=[User.__table__, UserRole.__table__, Property.__table__],
    )
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    admin = User(
        id=uuid.uuid4(),
        first_name="Ada",
        last_name="Admin",
        email="admin@example.com",
        password_hash="admin-secret-hash",
        google_sub="admin-google-secret",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    tenant = User(
        id=uuid.uuid4(),
        first_name="Terry",
        last_name="Tenant",
        email="tenant@example.com",
        password_hash="tenant-secret-hash",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    landlord = User(
        id=uuid.uuid4(),
        first_name="Lee",
        last_name="Landlord",
        email="landlord@example.com",
        password_hash="landlord-secret-hash",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add_all([admin, tenant, landlord])
    db.flush()
    db.add_all([
        UserRole(user_id=admin.id, role="admin", created_at=now),
        UserRole(user_id=tenant.id, role="tenant", created_at=now),
        UserRole(user_id=landlord.id, role="landlord", created_at=now),
        Property(
            id=uuid.uuid4(),
            owner_id=landlord.id,
            title="Central apartment",
            description="A clean property listing for admin review.",
            property_type="apartment",
            listing_type="rent",
            monthly_rent=25000,
            bedrooms=2,
            bathrooms=2,
            city="Ahmedabad",
            state="Gujarat",
            status="published",
            created_at=now,
            updated_at=now,
        ),
    ])
    db.commit()
    principal = {"user": admin}

    def override_get_db():
        yield db

    def override_get_current_user():
        return principal["user"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    with TestClient(app) as client:
        yield client, db, principal, tenant, landlord

    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


def test_admin_can_list_safe_user_and_property_data(admin_env):
    client, _db, _principal, _tenant, _landlord = admin_env

    users_response = client.get("/api/v1/admin/users")
    properties_response = client.get("/api/v1/admin/properties")

    assert users_response.status_code == 200
    users_page = users_response.json()
    assert users_page["total"] == 3
    admin_item = next(item for item in users_page["items"] if item["email"] == "admin@example.com")
    assert set(admin_item) == {
        "id", "first_name", "last_name", "email", "role", "is_active", "created_at"
    }
    assert admin_item["role"] == "admin"
    assert "admin-secret-hash" not in users_response.text
    assert "admin-google-secret" not in users_response.text

    assert properties_response.status_code == 200
    properties_page = properties_response.json()
    assert properties_page["total"] == 1
    assert properties_page["items"][0]["owner_name"] == "Lee Landlord"
    assert properties_page["items"][0]["monthly_rent"] == "25000.00"
    assert "password_hash" not in properties_response.text


@pytest.mark.parametrize("role", ["tenant", "landlord"])
def test_non_admin_roles_are_denied_admin_endpoints(admin_env, role):
    client, _db, principal, tenant, landlord = admin_env
    principal["user"] = tenant if role == "tenant" else landlord

    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/properties").status_code == 403


def test_admin_property_list_handles_no_results_and_pagination(admin_env):
    client, db, _principal, _tenant, _landlord = admin_env
    db.query(Property).delete()
    db.commit()

    response = client.get("/api/v1/admin/properties?skip=0&limit=10")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "skip": 0, "limit": 10}
    assert client.get("/api/v1/admin/users?limit=101").status_code == 422


def test_admin_user_list_respects_page_bounds(admin_env):
    client, _db, _principal, _tenant, _landlord = admin_env

    response = client.get("/api/v1/admin/users?skip=1&limit=1")

    assert response.status_code == 200
    page = response.json()
    assert len(page["items"]) == 1
    assert page["total"] == 3
    assert page["skip"] == 1
    assert page["limit"] == 1


def test_admin_can_delete_property_and_users(admin_env):
    client, db, principal, tenant, landlord = admin_env
    admin = principal["user"]
    prop = db.query(Property).filter(Property.owner_id == landlord.id).one()

    # Non-admin cannot delete via admin endpoints
    principal["user"] = tenant
    assert client.delete(f"/api/v1/admin/properties/{prop.id}").status_code == 403
    assert client.delete(f"/api/v1/admin/users/{landlord.id}").status_code == 403

    # Admin cannot delete own account via admin endpoint
    principal["user"] = admin
    assert client.delete(f"/api/v1/admin/users/{admin.id}").status_code == 400

    # Admin can delete a property
    prop_del = client.delete(f"/api/v1/admin/properties/{prop.id}")
    assert prop_del.status_code == 204
    assert db.query(Property).filter(Property.id == prop.id).first() is None

    # Admin can delete a landlord even when they own properties
    new_prop = Property(
        id=uuid.uuid4(),
        owner_id=landlord.id,
        title="Cascade Test Listing",
        description="A clean property listing owned by landlord.",
        property_type="apartment",
        listing_type="rent",
        monthly_rent=22000,
        bedrooms=2,
        bathrooms=1,
        city="Ahmedabad",
        state="Gujarat",
        status="published",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(new_prop)
    db.commit()

    user_del = client.delete(f"/api/v1/admin/users/{landlord.id}")
    assert user_del.status_code == 204
    assert db.query(User).filter(User.id == landlord.id).first() is None
    assert db.query(Property).filter(Property.owner_id == landlord.id).count() == 0


def test_tenant_and_landlord_can_delete_own_account_but_admin_cannot(admin_env):
    client, db, principal, tenant, landlord = admin_env
    admin = principal["user"]

    # Admin cannot self-delete on /profile/
    principal["user"] = admin
    assert client.delete("/api/v1/profile/").status_code == 403

    # Tenant can self-delete
    principal["user"] = tenant
    assert client.delete("/api/v1/profile/").status_code == 204
    assert db.query(User).filter(User.id == tenant.id).first() is None

    # Landlord with properties can self-delete
    principal["user"] = landlord
    assert client.delete("/api/v1/profile/").status_code == 204
    assert db.query(User).filter(User.id == landlord.id).first() is None
    assert db.query(Property).filter(Property.owner_id == landlord.id).count() == 0

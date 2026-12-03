"""Tests for forgot-password OTP generation, verification, rate limiting, and password reset."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_password_hash, hash_otp
from app.db.models import PasswordResetOtp, User, UserRole
from app.api.deps import get_current_user
from app.main import app
from app.services.email import (
    send_email_verification_otp_email,
    send_password_changed_email,
    send_password_reset_otp_email,
    send_welcome_email,
)


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(_type, _compiler, **_kw):
    return "CHAR(36)"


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
        CREATE TABLE password_reset_otps (
            id CHAR(36) PRIMARY KEY,
            user_id CHAR(36) NOT NULL,
            email VARCHAR(255) NOT NULL,
            otp_hash VARCHAR(64) NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            is_verified BOOLEAN NOT NULL DEFAULT 0,
            used_at DATETIME,
            expires_at DATETIME NOT NULL,
            created_at DATETIME NOT NULL
        )
    """))
    conn.execute(text("""
        CREATE TABLE email_verification_otps (
            id CHAR(36) PRIMARY KEY,
            email VARCHAR(255) NOT NULL,
            otp_hash VARCHAR(64) NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            is_verified BOOLEAN NOT NULL DEFAULT 0,
            used_at DATETIME,
            expires_at DATETIME NOT NULL,
            created_at DATETIME NOT NULL
        )
    """))


@pytest.fixture()
def test_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as conn:
        _setup_sqlite_schema(conn)

    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = SessionLocal()
    now = datetime.now(timezone.utc)

    active_user = User(
        id=uuid.uuid4(),
        first_name="Asha",
        last_name="Rao",
        email="asha@example.com",
        password_hash=get_password_hash("OldSecret123"),
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    google_user = User(
        id=uuid.uuid4(),
        first_name="Vikram",
        last_name="Shah",
        email="vikram@example.com",
        password_hash=None,
        google_sub="google-sub-123",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    inactive_user = User(
        id=uuid.uuid4(),
        first_name="Disabled",
        last_name="User",
        email="disabled@example.com",
        password_hash=get_password_hash("OldSecret123"),
        is_active=False,
        created_at=now,
        updated_at=now,
    )
    db.add_all([active_user, google_user, inactive_user])
    db.flush()
    db.add_all([
        UserRole(user_id=active_user.id, role="tenant", created_at=now),
        UserRole(user_id=google_user.id, role="landlord", created_at=now),
    ])
    db.commit()

    def _override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)

    try:
        yield client, db, active_user, google_user
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_forgot_password_unknown_and_inactive_accounts_return_generic_200(test_env):
    client, db, *_ = test_env
    with patch("app.api.auth.send_password_reset_otp_email") as send_mock:
        r1 = client.post("/api/v1/forgot-password", json={"email": "nobody@example.com"})
        r2 = client.post("/api/v1/forgot-password", json={"email": "disabled@example.com"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["message"] == r2.json()["message"]
    send_mock.assert_not_called()
    assert db.execute(select(PasswordResetOtp)).scalars().all() == []


def test_full_forgot_password_flow_verify_reset_and_login(test_env):
    client, db, active_user, _ = test_env
    captured = {}

    def _fake_send(to_email: str, otp: str, expires_minutes: int, user_name: str = "there") -> None:
        captured["email"] = to_email
        captured["otp"] = otp
        captured["expires"] = expires_minutes
        captured["user_name"] = user_name

    with patch("app.api.auth.send_password_reset_otp_email", side_effect=_fake_send):
        res_send = client.post("/api/v1/forgot-password", json={"email": "  ASHA@Example.com "})

    assert res_send.status_code == 200
    otp = captured["otp"]
    assert captured["email"] == "asha@example.com"
    assert captured["user_name"] == "Asha Rao"
    assert len(otp) == 6 and otp.isdigit()

    # OTP is hashed in DB, never stored in plaintext
    record = db.execute(select(PasswordResetOtp).where(PasswordResetOtp.user_id == active_user.id)).scalar_one()
    assert record.otp_hash != otp

    # Verify OTP step succeeds without consuming it
    res_verify = client.post("/api/v1/verify-otp", json={"email": "Asha@Example.com", "otp": otp})
    assert res_verify.status_code == 200
    assert res_verify.json()["valid"] is True

    # Reset password step succeeds and consumes OTP
    res_reset = client.post(
        "/api/v1/reset-password",
        json={"email": "asha@example.com", "otp": otp, "new_password": "NewStrongPassword!1"},
    )
    assert res_reset.status_code == 200

    # Reusing the same OTP must fail
    res_replay = client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": otp})
    assert res_replay.status_code == 400

    # Old password fails, new password logs in
    old_login = client.post("/api/v1/login", data={"username": "asha@example.com", "password": "OldSecret123"})
    assert old_login.status_code == 400
    new_login = client.post("/api/v1/login", data={"username": "asha@example.com", "password": "NewStrongPassword!1"})
    assert new_login.status_code == 200
    assert new_login.json()["token_type"] == "bearer"


def test_wrong_otp_locks_after_max_attempts(test_env):
    client, _, *_ = test_env
    captured = {}

    with patch(
        "app.api.auth.send_password_reset_otp_email",
        side_effect=lambda _email, otp, _exp, **_kw: captured.update({"otp": otp}),
    ):
        assert client.post("/api/v1/forgot-password", json={"email": "asha@example.com"}).status_code == 200

    wrong_otp = "000000" if captured["otp"] != "000000" else "999999"
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        res = client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": wrong_otp})
        assert res.status_code == 400

    # Even the real OTP is rejected once attempts are exhausted
    res_locked = client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": captured["otp"]})
    assert res_locked.status_code == 400
    assert "Too many failed" in res_locked.json()["detail"]


def test_expired_otp_is_rejected(test_env):
    client, db, active_user, _ = test_env
    captured = {}

    with patch(
        "app.api.auth.send_password_reset_otp_email",
        side_effect=lambda _email, otp, _exp, **_kw: captured.update({"otp": otp}),
    ):
        assert client.post("/api/v1/forgot-password", json={"email": "asha@example.com"}).status_code == 200

    record = db.execute(select(PasswordResetOtp).where(PasswordResetOtp.user_id == active_user.id)).scalar_one()
    record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    res = client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": captured["otp"]})
    assert res.status_code == 400


def test_resend_cooldown_and_previous_otp_invalidation(test_env):
    client, db, active_user, _ = test_env
    otps: list[str] = []

    with patch(
        "app.api.auth.send_password_reset_otp_email",
        side_effect=lambda _email, otp, _exp, **_kw: otps.append(otp),
    ):
        assert client.post("/api/v1/forgot-password", json={"email": "asha@example.com"}).status_code == 200
        # Immediate resend triggers 429 cooldown
        res_fast = client.post("/api/v1/forgot-password", json={"email": "asha@example.com"})
        assert res_fast.status_code == 429

        # Backdate created_at beyond cooldown window
        record = db.execute(select(PasswordResetOtp).where(PasswordResetOtp.user_id == active_user.id)).scalar_one()
        record.created_at = datetime.now(timezone.utc) - timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS + 5)
        db.commit()

        assert client.post("/api/v1/forgot-password", json={"email": "asha@example.com"}).status_code == 200

    assert len(otps) == 2
    # New OTP works
    assert client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": otps[1]}).status_code == 200
    # Old OTP is rejected if different
    if otps[0] != otps[1]:
        assert client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": otps[0]}).status_code == 400


def test_google_only_accounts_cannot_request_or_use_password_reset_otp(test_env):
    client, db, _, google_user = test_env
    expected_detail = (
        "Your account is registered using Google Sign-In. Please continue using Google to "
        "access your account. Password reset is not available for Google-authenticated accounts."
    )
    with patch("app.api.auth.send_password_reset_otp_email") as send_mock:
        forgot_response = client.post(
            "/api/v1/forgot-password",
            json={"email": google_user.email},
        )

    assert forgot_response.status_code == 403
    assert forgot_response.json()["detail"] == expected_detail
    send_mock.assert_not_called()
    assert db.execute(
        select(PasswordResetOtp).where(PasswordResetOtp.user_id == google_user.id)
    ).scalars().all() == []

    otp = "123456"
    now = datetime.now(timezone.utc)
    existing_otp = PasswordResetOtp(
        user_id=google_user.id,
        email=google_user.email,
        otp_hash=hash_otp(google_user.email, otp),
        expires_at=now + timedelta(minutes=5),
        created_at=now,
    )
    db.add(existing_otp)
    db.commit()

    verify_response = client.post(
        "/api/v1/verify-otp",
        json={"email": google_user.email, "otp": otp},
    )
    reset_response = client.post(
        "/api/v1/reset-password",
        json={
            "email": google_user.email,
            "otp": otp,
            "new_password": "short",
        },
    )

    assert verify_response.status_code == 403
    assert verify_response.json()["detail"] == expected_detail
    assert reset_response.status_code == 403
    assert reset_response.json()["detail"] == expected_detail
    db.refresh(google_user)
    assert google_user.password_hash is None


def test_google_signin_does_not_create_unknown_account_but_signup_saves_role(test_env):
    client, db, *_ = test_env
    google_claims = {
        "email": "new-google-user@example.com",
        "email_verified": True,
        "sub": "new-google-sub",
        "given_name": "New",
        "family_name": "User",
        "name": "New User",
    }

    with (
        patch.object(settings, "GOOGLE_CLIENT_ID", "test-google-client"),
        patch("app.api.auth.id_token.verify_oauth2_token", return_value=google_claims),
        patch("app.api.auth.send_welcome_email"),
    ):
        signin_response = client.post(
            "/api/v1/google",
            json={"token": "valid-google-token", "mode": "signin"},
        )
        assert signin_response.status_code == 404
        assert signin_response.json()["detail"] == (
            "No account found with this Google account. Please create a new account "
            "using the Create Account option."
        )
        assert db.execute(
            select(User).where(User.email == google_claims["email"])
        ).scalar_one_or_none() is None

        signup_response = client.post(
            "/api/v1/google",
            json={
                "token": "valid-google-token",
                "mode": "signup",
                "role": "landlord",
            },
        )

    assert signup_response.status_code == 200, signup_response.text
    created_user = db.execute(
        select(User).where(User.email == google_claims["email"])
    ).scalar_one()
    role = db.execute(
        select(UserRole.role).where(UserRole.user_id == created_user.id)
    ).scalar_one()
    assert created_user.google_sub == google_claims["sub"]
    assert role == "landlord"


def test_resend_template_payloads_for_forget_otp_and_welcome():
    ok_resp = MagicMock()
    ok_resp.raise_for_status = MagicMock()

    with (
        patch.object(settings, "RESEND_API_KEY", "re_test_123"),
        patch.object(settings, "RESEND_FROM_EMAIL", None),
        patch.object(settings, "RESEND_FORGET_OTP_TEMPLATE_ID", "tpl_forget_otp"),
        patch.object(settings, "RESEND_WELCOME_TEMPLATE_ID", "tpl_welcome"),
        patch.object(settings, "RESEND_EMAIL_OTP_TEMPLATE_ID", "tpl_verify_email"),
        patch("app.services.email.httpx.post", return_value=ok_resp) as post_mock,
    ):
        send_password_reset_otp_email("asha@example.com", "654321", 10, user_name="Asha Rao")
        send_welcome_email("asha@example.com", "Asha Rao", "tenant")
        send_welcome_email("owner@example.com", "Vikram Shah", "landlord")
        send_email_verification_otp_email(
            "rohan@example.com",
            "112233",
            10,
            user_name="Rohan Mehta",
            role="landlord",
        )

    assert post_mock.call_count == 4

    otp_payload = post_mock.call_args_list[0].kwargs["json"]
    assert otp_payload["template"] == {
        "id": "tpl_forget_otp",
        "variables": {"USER_NAME": "Asha Rao", "FORGET_OTP": "654321"},
    }
    assert "from" not in otp_payload
    assert "html" not in otp_payload and "text" not in otp_payload

    tenant_payload = post_mock.call_args_list[1].kwargs["json"]
    assert tenant_payload["template"] == {
        "id": "tpl_welcome",
        "variables": {"USER_NAME": "Asha Rao", "ACCOUNT_TYPE": "Tenant"},
    }
    assert "from" not in tenant_payload

    owner_payload = post_mock.call_args_list[2].kwargs["json"]
    assert owner_payload["template"] == {
        "id": "tpl_welcome",
        "variables": {"USER_NAME": "Vikram Shah", "ACCOUNT_TYPE": "Property Owner"},
    }
    assert "from" not in owner_payload

    verify_payload = post_mock.call_args_list[3].kwargs["json"]
    assert verify_payload["template"] == {
        "id": "tpl_verify_email",
        "variables": {
            "USER_NAME": "Rohan Mehta",
            "OTP": "112233",
            "ACCOUNT_TYPE": "Property Owner",
        },
    }
    assert "from" not in verify_payload
    assert "html" not in verify_payload and "text" not in verify_payload


def test_welcome_email_is_best_effort_and_never_raises():
    with (
        patch.object(settings, "RESEND_API_KEY", "re_test_123"),
        patch.object(settings, "RESEND_WELCOME_TEMPLATE_ID", "tpl_welcome"),
        patch("app.services.email.httpx.post", side_effect=RuntimeError("network down")),
    ):
        send_welcome_email("asha@example.com", "Asha Rao", "tenant")


def test_register_requires_verified_email_otp(test_env):
    client, *_ = test_env
    captured = {}

    # 1. Existing user email is rejected upfront before sending OTP
    assert client.post("/api/v1/send-email-otp", json={"email": "asha@example.com"}).status_code == 400

    # 2. Registering without OTP fails (422)
    no_otp_res = client.post(
        "/api/v1/register",
        json={
            "first_name": "Rohan",
            "last_name": "Mehta",
            "email": "rohan@example.com",
            "password": "Password123!",
            "role": "tenant",
        },
    )
    assert no_otp_res.status_code == 422

    # 3. Send signup OTP
    with patch(
        "app.api.auth.send_email_verification_otp_email",
        side_effect=lambda to_email, otp, _exp, user_name="there", role="tenant": captured.update(
            {"email": to_email, "otp": otp, "user_name": user_name, "role": role}
        ),
    ):
        send_res = client.post(
            "/api/v1/send-email-otp",
            json={
                "email": "  Rohan@Example.com ",
                "first_name": "Rohan",
                "last_name": "Mehta",
                "role": "tenant",
            },
        )
    assert send_res.status_code == 200
    assert captured["email"] == "rohan@example.com"
    assert captured["user_name"] == "Rohan Mehta"
    assert captured["role"] == "tenant"
    otp = captured["otp"]

    # 4. Registering with unverified OTP is rejected even when OTP matches
    unverified_res = client.post(
        "/api/v1/register",
        json={
            "first_name": "Rohan",
            "last_name": "Mehta",
            "email": "rohan@example.com",
            "password": "Password123!",
            "role": "tenant",
            "otp": otp,
        },
    )
    assert unverified_res.status_code == 400
    assert "verify your email" in unverified_res.json()["detail"].lower()

    # 5. Verify OTP, then register succeeds and consumes OTP
    verify_res = client.post("/api/v1/verify-email-otp", json={"email": "rohan@example.com", "otp": otp})
    assert verify_res.status_code == 200
    assert verify_res.json()["valid"] is True

    with patch("app.api.auth.send_welcome_email") as welcome_mock:
        reg_res = client.post(
            "/api/v1/register",
            json={
                "first_name": "Rohan",
                "last_name": "Mehta",
                "email": "rohan@example.com",
                "password": "Password123!",
                "role": "tenant",
                "otp": otp,
            },
        )
    assert reg_res.status_code == 201
    assert reg_res.json()["email"] == "rohan@example.com"
    welcome_mock.assert_called_once_with("rohan@example.com", "Rohan Mehta", "tenant")

    # 6. Replaying same OTP fails and new user can log in
    assert client.post("/api/v1/verify-email-otp", json={"email": "rohan@example.com", "otp": otp}).status_code == 400
    login_res = client.post("/api/v1/login", data={"username": "rohan@example.com", "password": "Password123!"})
    assert login_res.status_code == 200


def test_send_password_changed_email_uses_resend_template_and_is_best_effort(monkeypatch):
    from app.core.config import settings

    captured_payloads = []

    class DummyResponse:
        def raise_for_status(self):
            return None

    def fake_post(url, headers=None, json=None, timeout=10.0):
        captured_payloads.append((url, headers, json))
        return DummyResponse()

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key")
    monkeypatch.setattr(settings, "RESEND_FROM_EMAIL", None)
    monkeypatch.setattr(settings, "RESEND_PASSWORD_CHANGED_TEMPLATE_ID", "tmpl_pwd_changed")
    monkeypatch.setattr("app.services.email.httpx.post", fake_post)

    send_password_changed_email("rohan@example.com", "Rohan Mehta", "tenant")
    send_password_changed_email("owner@example.com", "Anita Rao", "landlord")

    assert len(captured_payloads) == 2
    _, _, tenant_payload = captured_payloads[0]
    assert tenant_payload == {
        "to": ["rohan@example.com"],
        "template": {
            "id": "tmpl_pwd_changed",
            "variables": {
                "USER_NAME": "Rohan Mehta",
                "ACCOUNT_TYPE": "Tenant",
            },
        },
    }
    assert "from" not in tenant_payload
    assert "html" not in tenant_payload
    assert "text" not in tenant_payload

    _, _, landlord_payload = captured_payloads[1]
    assert landlord_payload["template"]["variables"] == {
        "USER_NAME": "Anita Rao",
        "ACCOUNT_TYPE": "Property Owner",
    }

    def failing_post(*args, **kwargs):
        raise RuntimeError("resend outage")

    monkeypatch.setattr("app.services.email.httpx.post", failing_post)
    send_password_changed_email("rohan@example.com", "Rohan Mehta", "tenant")


def test_password_change_and_reset_trigger_security_email(test_env):
    client, _db, active_user, _ = test_env

    # 1. Authenticated change-password triggers security email
    app.dependency_overrides[get_current_user] = lambda: active_user
    try:
        with patch("app.api.profile.send_password_changed_email") as profile_email_mock:
            change_res = client.post(
                "/api/v1/profile/change-password",
                json={"current_password": "OldSecret123", "new_password": "MidPassword123!"},
            )
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert change_res.status_code == 200
    profile_email_mock.assert_called_once_with("asha@example.com", "Asha Rao", "tenant")

    # 2. Forgot-password reset triggers security email
    captured = {}
    with patch(
        "app.api.auth.send_password_reset_otp_email",
        side_effect=lambda _email, otp, _exp, **_kw: captured.update({"otp": otp}),
    ):
        req_res = client.post("/api/v1/forgot-password", json={"email": "asha@example.com"})
    assert req_res.status_code == 200

    otp = captured["otp"]
    verify_res = client.post("/api/v1/verify-otp", json={"email": "asha@example.com", "otp": otp})
    assert verify_res.status_code == 200

    with patch("app.api.auth.send_password_changed_email") as reset_email_mock:
        reset_res = client.post(
            "/api/v1/reset-password",
            json={"email": "asha@example.com", "otp": otp, "new_password": "NewPassword123!"},
        )

    assert reset_res.status_code == 200
    reset_email_mock.assert_called_once_with("asha@example.com", "Asha Rao", "tenant")


def test_landlord_registration_requires_phone_number(test_env):
    client, *_ = test_env
    captured = {}

    with patch(
        "app.api.auth.send_email_verification_otp_email",
        side_effect=lambda _email, otp, _exp, **_kw: captured.update({"otp": otp}),
    ):
        send_res = client.post(
            "/api/v1/send-email-otp",
            json={
                "email": "owner-phone@example.com",
                "first_name": "Karan",
                "last_name": "Patel",
                "role": "landlord",
            },
        )
    assert send_res.status_code == 200
    otp = captured["otp"]
    assert client.post("/api/v1/verify-email-otp", json={"email": "owner-phone@example.com", "otp": otp}).status_code == 200

    # Missing phone rejected for landlord
    bad_res = client.post(
        "/api/v1/register",
        json={
            "first_name": "Karan",
            "last_name": "Patel",
            "email": "owner-phone@example.com",
            "password": "Password123!",
            "role": "landlord",
            "otp": otp,
        },
    )
    assert bad_res.status_code == 422

    # Valid phone succeeds for landlord
    with patch("app.api.auth.send_welcome_email"):
        ok_res = client.post(
            "/api/v1/register",
            json={
                "first_name": "Karan",
                "last_name": "Patel",
                "email": "owner-phone@example.com",
                "phone": "+91 98765 43210",
                "password": "Password123!",
                "role": "landlord",
                "otp": otp,
            },
        )
    assert ok_res.status_code == 201
    assert ok_res.json()["phone"] == "+91 98765 43210"


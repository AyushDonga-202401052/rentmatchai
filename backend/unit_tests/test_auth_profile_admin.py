from datetime import datetime, timedelta, timezone

import pytest
from google.auth.exceptions import GoogleAuthError, TransportError
from jose import jwt

from app.api import auth
from app.core import security
from app.core.config import settings
from app.db import models
from conftest import PASSWORD

API = "/api/v1"


def now():
    return datetime.now(timezone.utc)


@pytest.fixture
def codes(monkeypatch):
    """Capture emailed codes instead of sending them."""
    box = {}
    monkeypatch.setattr(auth, "send_email_verification_otp_email", lambda email, otp, *a, **k: box.__setitem__(email, otp))
    monkeypatch.setattr(auth, "send_password_reset_otp_email", lambda email, otp, *a, **k: box.__setitem__(email, otp))
    return box


def register_body(email, otp, **extra):
    return {"email": email, "password": PASSWORD, "first_name": "A", "last_name": "B", "otp": otp, **extra}


def test_signup_flow(client, codes, db):
    email = "new@example.com"
    assert client.post(f"{API}/send-email-otp", json={"email": email}).status_code == 200
    assert client.post(f"{API}/send-email-otp", json={"email": email}).status_code == 429
    code = codes[email]
    assert client.post(f"{API}/register", json=register_body(email, code)).status_code == 400  # not verified yet
    for _ in range(2):
        assert client.post(f"{API}/verify-email-otp", json={"email": email, "otp": code}).json()["valid"]
    made = client.post(f"{API}/register", json=register_body(email, code, role="landlord", phone="9876543210"))
    assert made.status_code == 201
    assert db.query(models.UserRole).one().role == "landlord"
    assert client.post(f"{API}/register", json=register_body(email, code)).status_code == 400  # duplicate
    assert client.post(f"{API}/send-email-otp", json={"email": email}).status_code == 400


def test_register_validation(client):
    long = register_body("a@example.com", "123456")
    long["password"] = "a" * 73
    assert client.post(f"{API}/register", json=long).status_code == 422
    assert client.post(f"{API}/register", json=register_body("a@example.com", "123456", role="landlord")).status_code == 422


def test_otp_wrong_locked_and_missing(client, codes, db):
    email = "w@example.com"
    verify = lambda otp: client.post(f"{API}/verify-email-otp", json={"email": email, "otp": otp})
    assert verify("123456").status_code == 400  # no code yet
    client.post(f"{API}/send-email-otp", json={"email": email})
    wrong = "000000" if codes[email] != "000000" else "111111"
    replies = [verify(wrong) for _ in range(5)]
    assert "Invalid" in replies[0].json()["detail"] and "Too many" in replies[-1].json()["detail"]
    assert "Too many" in verify(codes[email]).json()["detail"]
    record = db.query(models.EmailVerificationOtp).one()
    record.expires_at = now() - timedelta(minutes=1)
    db.commit()
    assert "Invalid or expired" in verify(codes[email]).json()["detail"]


def test_cooldown_over_and_naive_time(db):
    old = type("R", (), {"created_at": datetime.utcnow() - timedelta(hours=1), "expires_at": datetime.utcnow()})()
    auth._enforce_otp_resend_cooldown(old, now())
    auth._enforce_otp_resend_cooldown(None, now())
    ready = type("R", (), {"created_at": now() - timedelta(hours=1), "expires_at": now() + timedelta(minutes=5)})()
    auth._enforce_otp_resend_cooldown(ready, now())
    assert auth._as_utc(datetime(2026, 1, 1)).tzinfo is timezone.utc


@pytest.mark.parametrize("path,name", [("send-email-otp", "send_email_verification_otp_email"), ("forgot-password", "send_password_reset_otp_email")])
def test_email_failure_gives_503(client, monkeypatch, make_user, path, name):
    user = make_user()
    email = user.email if path == "forgot-password" else "x@example.com"

    def fail(*a, **k):
        raise auth.EmailDeliveryError("no mail")
    monkeypatch.setattr(auth, name, fail)
    assert client.post(f"{API}/{path}", json={"email": email}).status_code == 503


def test_login_and_logout(client, make_user):
    user = make_user()
    off = make_user(is_active=False)
    login = lambda e, p: client.post(f"{API}/login", data={"username": e, "password": p})
    assert login(user.email.upper(), PASSWORD).status_code == 200
    assert login(user.email, "bad").status_code == 400
    assert login("no@example.com", PASSWORD).status_code == 400
    assert login(off.email, PASSWORD).json()["detail"] == "Inactive user account"
    assert client.post(f"{API}/logout").status_code == 200


def test_password_reset_flow(client, codes, make_user):
    user = make_user()
    assert client.post(f"{API}/forgot-password", json={"email": "no@example.com"}).status_code == 200
    assert client.post(f"{API}/forgot-password", json={"email": user.email}).status_code == 200
    code = codes[user.email]
    body = {"email": user.email, "otp": code}
    for _ in range(2):
        assert client.post(f"{API}/verify-otp", json=body).status_code == 200
    assert client.post(f"{API}/reset-password", json={**body, "new_password": "short"}).status_code == 422
    assert client.post(f"{API}/reset-password", json={**body, "new_password": "NewPass123"}).status_code == 200
    assert client.post(f"{API}/login", data={"username": user.email, "password": "NewPass123"}).status_code == 200


def test_reset_for_unknown_and_disabled_accounts(client, codes, make_user, db):
    unknown = {"email": "no@example.com", "otp": "123456"}
    assert client.post(f"{API}/verify-otp", json=unknown).status_code == 400
    assert client.post(f"{API}/reset-password", json={**unknown, "new_password": "NewPass123"}).status_code == 400
    google = make_user(password_hash=None, google_sub="g1")
    assert client.post(f"{API}/forgot-password", json={"email": google.email}).status_code == 403
    assert client.post(f"{API}/verify-otp", json={"email": google.email, "otp": "123456"}).status_code == 403
    user = make_user()
    client.post(f"{API}/forgot-password", json={"email": user.email})
    user = db.get(models.User, user.id)
    user.is_active = False
    db.commit()
    reply = client.post(f"{API}/reset-password", json={"email": user.email, "otp": codes[user.email], "new_password": "NewPass123"})
    assert "unavailable" in reply.json()["detail"]


def test_timeout_adapter(monkeypatch):
    seen = {}
    monkeypatch.setattr(auth.HTTPAdapter, "send", lambda self, request, **kw: seen.update(kw))
    adapter = auth.TimeoutHTTPAdapter()
    adapter.send(object())
    assert seen["timeout"]
    adapter.send(object(), timeout=3)
    assert seen["timeout"] == 3


@pytest.fixture
def google(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setattr(auth, "send_welcome_email", lambda *a: None)

    def sign(info, mode="signin"):
        def verify(*a):
            if isinstance(info, Exception):
                raise info
            return info
        monkeypatch.setattr(auth.id_token, "verify_oauth2_token", verify)
        return client.post(f"{API}/google", json={"token": "t", "mode": mode})
    return sign


def info(email="g@example.com", sub="s1", **extra):
    return {"email": email, "sub": sub, "email_verified": True, **extra}


def test_google_not_configured(client):
    assert client.post(f"{API}/google", json={"token": "t"}).status_code == 500


@pytest.mark.parametrize("error,status", [(TransportError("x"), 503), (ValueError("x"), 401), (GoogleAuthError("x"), 401), (RuntimeError("x"), 500)])
def test_google_errors(google, error, status):
    assert google(error).status_code == status


def test_google_requires_verified_email(google):
    assert google({"email": "g@example.com", "sub": "s", "email_verified": False}).status_code == 401


def test_google_signup_and_signin(google, db):
    assert google(info()).status_code == 404
    assert google(info(name="Asha Devi Rao"), "signup").status_code == 200
    user = db.query(models.User).one()
    assert (user.first_name, user.last_name) == ("Asha", "Devi Rao")
    assert google(info()).status_code == 200
    assert google(info(sub="other")).status_code == 409
    assert google(info("solo@example.com", "s2", name=None), "signup").status_code == 200


def test_google_links_existing_and_cleans_placeholder(google, make_user, db):
    user = make_user(email="old@example.com", last_name="User")
    assert google(info("old@example.com", "s9")).status_code == 200
    db.expire_all()
    saved = db.get(models.User, user.id)
    assert (saved.google_sub, saved.last_name) == ("s9", "")
    make_user(email="off@example.com", is_active=False)
    assert google(info("off@example.com", "s10")).status_code == 403


def test_token_checks(client, make_user):
    get = lambda token: client.get(f"{API}/profile/", headers={"Authorization": f"Bearer {token}"}).status_code
    assert get("rubbish") == 401
    assert get(jwt.encode({}, security.SECRET_KEY, algorithm="HS256")) == 401
    assert get(security.create_access_token("00000000-0000-0000-0000-000000000000")) == 401
    assert client.get(f"{API}/profile/", headers=make_user(is_active=False).headers).status_code == 400


def test_profile_view_and_update(client, make_user):
    tenant, owner, plain = make_user(), make_user("landlord"), make_user(role=None)
    assert client.get(f"{API}/profile/", headers=tenant.headers).json()["role"] == "tenant"
    put = lambda u, **body: client.put(f"{API}/profile/", headers=u.headers, json=body)
    changed = put(tenant, first_name=" Ravi ", last_name=" K ", phone="").json()
    assert (changed["first_name"], changed["last_name"], changed["phone"]) == ("Ravi", "K", None)
    assert put(tenant, first_name="  ").json()["first_name"] == "Ravi"
    assert put(owner, phone="123").status_code == 422
    assert put(owner, phone="9999999999").status_code == 200
    assert put(plain).json()["role"] is None


def test_change_password(client, make_user):
    user = make_user()
    change = lambda u, old, new: client.post(f"{API}/profile/change-password", headers=u.headers, json={"current_password": old, "new_password": new})
    assert change(make_user(password_hash=None, google_sub="g-only"), "a", "b").status_code == 400
    assert change(user, "bad", "NewPass123").status_code == 400
    assert change(user, PASSWORD, "short").status_code == 422
    assert change(user, PASSWORD, PASSWORD).status_code == 400
    assert change(user, PASSWORD, "NewPass123").status_code == 200


def test_preferences(client, make_user):
    user = make_user()
    path = f"{API}/profile/preferences"
    put = lambda **body: client.put(path, headers=user.headers, json=body)
    assert client.get(path, headers=user.headers).json()["city"] is None
    assert put().status_code == 200
    assert put(property_type="house", budget_min=100, city="X", furnishing_status="furnished").status_code == 200
    assert put(budget_max=200).status_code == 200
    assert client.get(path, headers=user.headers).json()["city"] == "X"
    assert put(budget_max=50).status_code == 422  # below the saved minimum
    assert put(budget_min=500, budget_max=100).status_code == 422


def test_admin_pages(client, make_user, make_property):
    admin, tenant = make_user("admin"), make_user()
    assert client.get(f"{API}/admin/users", headers=tenant.headers).status_code == 403
    assert client.get(f"{API}/admin/users", headers=admin.headers).json()["total"] == 2
    assert client.get(f"{API}/admin/users?skip=50", headers=admin.headers).json()["items"] == []
    make_property()
    page = client.get(f"{API}/admin/properties", headers=admin.headers).json()
    assert page["total"] == 1 and page["items"][0]["owner_name"] == "Test Person"

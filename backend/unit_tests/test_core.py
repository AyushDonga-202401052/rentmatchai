import runpy
import sys
import types
from datetime import timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from jose import jwt

from app import main
from app.core import database, security
from app.core.config import Settings

APP = Path(main.__file__).parent


def test_password_hash_and_policy():
    hashed = security.get_password_hash("Secret123")
    assert hashed != "Secret123"
    assert security.verify_password("Secret123", hashed)
    assert not security.verify_password("wrong", hashed)
    assert "at least 8" in security.validate_password_policy("a" * 7)
    assert "too long" in security.validate_password_policy("a" * 73)
    assert security.validate_password_policy("a" * 8) is None


def test_otp_hash_is_bound_to_email_and_purpose():
    digest = security.hash_otp(" A@x.com ", "123456", purpose="signup")
    assert security.verify_otp_hash("a@x.com", "123456", digest, purpose="signup")
    assert not security.verify_otp_hash("a@x.com", "123456", digest)
    assert not security.verify_otp_hash("b@x.com", "123456", digest, purpose="signup")


def test_access_token_with_and_without_expiry():
    for token in (security.create_access_token("abc"), security.create_access_token("abc", timedelta(minutes=1))):
        assert jwt.decode(token, security.SECRET_KEY, algorithms=[security.ALGORITHM])["sub"] == "abc"


def test_settings_validators():
    s = Settings(CORS_ORIGINS="http://a.com, http://b.com,", DATABASE_URL="postgres://u@h/d",
                 TEST_DATABASE_URL="postgresql://u@h/d_test")
    assert s.CORS_ORIGINS == ["http://a.com", "http://b.com"]
    assert s.DATABASE_URL == "postgresql+psycopg2://u@h/d"
    assert s.TEST_DATABASE_URL == "postgresql+psycopg2://u@h/d_test"
    assert Settings(CORS_ORIGINS=["x"]).CORS_ORIGINS == ["x"]


def test_get_db_closes_session(monkeypatch):
    session = MagicMock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    gen = database.get_db()
    assert next(gen) is session
    gen.close()
    session.close.assert_called_once()


def test_unused_session_module(monkeypatch):
    module = runpy.run_path(str(APP / "db" / "session.py"))
    gen = module["get_db"]()
    assert next(gen) is not None
    gen.close()
    monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(RuntimeError):
        runpy.run_path(str(APP / "db" / "session.py"))


def test_root_health_and_startup_ok(client):
    with client as running:
        assert running.get("/").json()["docs"] == "/docs"
        assert running.get("/health").json() == {"status": "ok", "database": "ok"}


def test_startup_and_health_when_database_is_down(client, monkeypatch):
    def broken():
        raise ConnectionError("down")
    monkeypatch.setattr(database, "SessionLocal", broken)
    with client as running:
        assert running.get("/health").json() == {"status": "degraded", "database": "error: ConnectionError"}


# app/create_admin.py imports two names that no longer exist (known defect DEF-04).
def test_create_admin_cannot_be_imported_as_it_is():
    with pytest.raises(ImportError):
        runpy.run_path(str(APP / "create_admin.py"))


def run_admin(monkeypatch, existing, argv):
    """Run create_admin.py with stand-ins for the missing names, to test its own logic."""
    session = MagicMock()
    session.__enter__.return_value = session
    session.scalar.return_value = existing

    class User:
        email = "email"

        def __init__(self, **fields):
            self.id = 1
            self.__dict__.update(fields)

    role = types.SimpleNamespace(ADMIN=types.SimpleNamespace(value="admin"))
    monkeypatch.setitem(sys.modules, "app.models", types.ModuleType("app.models"))
    monkeypatch.setitem(sys.modules, "app.models.user", types.SimpleNamespace(User=User, UserRole=role))
    monkeypatch.setattr(security, "hash_password", lambda p: "hashed", raising=False)
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    monkeypatch.setattr("sqlalchemy.select", MagicMock())
    monkeypatch.setattr("sqlalchemy.func", MagicMock())
    monkeypatch.setattr(sys, "argv", ["create_admin", *argv])
    runpy.run_path(str(APP / "create_admin.py"), run_name="__main__")
    return session


def test_create_admin_logic_creates(monkeypatch, capsys):
    session = run_admin(monkeypatch, None, ["--email", " A@x.com ", "--password", "Admin@12345"])
    assert session.add.call_args[0][0].role == "admin"
    assert "Created admin a@x.com" in capsys.readouterr().out


def test_create_admin_logic_promotes(monkeypatch, capsys):
    user = types.SimpleNamespace(id=5, role="tenant", is_active=False, hashed_password="")
    run_admin(monkeypatch, user, ["--email", "a@x.com", "--password", "Admin@12345"])
    assert (user.role, user.is_active) == ("admin", True)
    assert "Promoted" in capsys.readouterr().out


def test_create_admin_logic_rejects_short_password(monkeypatch):
    with pytest.raises(SystemExit):
        run_admin(monkeypatch, None, ["--email", "a@x.com", "--password", "short"])


def test_create_admin_import_does_not_run_main():
    source = Path(__file__).resolve().parents[1] / "app" / "create_admin.py"
    user_module = types.ModuleType("app.models.user")
    user_module.User = user_module.UserRole = object
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(sys.modules, "app.models", types.ModuleType("app.models"))
        patch.setitem(sys.modules, "app.models.user", user_module)
        patch.setattr("app.core.security.hash_password", str, raising=False)
        assert "main" in runpy.run_path(str(source), run_name="not_main")

"""GUI test setup (Playwright + pytest).

Needs the app running locally:
  - backend on http://127.0.0.1:8001 with DATABASE_URL pointing to the GUI database (rentmatch_gui)
  - frontend on http://localhost:3000 with NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8001/api/v1
At the start of the run every table in the GUI database is emptied and the seed data is added again,
so each run starts from the same state. A screenshot of the last screen of every test is saved.
"""
import hashlib
import hmac
import os
from pathlib import Path
import re
import sys

import pytest
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
SHOTS = ROOT / "docs" / "testing" / "results" / "gui" / "screenshots"
GUI_DB = os.environ.get("GUI_DATABASE_URL", "postgresql+psycopg2://rentmatch:rentmatch@localhost:5432/rentmatch_gui")
PASSWORD = "GuiTest-Pass-2026"
TENANT_A = "gui.tenant.a@example.com"
TENANT_B = "gui.tenant.b@example.com"
LANDLORD = "gui.landlord@example.com"


def _secret_key():
    """The backend's SECRET_KEY (needed to plant a known signup code)."""
    env = BACKEND / ".env.local"
    if env.exists():
        m = re.search(r"^SECRET_KEY=(.+)$", env.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip()
    return os.environ.get("SECRET_KEY", "change-me-in-production-use-a-long-random-string")


@pytest.fixture(scope="session", autouse=True)
def fresh_data():
    engine = create_engine(GUI_DB)
    with engine.begin() as conn:
        tables = [r[0] for r in conn.execute(text(
            "select tablename from pg_tables where schemaname='public' and tablename <> 'alembic_version'"))]
        keep = {"amenities"}
        conn.execute(text("TRUNCATE " + ", ".join(t for t in tables if t not in keep) + " CASCADE"))
    os.environ["DATABASE_URL"] = GUI_DB
    sys.path.insert(0, str(BACKEND))
    sys.path.insert(0, str(BACKEND / "scripts" / "gui"))
    import seed_gui_data
    seed_gui_data.main()
    yield engine
    engine.dispose()


@pytest.fixture
def db(fresh_data):
    return fresh_data


@pytest.fixture
def plant_signup_code(db):
    """Replace the newest signup code for an email with 123456, so the test can type it."""

    def _plant(email, code="123456"):
        email = email.strip().lower()
        digest = hmac.new(_secret_key().encode(), f"signup:{email}:{code}".encode(), hashlib.sha256).hexdigest()
        with db.begin() as conn:
            n = conn.execute(text(
                "update email_verification_otps set otp_hash=:h where id = (select id from email_verification_otps "
                "where email=:e and used_at is null order by created_at desc limit 1)"), {"h": digest, "e": email}).rowcount
        assert n == 1, "no signup code was requested for " + email
        return code

    return _plant


@pytest.fixture(autouse=True)
def screenshot_at_end(request, page, browser_name):
    yield
    folder = SHOTS / browser_name
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w\-]+", "_", request.node.name)[:120]
    try:
        page.screenshot(path=str(folder / f"{name}.png"), full_page=False)
    except Exception:
        pass


@pytest.fixture
def login(page):
    def _login(email, password=PASSWORD):
        page.goto("/login")
        page.get_by_placeholder("you@domain.com").first.fill(email)
        page.locator("input[type=password]").first.fill(password)
        page.get_by_role("button", name="Sign In to Account").first.click()
        page.wait_for_url(re.compile(r".*/dashboard.*"), timeout=30_000)
        # the app finishes its own redirect after login; wait for it so the next goto is not cancelled
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(700)
        return page

    return _login

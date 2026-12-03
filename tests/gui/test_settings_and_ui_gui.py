"""GUI: change password, text from listings shown safely, small screens."""
import re
import uuid

import httpx
import pytest
from playwright.sync_api import expect
from sqlalchemy import text

from conftest import LANDLORD, PASSWORD, TENANT_A

API = "http://127.0.0.1:8001/api/v1"


@pytest.fixture
def fresh_tenant(db):
    """A tenant made only for this test, so changing its password does not affect other tests."""
    from app.core.security import get_password_hash
    email = f"gui.pw.{uuid.uuid4().hex[:6]}@example.com"
    with db.begin() as conn:
        uid = conn.execute(text(
            "insert into users (first_name, last_name, email, password_hash) values ('Neha','Patel',:e,:h) returning id"),
            {"e": email, "h": get_password_hash(PASSWORD)}).scalar()
        conn.execute(text("insert into user_roles (user_id, role) values (:u, 'tenant')"), {"u": uid})
    return email


def open_password_tab(login, page, email):
    login(email)
    page.goto("/settings?tab=password")
    expect(page.get_by_placeholder("Enter current password")).to_be_visible(timeout=20_000)


def test_change_password_with_wrong_current_password(login, page, fresh_tenant):
    open_password_tab(login, page, fresh_tenant)
    page.get_by_placeholder("Enter current password").fill("Wrong-Pass-123")
    page.get_by_placeholder("Min. 8 characters").fill("Brand-New-Pass-1")
    page.get_by_placeholder("Confirm new password").fill("Brand-New-Pass-1")
    page.get_by_role("button", name="Change Password").click()
    expect(page.get_by_text("Current password is incorrect.").first).to_be_visible(timeout=15_000)


def test_change_password_mismatch_and_short(login, page, fresh_tenant):
    open_password_tab(login, page, fresh_tenant)
    page.get_by_placeholder("Enter current password").fill(PASSWORD)
    page.get_by_placeholder("Min. 8 characters").fill("Short1")
    page.get_by_placeholder("Confirm new password").fill("Short1")
    page.get_by_role("button", name="Change Password").click()
    expect(page.get_by_text("New password must be at least 8 characters.").first).to_be_visible()
    page.get_by_placeholder("Min. 8 characters").fill("Brand-New-Pass-1")
    page.get_by_placeholder("Confirm new password").fill("Brand-New-Pass-2")
    page.get_by_role("button", name="Change Password").click()
    expect(page.get_by_text("New passwords do not match.").first).to_be_visible()


def test_change_password_then_login_with_new_one(login, page, fresh_tenant):
    open_password_tab(login, page, fresh_tenant)
    page.get_by_placeholder("Enter current password").fill(PASSWORD)
    page.get_by_placeholder("Min. 8 characters").fill("Brand-New-Pass-1")
    page.get_by_placeholder("Confirm new password").fill("Brand-New-Pass-1")
    page.get_by_role("button", name="Change Password").click()
    expect(page.get_by_text("Password updated successfully!").first).to_be_visible(timeout=15_000)
    page.context.clear_cookies()
    page.evaluate("localStorage.clear()")
    login(fresh_tenant, "Brand-New-Pass-1")
    expect(page.get_by_text("Tenant Dashboard").first).to_be_visible()


def test_listing_text_is_shown_as_text_not_run_as_code(login, page):
    """A listing title with HTML/JavaScript inside must be displayed as plain text."""
    token = httpx.post(f"{API}/login", data={"username": LANDLORD, "password": PASSWORD}).json()["access_token"]
    payload = "<img src=x onerror=alert('xss')> Sneaky flat"
    r = httpx.post(f"{API}/properties/", headers={"Authorization": f"Bearer {token}"}, json={
        "title": payload, "description": "<script>alert('desc')</script> nice flat", "property_type": "apartment",
        "monthly_rent": "12000", "city": "Gandhinagar", "state": "Gujarat", "locality": "Koba"})
    assert r.status_code == 201
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    login(TENANT_A)
    page.goto("/dashboard/explore")
    page.get_by_placeholder(re.compile("Search by area")).fill("Sneaky")
    expect(page.get_by_text(payload).first).to_be_visible(timeout=20_000)
    page.get_by_role("button", name=payload).first.click()
    page.wait_for_url(re.compile(r".*/properties/.*"), timeout=20_000)
    expect(page.get_by_text(payload).first).to_be_visible()
    page.wait_for_timeout(1500)
    assert dialogs == []
    assert page.locator("img[src='x']").count() == 0


DEF06 = pytest.mark.xfail(reason="DEF-06: on a phone the navbar is wider than the screen; the menu button is off-screen",
                          strict=True)


@pytest.mark.parametrize("path, logged_in", [("/login", False), ("/signup", False), pytest.param("/", False, marks=DEF06),
                                             ("/dashboard/explore", True), ("/dashboard/shortlist", True)])
def test_pages_fit_a_phone_screen(login, page, path, logged_in):
    page.set_viewport_size({"width": 375, "height": 812})
    if logged_in:
        login(TENANT_A)
    page.goto(path)
    page.wait_for_timeout(2500)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, f"{path} is {overflow}px wider than the phone screen"


@DEF06
def test_phone_menu_button_is_on_screen(page):
    page.set_viewport_size({"width": 375, "height": 812})
    page.goto("/")
    page.wait_for_timeout(2000)
    menu = page.locator("header button.md\:hidden").first
    box = menu.bounding_box()
    assert box is not None and box["x"] + box["width"] <= 375, f"menu button ends at {box and box['x'] + box['width']}px"

"""GUI: landing page, login, signup with email code, logout, protected pages."""
import re
import uuid

from playwright.sync_api import expect

from conftest import LANDLORD, PASSWORD, TENANT_A


def test_landing_page_loads_with_sign_in_links(page):
    page.goto("/")
    expect(page).to_have_title(re.compile("RentMatch", re.I))
    expect(page.get_by_role("link", name=re.compile("sign in|log in", re.I)).first).to_be_visible()


def test_protected_page_sends_visitor_to_login(page):
    page.goto("/dashboard/explore")
    page.wait_for_url(re.compile(r".*/login\?redirect=.*"))
    expect(page.get_by_placeholder("you@domain.com").first).to_be_visible()


def test_login_with_wrong_password_shows_message(page):
    page.goto("/login")
    page.get_by_placeholder("you@domain.com").first.fill(TENANT_A)
    page.locator("input[type=password]").first.fill("Wrong-Pass-123")
    page.get_by_role("button", name="Sign In to Account").first.click()
    expect(page.get_by_text("Incorrect email or password").first).to_be_visible()
    expect(page).to_have_url(re.compile(r".*/login.*"))


def test_tenant_login_opens_tenant_dashboard(login, page):
    login(TENANT_A)
    expect(page.get_by_text("Tenant Dashboard").first).to_be_visible()
    expect(page.get_by_text("Welcome back, Ravi").first).to_be_visible()


def test_landlord_login_opens_landlord_dashboard(login, page):
    login(LANDLORD)
    expect(page.get_by_text("Landlord Dashboard").first).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("My Properties")).first).to_be_visible()


def test_tenant_does_not_see_landlord_menu(login, page):
    login(TENANT_A)
    expect(page.get_by_role("button", name=re.compile("My Shortlist")).first).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("My Properties"))).to_have_count(0)


def fill_signup(page, email, password="Secret-Pass-123", role="I Want to Rent"):
    page.goto("/signup")
    page.get_by_text(role).first.click()
    page.get_by_placeholder("Rohan").fill("Asha")
    page.get_by_placeholder("Shah").fill("Rao")
    page.get_by_placeholder("you@domain.com").last.fill(email)
    page.get_by_placeholder("At least 8 characters").fill(password)


def test_signup_button_waits_for_a_role(page):
    page.goto("/signup")
    expect(page.get_by_role("button", name=re.compile("Select a Role to Continue"))).to_be_disabled()


def test_signup_rejects_short_password(page):
    fill_signup(page, "short.pw@example.com", password="Short12")
    page.locator("form button[type=submit]").last.click()
    expect(page.get_by_text("Password must be at least 8 characters.").first).to_be_visible()


def test_signup_rejects_bad_email(page):
    fill_signup(page, "not-an-email")
    page.locator("form button[type=submit]").last.click()
    expect(page.get_by_text(re.compile("valid email address")).first).to_be_visible()


def test_signup_with_email_code_creates_account(page, plant_signup_code):
    email = f"gui.new.{uuid.uuid4().hex[:6]}@example.com"
    fill_signup(page, email)
    page.locator("form button[type=submit]").last.click()
    expect(page.get_by_label("Digit 1 of verification code")).to_be_visible(timeout=15_000)
    code = plant_signup_code(email)
    for i, digit in enumerate(code):
        page.get_by_label(f"Digit {i + 1} of verification code").fill(digit)
    page.get_by_role("button", name="Verify Email").click()
    page.wait_for_url(re.compile(r".*/dashboard.*"), timeout=30_000)
    expect(page.get_by_text("Welcome back, Asha").first).to_be_visible(timeout=15_000)


def test_signup_with_wrong_code_shows_error(page):
    email = f"gui.wrong.{uuid.uuid4().hex[:6]}@example.com"
    fill_signup(page, email)
    page.locator("form button[type=submit]").last.click()
    expect(page.get_by_label("Digit 1 of verification code")).to_be_visible(timeout=15_000)
    for i, digit in enumerate("000000"):
        page.get_by_label(f"Digit {i + 1} of verification code").fill(digit)
    page.get_by_role("button", name="Verify Email").click()
    expect(page.get_by_text(re.compile("Invalid or expired verification code|invalid or has expired")).first).to_be_visible(timeout=15_000)
    expect(page).to_have_url(re.compile(r".*/signup.*"))


def test_logout_returns_to_public_page(login, page):
    login(TENANT_A)
    page.get_by_role("button", name=re.compile("Ravi Kumar")).first.click()
    page.get_by_text("Sign Out").first.click()
    page.wait_for_timeout(1500)
    page.goto("/dashboard")
    page.wait_for_url(re.compile(r".*/login.*"))


def test_password_field_hides_text_and_can_be_shown(page):
    page.goto("/login")
    pw = page.locator("input[type=password]").first
    pw.fill(PASSWORD)
    page.get_by_role("button", name="Show password").first.click()
    expect(page.locator("input[type=text][placeholder='••••••••']").first).to_have_value(PASSWORD)

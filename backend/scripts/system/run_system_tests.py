"""System (black box) and acceptance tests for RentMatch AI, run in Chrome against a local app.

Only the screens are used for the tests. The database is touched for set-up that has no screen:
a known email code in place of the emailed one, and the admin role for one account.
Use an empty database. Start the backend and the frontend first, then from the backend folder:
    DATABASE_URL=... SECRET_KEY=... python scripts/system/run_system_tests.py ../docs/testing/results/system
Optional: WEB_URL (default http://localhost:3000), API_URL (default http://127.0.0.1:8001).
"""
import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright
from sqlalchemy import create_engine, text

WEB = os.environ.get("WEB_URL", "http://localhost:3000")
API = os.environ.get("API_URL", "http://127.0.0.1:8001") + "/api/v1"
KEY = os.environ["SECRET_KEY"]
OUT = Path(sys.argv[1])
db = create_engine(os.environ["DATABASE_URL"])
PW = "Passw0rd123"
results = []
expect.set_options(timeout=12000)


def sql(query, **params):
    with db.begin() as conn:
        conn.execute(text(query), params)


def plant(email):
    digest = hmac.new(KEY.encode(), f"signup:{email}:123456".encode(), hashlib.sha256).hexdigest()
    sql("UPDATE email_verification_otps SET otp_hash=:h WHERE email=:e AND used_at IS NULL", h=digest, e=email)


def post(path, **kw):
    return httpx.post(API + path, timeout=60, **kw)


def account(email, role, first):
    post("/send-email-otp", json={"email": email, "role": role}).raise_for_status()
    plant(email)
    post("/verify-email-otp", json={"email": email, "otp": "123456"}).raise_for_status()
    body = dict(email=email, password=PW, first_name=first, last_name="Shah", role=role, otp="123456", phone="9876543210")
    post("/register", json=body).raise_for_status()
    token = post("/login", data={"username": email, "password": PW}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def listing(headers, title, rent, kind, locality, pincode, amenities):
    data = dict(title=title, description=f"Bright {kind} with parking near the market", property_type=kind,
                monthly_rent=rent, bedrooms=2, city="Gandhinagar", state="Gujarat", locality=locality,
                pincode=pincode, furnishing_status="furnished", amenities=amenities, status="available")
    r = post("/properties/", headers=headers, json=data)
    r.raise_for_status()
    return r.json()["id"]


def case(cid, level, fr, title, steps, expected, run):
    """run() raises if the expected result is not seen, and returns what was seen."""
    try:
        result, actual = "Pass", run()
    except Exception as exc:
        result, actual = "Fail", " ".join(str(exc).split())[:220]
    results.append(dict(id=cid, level=level, fr=fr, title=title, steps=steps, expected=expected,
                        actual=actual, result=result))
    print(cid, result, actual[:200], flush=True)


# ------------------------------------------------------------------ set-up
landlord = account("landlord@example.com", "landlord", "Lata")
account("tenant@example.com", "tenant", "Tara")
account("admin@example.com", "tenant", "Asha")
sql("DELETE FROM user_roles WHERE user_id=(SELECT id FROM users WHERE email='admin@example.com')")
sql("INSERT INTO user_roles (user_id, role) SELECT id, 'admin' FROM users WHERE email='admin@example.com'")
flat = listing(landlord, "Sunny flat Kudasan", 15000, "apartment", "Kudasan", "382421", ["Parking", "Wi-Fi"])
house = listing(landlord, "Garden house Sargasan", 30000, "house", "Sargasan", "382006", ["Garden"])

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-sandbox"])

    def new_page():
        page = browser.new_context(viewport={"width": 1366, "height": 850}).new_page()
        page.set_default_timeout(12000)
        page.set_default_navigation_timeout(60000)
        return page

    def go(page, path):
        page.goto(WEB + path)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)

    def sign_in(page, email, password=PW):
        go(page, "/login")
        page.fill("#email", email)
        page.fill("#password", password)
        page.click("button[type=submit]")

    def logged_in(email):
        page = new_page()
        sign_in(page, email)
        page.wait_for_url("**/dashboard**", timeout=60000)
        page.wait_for_timeout(1200)
        return page

    def sees(page, words):
        expect(page.get_by_text(words).filter(visible=True).first).to_be_visible()

    def gone(page, words):
        expect(page.get_by_text(words)).to_have_count(0)

    def card_titles(page):
        texts = page.get_by_role("button", name=re.compile(r"^(Sunny flat Kudasan|Garden house Sargasan)$")).all_inner_texts()
        names = [t for x in texts for t in ("Sunny flat Kudasan", "Garden house Sargasan") if x.strip() == t]
        return list(dict.fromkeys(names))

    # -------------------------------------------------------------- accounts
    def register_tenant():
        page = new_page()
        go(page, "/signup")
        page.get_by_text("I Want to Rent").click()
        page.fill("#firstName", "Neel")
        page.fill("#lastName", "Patel")
        page.fill("#signup-email", "neel@example.com")
        page.fill("#signup-password", PW)
        page.click("form button[type=submit]")
        sees(page, "Verify Email")
        plant("neel@example.com")
        page.locator("input[inputmode=numeric]").first.press_sequentially("123456", delay=80)
        button = page.get_by_role("button", name="Verify Email")
        if button.count() and button.is_enabled():
            button.click()
        page.wait_for_url("**/dashboard**", timeout=40000)
        return "account created and dashboard opened"

    case("ST-01", "Acceptance", "FR-01", "A new tenant can create an account",
         "Sign up, choose I Want to Rent, fill the form, enter the email code", "Dashboard opens", register_tenant)

    def short_password():
        page = new_page()
        go(page, "/signup")
        page.get_by_text("I Want to Rent").click()
        page.fill("#firstName", "Neel")
        page.fill("#lastName", "Patel")
        page.fill("#signup-email", "short@example.com")
        page.fill("#signup-password", "abc1234")
        page.click("form button[type=submit]")
        sees(page, re.compile("at least 8", re.I))
        assert "/signup" in page.url
        return "error shown, stayed on the sign up page"

    case("ST-02", "System", "FR-01", "A 7 character password is refused",
         "Sign up with a 7 character password", "Error message, no account", short_password)

    for cid, email, words in [("ST-03", "tenant@example.com", "Find Properties"),
                              ("ST-04", "landlord@example.com", "My Properties"),
                              ("ST-05", "admin@example.com", "Asha Shah")]:
        def login_role(email=email, words=words):
            page = logged_in(email)
            expect(page.get_by_role("button", name=re.compile(words)).first).to_be_visible()
            if "admin" in email:
                sees(page, "Admin overview")
                return "admin overview shown"
            return f"{words} shown"

        case(cid, "Acceptance", "FR-02, FR-04", f"Log in as {email.split('@')[0]}", "Enter correct email and password",
             "Dashboard for that role opens", login_role)

    def wrong_password():
        page = new_page()
        sign_in(page, "tenant@example.com", "WrongPass99")
        sees(page, re.compile("incorrect|failed", re.I))
        assert "/login" in page.url
        return "error shown, stayed on the login page"

    case("ST-06", "System", "FR-02", "Wrong password is refused", "Log in with a wrong password",
         "Error message, stays on login", wrong_password)

    def guard():
        page = new_page()
        go(page, "/dashboard/explore")
        page.wait_for_url("**/login**")
        return "redirected to login"

    case("ST-07", "System", "FR-04", "Dashboard needs a login", "Open /dashboard/explore without logging in",
         "Login page opens", guard)

    def logout():
        page = logged_in("tenant@example.com")
        page.mouse.move(30, 400)
        page.wait_for_timeout(800)
        page.get_by_role("button", name=re.compile("Tara Shah")).first.press("Enter")
        page.get_by_text("Sign Out").first.click()
        page.wait_for_url("**/login**")
        go(page, "/dashboard/explore")
        page.wait_for_url("**/login**")
        return "signed out, dashboard asks for login again"

    case("ST-08", "Acceptance", "FR-02", "Log out", "Open the account menu, Sign Out, then open the dashboard",
         "Login page", logout)

    def profile():
        page = logged_in("tenant@example.com")
        go(page, "/settings")
        box = page.locator("input").first
        expect(box).to_have_value("Tara")
        box.fill("Tarika")
        page.get_by_role("button", name="Update Details").click()
        page.wait_for_timeout(2000)
        page.reload()
        expect(page.locator("input").first).to_have_value("Tarika")
        return "new first name still there after reload"

    case("ST-09", "Acceptance", "FR-03", "Update profile", "Settings, change first name, Update Details, reload",
         "New name is kept", profile)

    # -------------------------------------------------------------- landlord
    def empty_form():
        page = logged_in("landlord@example.com")
        go(page, "/dashboard/properties")
        page.get_by_role("button", name="Add New Property").click()
        page.get_by_role("button", name=re.compile("Publish Listing")).click()
        assert page.locator("#prop-title").evaluate("e => !e.validity.valid"), "no message for the empty title"
        expect(page.locator("#prop-title")).to_be_visible()
        return "browser asks to fill the title, form stays open"

    case("ST-10", "System", "FR-05", "Empty listing form is refused", "Add New Property, publish with nothing filled",
         "Message to fill the field, nothing saved", empty_form)

    def publish():
        page = logged_in("landlord@example.com")
        go(page, "/dashboard/properties")
        page.get_by_role("button", name="Add New Property").click()
        page.fill("#prop-title", "Lake view studio Raysan")
        page.fill("#prop-desc", "Quiet studio close to the lake and bus stop")
        page.fill("#prop-location", "Raysan, Gandhinagar")
        page.fill("#prop-address", "12 Lake Road")
        page.fill("#prop-pincode", "382007")
        page.fill("#prop-sqft", "600")
        page.fill("#prop-rent", "9000")
        page.fill("#prop-deposit", "18000")
        page.get_by_role("button", name=re.compile("Publish Listing")).click()
        expect(page.locator("#prop-title")).to_be_hidden()
        page.reload()
        sees(page, "Lake view studio Raysan")
        return "listing shown in My Properties after reload"

    case("ST-11", "Acceptance", "FR-05, FR-07, FR-08", "Landlord publishes a listing",
         "Add New Property, fill the details, publish", "Listing appears in My Properties", publish)

    def row(page, title):
        return page.get_by_role("row").filter(has_text=title)

    def edit():
        page = logged_in("landlord@example.com")
        go(page, "/dashboard/properties")
        row(page, "Lake view studio Raysan").get_by_role("button", name="Edit").click()
        page.fill("#prop-rent", "9500")
        page.get_by_role("button", name=re.compile("Publish Listing|Save|Update")).last.click()
        expect(page.locator("#prop-title")).to_be_hidden()
        page.reload()
        expect(row(page, "Lake view studio Raysan")).to_contain_text(re.compile("9,500|9500"))
        return "new rent 9500 shown after reload"

    case("ST-12", "Acceptance", "FR-06", "Landlord changes the rent", "Edit the listing, set rent 9500, save",
         "New rent shown", edit)

    def pause():
        page = logged_in("landlord@example.com")
        go(page, "/dashboard/properties")
        row(page, "Lake view studio Raysan").get_by_title("Click to toggle status").click()
        page.wait_for_timeout(2000)
        other = logged_in("tenant@example.com")
        go(other, "/dashboard/explore")
        sees(other, "Sunny flat Kudasan")
        gone(other, "Lake view studio Raysan")
        return "paused listing not in the tenant's list"

    case("ST-13", "Acceptance", "FR-08, FR-09", "A paused listing is hidden from tenants",
         "Landlord toggles status; tenant opens Find Properties", "Listing not shown", pause)

    def hidden_link():
        pid = next(p["id"] for p in httpx.get(API + "/properties/mine", headers=landlord).json()
                   if p["title"] == "Lake view studio Raysan")
        page = new_page()
        go(page, f"/properties/{pid}")
        page.wait_for_timeout(2000)
        assert page.get_by_role("heading", name="Lake view studio Raysan").count() == 0, \
            "visitor who has the link can still open the paused listing"
        return "listing not shown to a visitor"

    case("ST-14", "System", "FR-04", "A visitor cannot open a paused listing by its link",
         "Without logging in, open the link of the paused listing", "Listing is not shown", hidden_link)

    def delete():
        page = logged_in("landlord@example.com")
        go(page, "/dashboard/properties")
        row(page, "Lake view studio Raysan").get_by_role("button").last.click()
        page.get_by_role("menuitem", name=re.compile("Delete")).click()
        page.get_by_role("button", name="Delete Listing").click()
        page.wait_for_timeout(2000)
        page.reload()
        sees(page, "Sunny flat Kudasan")
        gone(page, "Lake view studio Raysan")
        return "listing gone after reload"

    case("ST-15", "Acceptance", "FR-06", "Landlord deletes a listing", "Row actions, Delete, confirm",
         "Listing removed", delete)

    # -------------------------------------------------------------- search
    def explore():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/explore")
        expect(page.get_by_role("button", name="Sunny flat Kudasan", exact=True).first).to_be_visible()
        return page

    def browse():
        page = explore()
        sees(page, "Garden house Sargasan")
        return "both listings shown"

    case("ST-16", "Acceptance", "FR-09", "Tenant browses listings", "Open Find Properties",
         "Available listings shown", browse)

    def search(term):
        page = explore()
        page.get_by_placeholder(re.compile("Search by city")).fill(term)
        page.wait_for_timeout(2000)
        return page

    def only(page, shown, hidden):
        sees(page, shown)
        gone(page, hidden)
        return f"only {shown} shown"

    case("ST-17", "System", "FR-10", "Search by locality", "Type Sargasan in the search box",
         "Only the Sargasan house", lambda: only(search("Sargasan"), "Garden house Sargasan", "Sunny flat Kudasan"))
    case("ST-18", "System", "FR-10", "Search by pincode", "Type 382421 in the search box",
         "Only the listing with that pincode",
         lambda: only(search("382421"), "Sunny flat Kudasan", "Garden house Sargasan"))

    def no_match():
        page = search("zzzzqqq")
        sees(page, "No properties found")
        return "No properties found shown"

    case("ST-19", "System", "FR-10", "Search with no match", "Type a word that matches nothing",
         "No properties found message", no_match)

    def budget():
        page = explore()
        page.get_by_label("Maximum monthly budget").fill("15000")
        page.wait_for_timeout(2000)
        return only(page, "Sunny flat Kudasan", "Garden house Sargasan")

    case("ST-20", "System", "FR-11", "Budget filter includes the limit", "Set maximum budget 15000",
         "The 15000 flat only", budget)

    def amenity():
        page = explore()
        page.get_by_role("button", name="Garden", exact=True).click()
        page.wait_for_timeout(2000)
        return only(page, "Garden house Sargasan", "Sunny flat Kudasan")

    case("ST-21", "System", "FR-11", "Amenity filter", "Click the Garden amenity", "Only the house with a garden", amenity)

    def sort():
        page = explore()
        seen = []
        for label in [re.compile("Lowest"), re.compile("Highest")]:
            option = page.locator("select option").filter(has_text=label).first.get_attribute("value")
            page.locator("select").first.select_option(option)
            page.wait_for_timeout(2000)
            seen.append(card_titles(page))
        assert seen[0] == ["Sunny flat Kudasan", "Garden house Sargasan"], f"lowest first gave {seen[0]}"
        assert seen[1] == ["Garden house Sargasan", "Sunny flat Kudasan"], f"highest first gave {seen[1]}"
        return "order follows rent both ways"

    case("ST-22", "System", "FR-12", "Sort by rent", "Choose lowest rent first, then highest",
         "Order changes with rent", sort)

    def details():
        page = explore()
        page.get_by_role("button", name="Sunny flat Kudasan", exact=True).last.click()
        page.wait_for_url("**/properties/**")
        for words in ["Sunny flat Kudasan", re.compile("15,000"), re.compile("Kudasan"), "Parking"]:
            sees(page, words)
        return "title, rent, locality and amenity shown"

    case("ST-23", "Acceptance", "FR-13", "Tenant reads the details of a listing", "Click a listing",
         "Rent, location and amenities shown", details)

    # -------------------------------------------------------------- wishlist
    def save():
        page = logged_in("tenant@example.com")
        go(page, f"/properties/{flat}")
        page.get_by_role("button", name="Save to shortlist").first.click()
        page.wait_for_timeout(2500)
        go(page, "/dashboard/shortlist")
        sees(page, "Sunny flat Kudasan")
        return "listing shown in My Shortlist"

    case("ST-24", "Acceptance", "FR-18, FR-20", "Tenant saves a listing and views the wishlist",
         "Save to shortlist, open My Shortlist", "Listing is there", save)

    # -------------------------------------------------------------- AI search
    def ask(page, words):
        page.get_by_placeholder(re.compile("Ask RentMatch")).fill(words)
        page.get_by_role("button", name="Send message").click()
        page.wait_for_timeout(6000)

    def ai():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/ai-search")
        ask(page, "2 BHK furnished flat in Gandhinagar under 20000 with parking")
        sees(page, "Sunny flat Kudasan")
        return "matching flat recommended"

    case("ST-25", "Acceptance", "FR-14, FR-15, FR-17", "Tenant describes the need in plain English",
         "RentmatchAI, type the need, send", "Matching flat is recommended", ai)

    def blank():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/ai-search")
        page.get_by_placeholder(re.compile("Ask RentMatch")).fill("   ")
        expect(page.get_by_role("button", name="Send message")).to_be_disabled()
        return "send button disabled"

    case("ST-26", "System", "FR-14", "Blank search cannot be sent", "Type only spaces", "Send is disabled", blank)

    def questions():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/ai-search")
        ask(page, "What questions should I ask the landlord of Sunny flat Kudasan?")
        sees(page, "Landlord Visit Questions")
        page.get_by_role("button", name="Save", exact=True).first.click()
        expect(page.get_by_role("button", name="Saved", exact=True).first).to_be_visible()
        go(page, f"/properties/{flat}")
        expect(page.get_by_label("Remove saved question")).to_have_count(1)
        page.get_by_label("Remove saved question").click()
        expect(page.get_by_label("Remove saved question")).to_have_count(0)
        return "generated, saved, seen on the listing page and removed"

    case("ST-27", "Acceptance", "FR-21, FR-22, FR-23", "Visit questions for a shortlisted listing",
         "Ask for questions, save one, open the listing, remove it", "Each step works", questions)

    def unsave():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/shortlist")
        sees(page, "Sunny flat Kudasan")
        page.get_by_role("button", name="Remove from shortlist").first.click()
        page.wait_for_timeout(2500)
        again = logged_in("tenant@example.com")
        go(again, "/dashboard/shortlist")
        again.wait_for_timeout(3000)
        assert again.get_by_text("Sunny flat Kudasan").count() == 0, \
            "removed listing is back in My Shortlist after logging in again"
        return "still removed after logging in again"

    case("ST-28", "Acceptance", "FR-19", "Tenant removes a listing from the wishlist",
         "My Shortlist, remove, log in again in a new window", "Listing stays removed", unsave)

    # -------------------------------------------------------------- admin
    def admin():
        page = logged_in("admin@example.com")
        go(page, "/dashboard/admin")
        sees(page, "tenant@example.com")
        page.get_by_role("tab", name=re.compile("^Properties")).click()
        sees(page, "Garden house Sargasan")
        return "users and properties listed"

    case("ST-29", "Acceptance", "FR-24, FR-25", "Admin views users and listings", "Open Admin, both tabs",
         "Users and listings shown", admin)

    def admin_guard():
        page = logged_in("tenant@example.com")
        go(page, "/dashboard/admin")
        page.wait_for_timeout(2000)
        gone(page, "landlord@example.com")
        return "no user data shown to the tenant"

    case("ST-30", "System", "FR-04", "Tenant cannot see the admin page", "Tenant opens /dashboard/admin",
         "No user data", admin_guard)

    def admin_remove():
        page = logged_in("admin@example.com")
        go(page, "/dashboard/admin")
        page.get_by_role("tab", name=re.compile("^Properties")).click()
        sees(page, "Garden house Sargasan")
        assert page.get_by_role("button", name=re.compile("delete|remove", re.I)).count(), \
            "the admin screen has no delete or remove button"
        return "remove button present"

    case("ST-31", "Acceptance", "FR-25", "Admin removes a bad listing", "Admin, Properties tab, remove a listing",
         "A way to remove is available", admin_remove)
    browser.close()

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "system-test-results.json").write_text(json.dumps(results, indent=2))
print(sum(r["result"] == "Pass" for r in results), "pass,", sum(r["result"] == "Fail" for r in results), "fail")

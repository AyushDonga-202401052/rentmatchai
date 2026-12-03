"""GUI: what a landlord does – add, edit and delete a listing."""
import re
import uuid

from playwright.sync_api import expect

from conftest import LANDLORD


def open_my_properties(login, page):
    login(LANDLORD)
    page.goto("/dashboard/properties")
    expect(page.get_by_role("button", name="Add New Property")).to_be_visible(timeout=20_000)


def open_add_form(page):
    page.get_by_role("button", name="Add New Property").click()
    expect(page.locator("#prop-title")).to_be_visible()


def fill_listing(page, title, rent="15500"):
    page.locator("#prop-title").fill(title)
    page.locator("#prop-desc").fill("Quiet 2BHK with balcony, near bus stop and market.")
    page.locator("#prop-location").fill("Kudasan, Gandhinagar")
    page.locator("#prop-rent").fill(rent)


def test_add_listing_form_shows_validation_errors(login, page):
    open_my_properties(login, page)
    open_add_form(page)
    # empty required field: the browser stops the form and points at the field
    page.get_by_role("button", name=re.compile("Publish Listing")).click()
    assert page.locator("#prop-title").evaluate("e => !e.validity.valid")
    # all fields filled, but the title is too short: the app's own check runs
    fill_listing(page, "ab")
    page.get_by_role("button", name=re.compile("Publish Listing")).click()
    expect(page.get_by_text("Title must be at least 5 characters long.").first).to_be_visible()
    expect(page.get_by_text("Please resolve the highlighted validation errors.").first).to_be_visible()


def test_add_listing_appears_in_my_properties(login, page):
    title = f"GUI test flat {uuid.uuid4().hex[:5]}"
    open_my_properties(login, page)
    open_add_form(page)
    fill_listing(page, title)
    page.get_by_role("button", name=re.compile("Publish Listing")).click()
    expect(page.get_by_text(title).first).to_be_visible(timeout=20_000)
    page.reload()
    expect(page.get_by_text(title).first).to_be_visible(timeout=20_000)


def add_and_open(login, page, title):
    open_my_properties(login, page)
    open_add_form(page)
    fill_listing(page, title)
    page.get_by_role("button", name=re.compile("Publish Listing")).click()
    expect(page.get_by_text(title).first).to_be_visible(timeout=20_000)
    page.get_by_role("button", name=title).first.click()
    page.wait_for_url(re.compile(r".*/properties/.*"), timeout=20_000)
    expect(page.get_by_text("Owner Mode: You own this listing.").first).to_be_visible(timeout=15_000)


def test_edit_listing_rent(login, page, db):
    title = f"GUI edit flat {uuid.uuid4().hex[:5]}"
    add_and_open(login, page, title)
    page.get_by_role("button", name="Edit Details").click()
    expect(page.locator("#prop-rent")).to_be_visible()
    page.locator("#prop-rent").fill("17250")
    page.get_by_role("button", name="Save Changes").click()
    expect(page.get_by_text(re.compile("17,250")).first).to_be_visible(timeout=20_000)
    from sqlalchemy import text
    with db.connect() as conn:
        rent = conn.execute(text("select monthly_rent from properties where title=:t"), {"t": title}).scalar()
    assert float(rent) == 17250


def test_delete_listing_asks_for_confirmation(login, page, db):
    title = f"GUI delete flat {uuid.uuid4().hex[:5]}"
    add_and_open(login, page, title)
    page.get_by_role("button", name="Delete", exact=True).first.click()
    expect(page.get_by_text(re.compile("Are you sure you want to permanently delete")).first).to_be_visible()
    page.get_by_role("button", name="Delete Listing").click()
    expect(page.get_by_text("Listing permanently deleted.").first).to_be_visible(timeout=20_000)
    from sqlalchemy import text
    with db.connect() as conn:
        assert conn.execute(text("select count(*) from properties where title=:t"), {"t": title}).scalar() == 0


def test_listing_owner_controls_hidden_from_tenant(login, page):
    from conftest import TENANT_A
    login(TENANT_A)
    page.goto("/dashboard/explore")
    page.get_by_role("button", name="2BHK near Infocity", exact=True).first.click()
    page.wait_for_url(re.compile(r".*/properties/.*"), timeout=20_000)
    expect(page.get_by_text("2BHK near Infocity").first).to_be_visible()
    expect(page.get_by_text("Owner Mode: You own this listing.")).to_have_count(0)
    expect(page.get_by_role("button", name="Edit Details")).to_have_count(0)

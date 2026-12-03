"""GUI: what a tenant does – browse, search, filter, open a listing, shortlist, AI search."""
import re

import pytest
from playwright.sync_api import expect

from conftest import TENANT_A, TENANT_B

TITLES = ["2BHK near Infocity", "Studio near DA-IICT", "3BHK family flat in Kudasan", "Independent house in Koba"]


def open_explore(login, page):
    login(TENANT_A)
    page.goto("/dashboard/explore")
    expect(page.get_by_role("button", name="2BHK near Infocity").first).to_be_visible(timeout=20_000)


def visible_titles(page):
    page.wait_for_timeout(800)
    return [t for t in TITLES if page.get_by_role("button", name=t, exact=True).first.is_visible()]


def test_explore_lists_published_homes(login, page):
    open_explore(login, page)
    for title in TITLES:
        expect(page.get_by_role("button", name=title, exact=True).first).to_be_visible()


def test_explore_search_box_filters_by_area(login, page):
    open_explore(login, page)
    page.get_by_placeholder(re.compile("Search by area")).fill("Koba")
    expect(page.get_by_role("button", name="Independent house in Koba").first).to_be_visible()
    expect(page.get_by_role("button", name="2BHK near Infocity", exact=True)).to_have_count(0)


def test_explore_area_chip_filters_listings(login, page):
    open_explore(login, page)
    page.get_by_role("button", name="Kudasan", exact=True).first.click()
    expect(page.get_by_role("button", name="3BHK family flat in Kudasan").first).to_be_visible()
    expect(page.get_by_role("button", name="Studio near DA-IICT", exact=True)).to_have_count(0)


def test_explore_bhk_filter(login, page):
    open_explore(login, page)
    page.get_by_role("button", name="3+ BHK", exact=True).first.click()
    expect(page.get_by_role("button", name="3BHK family flat in Kudasan").first).to_be_visible()
    expect(page.get_by_role("button", name="Studio near DA-IICT", exact=True)).to_have_count(0)


def test_search_with_no_match_shows_empty_state(login, page):
    open_explore(login, page)
    page.get_by_placeholder(re.compile("Search by area")).fill("zzzz-no-such-place")
    expect(page.get_by_role("button", name="View Residence")).to_have_count(0)
    expect(page.get_by_text(re.compile("no (properties|homes|results|matches)", re.I)).first).to_be_visible()


def test_listing_details_page(login, page):
    open_explore(login, page)
    page.get_by_role("button", name="2BHK near Infocity", exact=True).first.click()
    page.wait_for_url(re.compile(r".*/properties/[0-9a-f-]{36}.*"), timeout=20_000)
    expect(page.get_by_text("2BHK near Infocity").first).to_be_visible()
    expect(page.get_by_text(re.compile(r"18,000")).first).to_be_visible()


def save_first_home(login, page, email=TENANT_A):
    """Open '2BHK near Infocity' and press 'Save home' on its details page."""
    login(email)
    page.goto("/dashboard/explore")
    page.get_by_role("button", name="2BHK near Infocity", exact=True).first.click()
    page.wait_for_url(re.compile(r".*/properties/.*"), timeout=20_000)
    page.get_by_role("button", name="Save home").first.click()
    expect(page.get_by_text(re.compile("saved to your shortlist", re.I)).first).to_be_visible(timeout=15_000)


def sign_out(page, name):
    page.get_by_role("button", name=re.compile(name)).first.click()
    page.get_by_text("Sign Out").first.click()
    page.wait_for_timeout(1500)


def test_shortlist_add_and_remove(login, page):
    save_first_home(login, page)
    page.goto("/dashboard/shortlist")
    expect(page.get_by_text("2BHK near Infocity").first).to_be_visible(timeout=15_000)
    page.get_by_role("button", name="Remove from shortlist", exact=True).first.click()
    expect(page.get_by_text("Your shortlist is empty").first).to_be_visible(timeout=15_000)


@pytest.mark.xfail(reason="DEF-05: the previous account's shortlist is shown to, and saved into, the next account on the same browser", strict=True)
def test_shortlist_is_not_shown_to_the_next_account_on_the_same_browser(login, page):
    save_first_home(login, page)
    page.goto("/dashboard")
    sign_out(page, "Ravi Kumar")
    login(TENANT_B)
    page.goto("/dashboard/shortlist")
    page.wait_for_timeout(2000)
    # Tenant B saved nothing, so B's shortlist must be empty
    expect(page.get_by_text("Your shortlist is empty").first).to_be_visible(timeout=5_000)


def test_ai_search_returns_matching_homes(login, page):
    login(TENANT_A)
    page.goto("/dashboard/ai-search")
    box = page.get_by_placeholder(re.compile("Ask RentMatch AI"))
    box.fill("2 bhk near infocity under 20k")
    page.get_by_role("button", name="Send message").click()
    expect(page.get_by_text("2BHK near Infocity").first).to_be_visible(timeout=20_000)
    expect(page.get_by_placeholder("Search history...")).to_be_visible()


def test_shortlist_heart_on_listing_card(login, page):
    open_explore(login, page)
    page.get_by_role("button", name="Save to shortlist", exact=True).first.click()
    expect(page.get_by_text(re.compile("saved to your shortlist", re.I)).first).to_be_visible(timeout=15_000)
    expect(page).to_have_url(re.compile(r".*/dashboard/explore.*"))
    page.get_by_role("button", name="Remove from shortlist", exact=True).first.click()
    expect(page.get_by_text(re.compile("removed from your shortlist", re.I)).first).to_be_visible(timeout=15_000)

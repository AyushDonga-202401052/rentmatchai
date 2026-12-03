"""Account removal, admin delete actions and the location rules of the AI search."""
import uuid

import pytest

from app.db import models
from app.schemas.ai_search import ParsedSearchFilters as F
from app.services import ai_search as s


def test_admin_deletes_a_user_and_the_listings(client, db, make_user, make_property):
    admin = make_user("admin")
    owner = make_user("landlord")
    owner_id = owner.id
    make_property(owner=owner)
    assert client.delete(f"/api/v1/admin/users/{admin.id}", headers=admin.headers).status_code == 400
    assert client.delete(f"/api/v1/admin/users/{uuid.uuid4()}", headers=admin.headers).status_code == 404
    assert client.delete(f"/api/v1/admin/users/{owner_id}", headers=admin.headers).status_code == 204
    db.expire_all()
    assert db.query(models.User).filter(models.User.id == owner_id).count() == 0
    assert db.query(models.Property).count() == 0


def test_admin_deletes_a_listing(client, db, make_user, make_property):
    admin = make_user("admin")
    tenant = make_user()
    pid = make_property().id
    assert client.delete(f"/api/v1/admin/properties/{pid}", headers=tenant.headers).status_code == 403
    assert client.delete(f"/api/v1/admin/properties/{pid}", headers=admin.headers).status_code == 204
    assert client.delete(f"/api/v1/admin/properties/{pid}", headers=admin.headers).status_code == 404


@pytest.mark.parametrize("role,status", [("tenant", 204), ("landlord", 204), ("admin", 403)])
def test_delete_my_own_account(client, db, make_user, role, status):
    user = make_user(role)
    user_id = user.id
    assert client.delete("/api/v1/profile/", headers=user.headers).status_code == status
    db.expire_all()
    assert db.query(models.User).filter(models.User.id == user_id).count() == (0 if status == 204 else 1)


@pytest.mark.parametrize("query,city,locality", [
    ("flat in thaltej and bodakdev", "Ahmedabad", "Thaltej"),
    ("home in amdavad", "Ahmedabad", None),
    ("flat in navi mumbai", "Navi Mumbai", None),
    ("flat in nadiad under 9000", "Nadiad", None),
    ("flat near nadiad", None, "Nadiad"),
    ("flat in a good area", None, None),
    ("flat in one two three four", None, None),
])
def test_city_and_locality_are_read(query, city, locality):
    parsed = s.fallback_parse_query(query)
    assert parsed.city == city
    if locality:
        assert locality in parsed.localities


@pytest.mark.parametrize("filters,fields,expected", [
    (dict(city="Surat"), dict(city="Surat"), True),
    (dict(city="Surat"), dict(city="Pune", locality="Baner"), False),
    (dict(localities=["Kudasan"]), dict(city="Gandhinagar", locality="Kudasan"), True),
    (dict(localities=["Sector 5"]), dict(city="Gandhinagar", locality="Raysan"), True),
    (dict(localities=["Thaltej"]), dict(city="Ahmedabad", locality="Gota"), True),
    (dict(localities=["Atlantis"]), dict(city="Pune", locality="Atlantis"), True),
    (dict(localities=["Atlantis"]), dict(city="Pune", locality=None), False),
    (dict(), dict(city="Pune"), True),
])
def test_location_boundary(make_property, filters, fields, expected):
    assert s._matches_requested_location(make_property(**fields), F(**filters)) is expected


def test_no_listing_in_the_requested_place(db, make_user, make_property):
    user = make_user()
    make_property()
    outcome = s.search_and_score_properties(db, F(city="Surat"), user.id, 0)
    assert outcome.cards == [] and outcome.location_had_no_listings is True


def test_term_match_needs_whole_words():
    assert s._text_contains_term("new gota road", "gota")
    assert not s._text_contains_term("terrace", "ace")
    assert not s._text_contains_term("", "ace")
    assert not s._text_contains_term("gota", "  ")


def test_admin_functions_that_the_routes_do_not_reach(db, make_user, make_property):
    """admin.py defines delete_user and delete_property twice; the later copies are called directly."""
    import uuid as ids

    from fastapi import HTTPException

    from app.api import admin as api

    boss = make_user("admin")
    owner = make_user("landlord")
    pid = make_property(owner=owner).id
    for call in (lambda: api.delete_user(boss.id, boss, db), lambda: api.delete_user(ids.uuid4(), boss, db),
                 lambda: api.delete_property(ids.uuid4(), boss, db)):
        with pytest.raises(HTTPException):
            call()
    assert api.delete_property(pid, boss, db) is None
    assert api.delete_user(owner.id, boss, db) is None


def test_location_phrase_that_is_already_known():
    assert s._extract_location_phrase("flat in  a") == (None, None)
    assert s._extract_location_phrase("in -") == (None, None)
    assert "Sector 5" in s.fallback_parse_query("flat near sector 5 and thaltej bopal").localities


def test_llm_answer_is_completed_from_the_words(monkeypatch):
    monkeypatch.setattr(s, "_call_llm", lambda *a, **k: "{}")
    parsed = s.parse_query_to_filters("2 bhk furnished flat near infocity in surat between 8000 and 12000 with gym")
    assert parsed.city == "Surat" and parsed.bedrooms == 2 and parsed.budget_min == 8000
    plain = s.parse_query_to_filters("flat in kudasan")
    assert plain.city == "Gandhinagar" and "Kudasan" in plain.localities
    monkeypatch.setattr(s, "_call_llm", lambda *a, **k: '{"city": "Pune"}')
    assert s.parse_query_to_filters("a home").city == "Pune"


@pytest.mark.parametrize("previous", [
    dict(city="Pune", bedrooms=2, budget_max=9000, furnishing_status="furnished", landmark="Infocity"),
    dict(),
])
def test_follow_up_keeps_the_earlier_filters(previous):
    parsed = s.parse_query_to_filters("make it cheaper", F(**previous))
    assert parsed.city == previous.get("city") and parsed.bedrooms == previous.get("bedrooms")


@pytest.mark.parametrize("fields,filters", [
    (dict(latitude=23.2300, longitude=72.6288, locality="Zone"), dict(localities=["Kudasan"])),
    (dict(latitude=23.2100, longitude=72.6288, locality="Zone"), dict(localities=["Kudasan"])),
    (dict(city="Pune", locality=None), dict(localities=["Atlantis"], city="Pune")),
    (dict(monthly_rent=9000), dict(budget_min=10000, budget_max=20000)),
    (dict(monthly_rent=100), dict(budget_min=10000, budget_max=20000)),
    (dict(monthly_rent=9000), dict(budget_min=10000)),
])
def test_scoring_paths(make_property, fields, filters):
    score = s._score_property(make_property(**fields), [], F(**filters))[0]
    assert 0 <= score <= 100


def test_replies_when_nothing_is_found():
    reply = s.generate_assistant_response("q", F(localities=["Gota"], city="Ahmedabad"), [], [], False,
                                          location_had_no_listings=True)
    assert "Gota, Ahmedabad" in reply
    assert "that requested location" in s.generate_assistant_response("q", F(), [], [], False,
                                                                     location_had_no_listings=True)
    assert "Surat" in s._build_relaxation_suggestions(F(city="Surat"))


def test_reply_names_locality_and_city(monkeypatch):
    for filters in (F(localities=["Gota"], city="Ahmedabad"), F(city="Surat")):
        assert s.generate_assistant_response("q", filters, [], [], False, highest_available_score=10)


def test_follow_up_keeps_a_landmark_named_now(monkeypatch):
    monkeypatch.setattr(s, "_call_llm", lambda *a, **k: '{"landmark": "PDEU"}')
    assert s.parse_query_to_filters("make it cheaper", F(landmark="Infocity")).landmark == "PDEU"

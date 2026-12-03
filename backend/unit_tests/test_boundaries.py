"""Boundary and decision cases, one case per row."""
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.core.security import validate_password_policy
from app.schemas.auth import VerifyOtpRequest
from app.schemas.profile import PreferenceBase
from app.schemas.property import PropertyCreate, normalize_amenity_list
from app.schemas.user import UserCreate
from app.services.ai_search import (_display_furnishing, _format_inr, derive_session_title, fallback_parse_query,
                                    format_history_metadata)

API = "/api/v1"


@pytest.mark.parametrize("password,ok", [("", False), ("a" * 7, False), ("a" * 8, True), ("a" * 72, True), ("a" * 73, False), ("é" * 36, True), ("é" * 37, False)])
def test_password_length_limits(password, ok):
    assert (validate_password_policy(password) is None) is ok


def _user(**changes):
    data = dict(email="a@example.com", password="Passw0rd123", first_name="A", last_name="B", otp="123456", phone="9876543210", role="tenant")
    data.update(changes)
    return UserCreate(**data)


@pytest.mark.parametrize("changes", [{}, {"role": "landlord"}, {"role": "landlord", "phone": "+91 98765-43210"}, {"phone": None}])
def test_register_data_accepted(changes):
    assert _user(**changes)


@pytest.mark.parametrize("changes", [
    {"email": "plain"}, {"email": "a@"}, {"password": "short"}, {"first_name": ""}, {"last_name": ""}, {"role": "admin"}, {"role": "owner"},
    {"role": "landlord", "phone": None}, {"role": "landlord", "phone": "987654321"}, {"otp": "12345"}, {"otp": "1234567"}, {"otp": "12a456"},
])
def test_register_data_rejected(changes):
    with pytest.raises(ValidationError):
        _user(**changes)


@pytest.mark.parametrize("otp,ok", [("000000", True), ("999999", True), ("00000", False), ("0000000", False), ("abcdef", False), (" 12345", False)])
def test_otp_format(otp, ok):
    try:
        VerifyOtpRequest(email="a@example.com", otp=otp)
        assert ok
    except ValidationError:
        assert not ok


def _listing(**changes):
    data = dict(title="T", description="D", property_type="apartment", monthly_rent=1, city="C", state="S")
    data.update(changes)
    return PropertyCreate(**data)


@pytest.mark.parametrize("changes", [
    {}, {"title": "t" * 150}, {"monthly_rent": "0.01"}, {"security_deposit": 0}, {"bedrooms": 0}, {"bedrooms": 32767}, {"bathrooms": 0},
    {"latitude": 90, "longitude": 180}, {"latitude": -90, "longitude": -180}, {"postal_code": "1" * 12}, {"amenities": None},
    {"property_type": "pg"}, {"listing_type": "lease"}, {"furnishing_status": "semi-furnished"},
])
def test_listing_data_accepted(changes):
    assert _listing(**changes)


@pytest.mark.parametrize("changes", [
    {"title": ""}, {"title": "   "}, {"title": "t" * 151}, {"description": " "}, {"city": " "}, {"state": ""}, {"monthly_rent": 0},
    {"monthly_rent": -1}, {"security_deposit": -1}, {"bedrooms": -1}, {"bedrooms": 32768}, {"bathrooms": -1}, {"area_sqft": 0},
    {"latitude": 91, "longitude": 0}, {"latitude": 0, "longitude": 181}, {"latitude": 1}, {"longitude": 1}, {"postal_code": "1" * 13},
    {"property_type": "castle"}, {"listing_type": "sale"}, {"furnishing_status": "half"},
])
def test_listing_data_rejected(changes):
    with pytest.raises(ValidationError):
        _listing(**changes)


@pytest.mark.parametrize("given,expected", [(None, None), ([], []), (["  Wi  Fi "], ["Wi Fi"]), (["Gym", "gym", "GYM"], ["Gym"]), (["", "  ", 5], []), (["x" * 120], ["x" * 100])])
def test_amenity_cleaning(given, expected):
    assert normalize_amenity_list(given) == expected


@pytest.mark.parametrize("low,high,ok", [(None, None, True), (0, 0, True), (100, 100, True), (100, 200, True), (None, 5, True), (5, None, True), (200, 100, False), (-1, None, False), (None, -1, False)])
def test_budget_range(low, high, ok):
    try:
        PreferenceBase(budget_min=low, budget_max=high)
        assert ok
    except ValidationError:
        assert not ok


@pytest.mark.parametrize("query,low,high", [
    ("flat under 20000", None, 20000), ("flat below 20k", None, 20000), ("max ₹15,000", None, 15000), ("within 18k", None, 18000),
    ("above 10000", 10000, None), ("at least 12k", 12000, None), ("between 10k and 20k", 10000, 20000), ("from 8000 to 12000", 8000, 12000),
    ("₹25000 flat", None, 25000), ("rs. 9000 room", None, 9000), ("flat 22k", None, 22000), ("flat in kudasan", None, None),
])
def test_budget_words(query, low, high):
    parsed = fallback_parse_query(query)
    assert (parsed.budget_min, parsed.budget_max) == (low, high)


@pytest.mark.parametrize("query,bedrooms", [("1 bhk", 1), ("2bhk", 2), ("3 bedroom", 3), ("4 bedrooms", 4), ("2 bed", 2), ("10 bhk", 10), ("11 bhk", None), ("studio", 1), ("flat", None)])
def test_bedroom_words(query, bedrooms):
    assert fallback_parse_query(query).bedrooms == bedrooms


@pytest.mark.parametrize("query,kind", [("studio near infocity", "studio"), ("pg for boys", "pg"), ("hostel", "pg"), ("villa", "house"), ("independent house", "house"), ("apartment", "apartment"), ("flats", "apartment"), ("single room", "room"), ("2 bedroom", None)])
def test_property_type_words(query, kind):
    assert fallback_parse_query(query).property_type == kind


@pytest.mark.parametrize("query,furnishing", [("semi furnished", "semi-furnished"), ("semi-furnished", "semi-furnished"), ("unfurnished", "unfurnished"), ("furnished flat", "furnished"), ("flat", None)])
def test_furnishing_words(query, furnishing):
    assert fallback_parse_query(query).furnishing_status == furnishing


@pytest.mark.parametrize("query,intent", [("2 bhk in raysan", "search"), ("rent trends in koba", "rent_trends"), ("average rent", "rent_trends"), ("compare kudasan and raysan", "compare"), ("kudasan vs sargasan", "compare"), ("what should i ask the landlord", "visit_questions"), ("visit questions", "visit_questions")])
def test_intent(query, intent):
    assert fallback_parse_query(query).intent == intent


@pytest.mark.parametrize("query,locality", [("near daiict", "DA-IICT"), ("near pdpu", "PDEU"), ("gift city", "GIFT City"), ("in kudasan", "Kudasan"), ("sector 21", "Sector 21"), ("sector-7", "Sector 7")])
def test_locality_words(query, locality):
    parsed = fallback_parse_query(query)
    assert locality in parsed.localities and parsed.city == "Gandhinagar"


@pytest.mark.parametrize("query,keyword", [("gym", "gym"), ("wifi", "wi-fi"), ("elevator", "lift"), ("cctv", "security"), ("inverter", "power backup"), ("refrigerator", "fridge"), ("pets allowed", "pet friendly"), ("students", "bachelor"), ("peaceful", "quiet"), ("swimming pool", "pool"), ("terrace", "balcony"), ("covered parking", "covered parking")])
def test_keyword_words(query, keyword):
    assert keyword in fallback_parse_query(query).keywords


@pytest.mark.parametrize("amount,text", [(0, "₹0"), (999, "₹999"), (1000, "₹1,000"), (15000, "₹15,000"), (100000, "₹1,00,000"), (12345678, "₹1,23,45,678")])
def test_indian_money_format(amount, text):
    assert _format_inr(amount) == text


@pytest.mark.parametrize("status,text", [("furnished", "Fully Furnished"), ("SEMI-FURNISHED", "Semi Furnished"), ("unfurnished", "Unfurnished"), (None, "Unfurnished"), ("other", "Unfurnished")])
def test_furnishing_label(status, text):
    assert _display_furnishing(status) == text


@pytest.mark.parametrize("length,cut", [(1, False), (58, False), (59, True), (200, True)])
def test_session_title_length(length, cut):
    title = derive_session_title("a" * length)
    assert title.endswith("...") is cut and len(title) <= 58


NOW = datetime(2026, 5, 20, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("ago,label", [
    (timedelta(seconds=59), "Just now"), (timedelta(seconds=60), "1 min ago"), (timedelta(minutes=59), "59 mins ago"),
    (timedelta(hours=1), "1 hour ago"), (timedelta(hours=11), "11 hours ago"), (timedelta(days=1), "Yesterday"), (timedelta(days=7), "7 days ago"),
])
def test_relative_time(ago, label):
    assert format_history_metadata(NOW - ago, NOW)[1] == label


# ---- who may call what -------------------------------------------------------------------------

PROTECTED = [("get", "/profile/"), ("put", "/profile/"), ("get", "/profile/preferences"), ("put", "/profile/preferences"), ("post", "/profile/change-password"),
             ("get", "/properties/mine"), ("post", "/properties/"), ("get", "/properties/shortlist"), ("post", "/properties/shortlist/sync"),
             ("get", "/ai-search/history"), ("post", "/ai-search/history"), ("delete", "/ai-search/history"), ("post", "/ai-search/query"),
             ("get", "/admin/users"), ("get", "/admin/properties")]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_visitor_is_refused(client, method, path):
    assert client.request(method.upper(), API + path).status_code == 401


@pytest.mark.parametrize("method,path", PROTECTED)
def test_bad_token_is_refused(client, method, path):
    assert client.request(method.upper(), API + path, headers={"Authorization": "Bearer nonsense"}).status_code == 401


@pytest.mark.parametrize("role,status", [("tenant", 403), ("landlord", 403), ("admin", 200)])
@pytest.mark.parametrize("path", ["/admin/users", "/admin/properties"])
def test_admin_only(client, make_user, role, status, path):
    assert client.get(API + path, headers=make_user(role).headers).status_code == status


@pytest.mark.parametrize("role,status", [("tenant", 403), ("admin", 403), ("landlord", 201)])
def test_only_landlords_add_listings(client, make_user, role, status):
    body = dict(title="T", description="D", property_type="apartment", monthly_rent=5000, city="C", state="S")
    assert client.post(f"{API}/properties/", json=body, headers=make_user(role).headers).status_code == status


@pytest.mark.parametrize("method", ["put", "delete"])
def test_another_landlord_cannot_change_a_listing(client, make_user, make_property, method):
    listing = make_property()
    other = make_user("landlord")
    reply = client.request(method.upper(), f"{API}/properties/{listing.id}", json={"title": "x"} if method == "put" else None, headers=other.headers)
    assert reply.status_code == 403


@pytest.mark.parametrize("query,status", [("skip=0&limit=1", 200), ("limit=100", 200), ("limit=0", 422), ("limit=101", 422), ("skip=-1", 422), ("budget_min=abc", 422)])
def test_list_paging_limits(client, query, status):
    assert client.get(f"{API}/properties/?{query}").status_code == status


# ---- known defects ------------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="DEF-07: visitors can list draft and archived listings")
@pytest.mark.parametrize("state", ["draft", "archived"])
def test_def07_visitor_cannot_list_hidden_listings(client, make_property, state):
    make_property(status=state)
    assert client.get(f"{API}/properties/?status={state}").json() == []


@pytest.mark.xfail(strict=True, reason="DEF-07: visitors can open a draft or archived listing")
@pytest.mark.parametrize("state", ["draft", "archived"])
def test_def07_visitor_cannot_open_hidden_listing(client, make_property, state):
    assert client.get(f"{API}/properties/{make_property(status=state).id}").status_code in (401, 403, 404)


@pytest.mark.xfail(strict=True, reason="DEF-08: the token still works after logout")
def test_def08_token_stops_working_after_logout(client, make_user):
    user = make_user("tenant")
    client.post(f"{API}/logout", headers=user.headers)
    assert client.get(f"{API}/profile/", headers=user.headers).status_code == 401


@pytest.mark.xfail(strict=True, reason="DEF-09: the register reply has role null")
def test_def09_register_reply_has_the_role(client, monkeypatch):
    from app.api import auth
    box = {}
    monkeypatch.setattr(auth, "send_email_verification_otp_email", lambda email, otp, *a, **k: box.__setitem__(email, otp))
    email = "new@example.com"
    client.post(f"{API}/send-email-otp", json={"email": email})
    client.post(f"{API}/verify-email-otp", json={"email": email, "otp": box[email]})
    reply = client.post(f"{API}/register", json=dict(email=email, password="Passw0rd123", first_name="A", last_name="B", otp=box[email]))
    assert reply.status_code == 201, reply.text
    assert reply.json()["role"] == "tenant"

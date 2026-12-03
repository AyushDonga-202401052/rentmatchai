import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.api import ai_search as api
from app.core.config import settings
from app.db import models
from app.schemas.ai_search import ParsedSearchFilters as F
from app.schemas.ai_search import PropertyMatchCard, SearchSessionCreate
from app.services import ai_search as s
from conftest import FakeResponse

API = "/api/v1/ai-search"


def test_schema_normalisers():
    assert F(localities=None, keywords="a, b").keywords == ["a", "b"]
    assert F(localities=["x", " "], keywords=5).localities == ["x"]
    assert F(keywords=5).keywords == []
    for raw, want in (("Semi", "semi-furnished"), ("unfurnished", "unfurnished"), ("Furnished", "furnished"), ("odd", None), (3, None)):
        assert F(furnishing_status=raw).furnishing_status == want
    for raw, want in (("flat", "apartment"), ("villa", "house"), ("studio flat", "studio"), ("hostel", "pg"),
                      ("single room", "room"), ("other", "other"), ("castle", None), (None, None)):
        assert F(property_type=raw).property_type == want
    swapped = F(budget_min=9, budget_max=1)
    assert (swapped.budget_min, swapped.budget_max) == (1, 9)
    with pytest.raises(ValueError):
        SearchSessionCreate(title="  ", preview_prompt="x")


def test_small_helpers():
    assert s._format_inr(500) == "₹500"
    assert s._format_inr(15000) == "₹15,000"
    assert s._format_inr(12345678) == "₹1,23,45,678"
    assert s._display_furnishing(None) == "Unfurnished"
    assert s._strip_json_fences('```json\n{"a":1}\n```') == '{"a":1}'
    assert s._haversine_km(0, 0, 0, 0) == 0
    assert s.derive_session_title("  Flat?  ") == "Flat"
    assert s.derive_session_title("x" * 80).endswith("...")
    assert s.format_message_time(datetime(2026, 1, 1, 9, 5)) == "9:05 AM"
    assert s.format_message_time(datetime(2026, 1, 1, tzinfo=timezone.utc))


@pytest.mark.parametrize("ago,category,label", [
    (timedelta(seconds=5), "Today", "Just now"), (timedelta(minutes=1), "Today", "1 min ago"),
    (timedelta(minutes=5), "Today", "5 mins ago"), (timedelta(hours=1), "Today", "1 hour ago"),
    (timedelta(hours=3), "Today", "3 hours ago"), (timedelta(days=1), "Yesterday", "Yesterday"),
    (timedelta(days=3), "Previous 7 Days", "3 days ago"), (timedelta(days=30), "Older", "30 days ago")])
def test_history_labels(ago, category, label):
    now = datetime(2026, 6, 15, 12, 0)
    assert s.format_history_metadata(now - ago, now) == (category, label)


def test_geocoding(fake_http, monkeypatch):
    s._geocode_with_google.cache_clear()
    assert s._resolve_coords(None) is None
    assert s._resolve_coords("Kudasan area")
    assert s._resolve_coords("Atlantis") is None
    monkeypatch.setattr(settings, "GOOGLE_MAPS_API_KEY", "key")
    fake_http(FakeResponse({"results": [{"geometry": {"location": {"lat": 1, "lng": 2}}}]}), FakeResponse({}), ConnectionError())
    s._geocode_with_google.cache_clear()
    assert s._geocode_with_google("a") == (1.0, 2.0)
    assert s._geocode_with_google("b") is None
    assert s._geocode_with_google("c") is None
    s._geocode_with_google.cache_clear()


def gemini(text):
    return FakeResponse({"candidates": [{"content": {"parts": [{"text": text}]}}]})


def openai(text):
    return FakeResponse({"choices": [{"message": {"content": text}}]})


def test_llm_gateway(fake_http, monkeypatch):
    assert s._call_llm("s", "u") is None
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "g")
    calls = fake_http(gemini("hello"), gemini(""), FakeResponse({}), ConnectionError())
    assert s._call_llm("s", "u", expect_json=True) == "hello"
    assert calls[0][1]["json"]["generationConfig"]["responseMimeType"] == "application/json"
    assert [s._call_llm("s", "u") for _ in range(3)] == [None, None, None]
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "o")
    fake_http(openai("yes"), openai(""), FakeResponse({}), ConnectionError())
    assert s._call_llm("s", "u", expect_json=True) == "yes"
    assert [s._call_llm("s", "u") for _ in range(3)] == [None, None, None]


@pytest.mark.parametrize("query,expected", [
    ("questions to ask the landlord", {"intent": "visit_questions"}),
    ("rent trends", {"intent": "rent_trends"}),
    ("compare Kudasan vs Raysan", {"intent": "compare"}),
    ("3 bhk", {"bedrooms": 3}), ("99 bhk", {"bedrooms": None}),
    ("studio", {"bedrooms": 1, "property_type": "studio"}),
    ("pg near daiict", {"property_type": "pg", "landmark": "DA-IICT"}),
    ("villa", {"property_type": "house"}), ("flat", {"property_type": "apartment"}),
    ("a room", {"property_type": "room"}),
    ("semi furnished", {"furnishing_status": "semi-furnished"}),
    ("unfurnished", {"furnishing_status": "unfurnished"}),
    ("furnished", {"furnishing_status": "furnished"}),
    ("between 15k and 25k", {"budget_min": 15000, "budget_max": 25000}),
    ("under 20,000", {"budget_max": 20000}), ("above 10k", {"budget_min": 10000}),
    ("rs 18000", {"budget_max": 18000}), ("my budget 22k", {"budget_max": 22000}),
    ("under 150", {"budget_max": 150}),
    ("sector 7 and sector 7 and sector 99", {"landmark": "Sector 7"}),
    ("pdpu or pdeu", {"localities": ["PDEU"]}),
    ("gandhinagar", {"city": "Gandhinagar"}),
])
def test_fallback_parser(query, expected):
    parsed = s.fallback_parse_query(query)
    for key, value in expected.items():
        assert getattr(parsed, key) == value, key


def test_parser_skips_repeated_keyword(monkeypatch):
    monkeypatch.setattr(s, "KEYWORD_PATTERNS", [("gym", (r"gym",)), ("gym", (r"gym",))])
    assert s.fallback_parse_query("gym").keywords == ["gym"]


def test_parse_with_llm(monkeypatch):
    reply = lambda text: monkeypatch.setattr(s, "_call_llm", lambda *a, **k: text)
    for bad in ("not json", '{"bedrooms": 99}', "[1]"):
        reply(bad)
        assert s.parse_query_to_filters("2 bhk").bedrooms == 2
    reply("{}")
    full = s.parse_query_to_filters("compare furnished 2 bhk flat in kudasan under 20k with parking")
    assert (full.localities, full.landmark, full.budget_max, full.bedrooms) == (["Kudasan"], "Kudasan", 20000, 2)
    assert (full.furnishing_status, full.property_type, full.intent) == ("furnished", "apartment", "compare")
    assert "parking" in full.keywords
    reply(json.dumps({"localities": ["Koba"], "landmark": "Koba", "budget_max": 5, "bedrooms": 1, "furnishing_status": "furnished",
                      "property_type": "house", "keywords": ["Parking"]}))
    kept = s.parse_query_to_filters("unfurnished 3 bhk flat in kudasan under 9000 with parking")
    assert (kept.localities, kept.budget_max, kept.bedrooms, kept.property_type) == (["Koba"], 5, 1, "house")
    assert kept.keywords == ["Parking"]
    reply('{"keywords": []}')
    assert s.parse_query_to_filters("hello").keywords == []


def test_follow_up_keeps_earlier_filters():
    before = F(localities=["Koba"], landmark="Koba", city="Gandhinagar", bedrooms=2, budget_max=9000, furnishing_status="furnished")
    merged = s.parse_query_to_filters("make it cheaper", before)
    assert (merged.localities, merged.bedrooms, merged.budget_max, merged.furnishing_status) == (["Koba"], 2, 9000, "furnished")
    new = s.parse_query_to_filters("only 3 bhk semi furnished", before)
    assert (new.bedrooms, new.furnishing_status) == (3, "semi-furnished")
    priced = s.parse_query_to_filters("under 5000", before)
    assert priced.budget_max == 5000
    assert s.parse_query_to_filters("hello", before).localities == []


def test_follow_up_when_llm_already_has_landmark(monkeypatch):
    monkeypatch.setattr(s, "_call_llm", lambda *a, **k: '{"landmark": "Infocity", "city": "X"}')
    merged = s.parse_query_to_filters("also", F(localities=["Koba"], landmark="Koba", city="Y"))
    assert (merged.landmark, merged.city) == ("Infocity", "X")


def test_keyword_matching():
    assert not s._keyword_matches_property("  ", [], "")
    assert s._keyword_matches_property("wifi", ["Broadband"], "")
    assert s._keyword_matches_property("ac", [], "has ac now")
    assert s._keyword_matches_property("garden", [], "big garden")
    assert s._keyword_matches_property("study nook", [], "studynook")
    assert not s._keyword_matches_property("gym", [""], "garden")


@pytest.mark.xfail(strict=True, reason="DEF-10: the short synonym 'ac' matches inside other words")
def test_def10_air_conditioning_search_must_not_match_a_terrace(client, make_user, make_property):
    user = make_user()
    make_property(amenities=["Terrace"])
    reply = client.post(f"{API}/query", headers=user.headers, json={"query": "flat with ac"}).json()
    reasons = [r for card in reply["assistant_message"]["properties"] for r in card["match_reasons"]]
    assert "Matches: air conditioning" not in reasons


def prop(**extra):
    data = dict(title="Home", description="desc", locality="Kudasan", address_line=None, city="Gandhinagar", monthly_rent=10000,
                bedrooms=2, latitude=None, longitude=None, furnishing_status="furnished", property_type="apartment")
    data.update(extra)
    return SimpleNamespace(**data)


def score(p=None, amenities=(), **filters):
    return s._score_property(p or prop(), list(amenities), F(**filters))


def test_score_budget_and_rooms():
    assert score(budget_max=12000)[0] == 100
    assert score(budget_max=9000)[0] == 29
    assert score(budget_max=5000)[0] == 0
    assert score(budget_min=5000)[0] == 100
    assert score(budget_min=50000)[0] == 0
    assert score(bedrooms=2)[0] == 100
    assert score(bedrooms=3)[0] == 38
    assert score(bedrooms=6)[0] == 0


def test_score_location():
    near = prop(locality="Zone", latitude=23.1852, longitude=72.6288)
    assert score(near, localities=["Kudasan"])[2] == "Near Kudasan"
    mid = prop(locality="Zone", latitude=23.21, longitude=72.6288)
    assert score(mid, landmark="Kudasan")[0] == 85
    farther = prop(locality="Zone", latitude=23.235, longitude=72.6288)
    assert score(farther, landmark="Kudasan")[0] == 60
    away = prop(locality="Zone", latitude=24.0, longitude=72.6)
    assert score(away, landmark="Kudasan", localities=["Raysan"])[0] == 0
    assert score(prop(), localities=["Kudasan"])[1] == ["Located near Kudasan"]
    assert score(prop(), landmark="Kudasan", localities=["Kudasan"])[0] == 100
    nowhere = prop(locality=None)
    assert score(nowhere, localities=["Atlantis"], city="Gandhinagar")[0] == 30
    assert score(nowhere, localities=["Atlantis"])[0] == 0
    assert score(city="Gandhinagar")[1] == ["In Gandhinagar"]
    assert score(city="Surat")[0] == 0


def test_score_other_filters():
    assert score(furnishing_status="furnished")[0] == 100
    assert score(prop(furnishing_status="semi-furnished"), furnishing_status="furnished")[0] == 50
    assert score(furnishing_status="unfurnished")[0] == 0
    assert score(property_type="apartment")[0] == 100
    assert score(property_type="house")[0] == 0
    assert score(amenities=["Gym"], keywords=["gym", "pool"])[0] == 50
    assert score(keywords=["pool"])[0] == 0
    assert score()[:2] == (88, ["2 BHK in Kudasan"])


def test_locality_stats_and_recovery(db):
    homes = [prop(), prop(locality=None, monthly_rent=20000)]
    assert s.compute_locality_stats(homes, [])[0]["count"] == 1
    assert [x["locality"] for x in s.compute_locality_stats(homes, ["kudasan"])] == ["Kudasan"]
    assert len(s.compute_locality_stats(homes, ["Surat"])) == 2
    assert s.compute_locality_stats([], ["Surat"]) == []
    assert s._load_property_amenities(db, []) == {}
    assert s._compute_smart_recovery([]) == (None, None, 0)
    row = lambda n: (n, 1.0, None, [], None, None)
    assert s._compute_smart_recovery([row(0)]) == (0, 0, 0)
    assert s._compute_smart_recovery([row(42), row(10)]) == (42, 40, 1)
    assert not s._has_structured_filters(F())


def test_search_with_preferences_and_embeddings(db, make_user, make_property, monkeypatch):
    user = make_user()
    assert s.search_and_score_properties(db, F(), user.id).cards == []
    make_property(embedding=[1.0, 0.0], amenities=["Gym"], latitude=23.1885, longitude=72.6289)
    make_property(locality=None, property_type="studio", title="Studio", embedding=[0.0, 1.0])
    make_property(status="draft")
    plain = s.search_and_score_properties(db, F(), user.id, 0)
    assert len(plain.cards) == 2 and plain.cards[0].badge == "TOP MATCH"
    db.add(models.RentalPreference(user_id=user.id, budget_max=20000, city="Gandhinagar", furnishing_status="furnished"))
    db.commit()
    with_pref = s.search_and_score_properties(db, F(), user.id, 0, query_text="  ")
    assert any("budget" in r for r in with_pref.cards[0].match_reasons)
    monkeypatch.setattr(s, "generate_embedding", lambda text: [1.0, 0.0])
    blended = s.search_and_score_properties(db, F(bedrooms=2, city="Gandhinagar", furnishing_status="furnished"), user.id, 0, "flat")
    assert blended.cards[0].semanticScore == 100
    described = s.search_and_score_properties(db, F(intent="compare"), user.id, 0, "flat")
    assert described.cards[0].matchScore > described.cards[-1].matchScore
    near = s.search_and_score_properties(db, F(landmark="DA-IICT"), user.id, 0)
    assert any("•" in c.location for c in near.cards)
    none = s.search_and_score_properties(db, F(budget_max=1), user.id, 100)
    assert not none.cards and none.highest_available_score is not None


def test_search_empty_preference(db, make_user, make_property):
    user = make_user()
    make_property()
    db.add(models.RentalPreference(user_id=user.id))
    db.commit()
    assert s.search_and_score_properties(db, F(), user.id, 0).cards


def card(**extra):
    data = dict(id="1", title="Home", price="₹1", monthly_rent=1, location="Here", city="C", beds="1", bedrooms=1,
                property_type="apartment", matchScore=90)
    data.update(extra)
    return PropertyMatchCard(**data)


def test_reply_without_matches():
    assert s._build_relaxation_suggestions(F()).startswith("Try broadening")
    assert s._build_relaxation_suggestions(F(bedrooms=1)).count(",") == 0
    everything = F(budget_max=1, localities=["a"], bedrooms=1, furnishing_status="furnished", property_type="house", keywords=["gym"])
    assert ", or " in s._build_relaxation_suggestions(everything)
    one = s.generate_assistant_response("q", F(bedrooms=1), [], [], False, 50, 40, 35, 1)
    assert "1 listing," in one and "considering" in one
    many = s.generate_assistant_response("q", F(), [], [], False, 50, 40, 35, 2)
    assert "2 listings" in many
    assert "highest available" in s.generate_assistant_response("q", F(), [], [], False, 50, 40)
    assert "no published listings" in s.generate_assistant_response("q", F(), [], [], False)


def test_reply_with_matches(monkeypatch):
    stats = [{"locality": "K", "count": 2, "avg_rent": 2, "min_rent": 1, "max_rent": 3}]
    assert "rental breakdown" in s.generate_assistant_response("q", F(intent="compare"), [card()], stats, True)
    detailed = F(bedrooms=1, furnishing_status="furnished", localities=["K"], budget_max=5000)
    assert "1 BHK furnished near K under" in s.generate_assistant_response("q", detailed, [card()], stats, True)
    assert "your criteria and found 2 matching listings" in s.generate_assistant_response("q", F(), [card(), card()], [], True)
    monkeypatch.setattr(s, "_call_llm", lambda *a, **k: "from model")
    assert s.generate_assistant_response("q", F(), [card()], [], True) == "from model"


def test_search_routes_and_history(client, make_user, make_property):
    user, other = make_user(), make_user()
    home = make_property()
    ask = lambda query, **extra: client.post(f"{API}/query", headers=user.headers, json={"query": query, **extra})
    first = ask("2 bhk in kudasan").json()
    sid = first["session"]["id"]
    assert first["assistant_message"]["properties"]
    assert ask("make it cheaper", session_id=sid).status_code == 200
    visit = ask("what should I ask", session_id=sid, property_id=str(home.id)).json()
    assert visit["assistant_message"]["visit_questions"]["property_id"] == str(home.id)
    assert ask("under 9000", session_id=sid).status_code == 200
    assert ask("   ").status_code == 422
    h = user.headers
    assert len(client.get(f"{API}/history", headers=h).json()) == 1
    assert client.get(f"{API}/history?q=kudasan", headers=h).json()
    assert client.get(f"{API}/history?q=%20", headers=h).json()
    saved = client.post(f"{API}/history", headers=h, json={"title": "T", "preview_prompt": "P"})
    assert saved.status_code == 201
    assert ask("flat", session_id=saved.json()["id"]).status_code == 200
    assert len(client.get(f"{API}/history/{sid}", headers=h).json()["messages"]) == 8
    assert client.get(f"{API}/history/{sid}", headers=other.headers).status_code == 403
    assert client.get(f"{API}/history/{uuid.uuid4()}", headers=h).status_code == 404
    assert client.delete(f"{API}/history/{sid}", headers=h).status_code == 204
    assert client.delete(f"{API}/history", headers=h).status_code == 204
    assert client.get(f"{API}/history", headers=h).json() == []


def test_bad_stored_data_is_ignored(db, make_user, client):
    user = make_user()
    session = models.SearchSession(user_id=user.id, title="t", preview_prompt="p")
    db.add(session)
    db.flush()
    good = str(uuid.uuid4())
    rows = [({"intent": "bad"}, [{"id": "x"}], {"questions": 5, "property_id": "not-a-uuid"}),
            (None, [{"id": good}, {"id": good}, {"id": "zzz"}, "junk", {}], {"property_id": good}),
            (None, [], {"property_id": good}), (None, None, {"shortlisted": False})]
    for filters, cards, visit in rows:
        db.add(models.SearchMessage(session_id=session.id, role="assistant", content="c", parsed_filters=filters,
                                    matched_properties=cards, visit_questions=visit))
    db.commit()
    assert api._extract_session_property_ids(db, session.id) == [uuid.UUID(good)]
    for message in db.query(models.SearchMessage).all():
        out = api._serialize_message(message)
        assert out.parsed_filters is None and out.properties == []
    reply = client.post(f"{API}/query", headers=user.headers, json={"query": "flat", "session_id": str(session.id)})
    assert reply.status_code == 200


def test_unreadable_previous_filters(db, make_user, client):
    user = make_user()
    session = models.SearchSession(user_id=user.id, title="t", preview_prompt="p")
    db.add(session)
    db.flush()
    db.add(models.SearchMessage(session_id=session.id, role="assistant", content="c", parsed_filters={"intent": "bad"}))
    db.commit()
    assert client.post(f"{API}/query", headers=user.headers, json={"query": "flat", "session_id": str(session.id)}).status_code == 200

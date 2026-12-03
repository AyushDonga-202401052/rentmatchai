import json
import uuid
from datetime import date

from app.db import models
from app.services import visit_questions as v


def home(**extra):
    data = dict(title="Home", description="desc", property_type="apartment", listing_type="rent", monthly_rent=10000,
                bedrooms=2, bathrooms=1, city="C", state="S")
    data.update(extra)
    return models.Property(**data)


def test_fallback_questions():
    basic = v._fallback_questions(home())
    assert len(basic) == 7 and "water supply" in basic[0]
    asked = v._fallback_questions(home(), user_prompt="Is parking there for my dog?")
    assert "parking" in asked[0] and "pets" in asked[1].lower()
    complete = home(description="available now, furnished", available_from=None, furnishing_status=None)
    assert not any("move-in?" in q or "furniture" in q for q in v._fallback_questions(complete))
    assert v._property_details(home(available_from=date(2026, 1, 1)))["available_from"] == "2026-01-01"


def test_covered_topic_is_not_asked_again():
    questions = v._fallback_questions(home(description="maintenance and society charge included"))
    assert not any("society charges included" in q for q in questions)


def answered(question, listing_text="", prompt=None, **extra):
    return v._already_answered_by_listing(question, home(**extra), listing_text, prompt)


def test_questions_the_listing_already_answers():
    full = dict(security_deposit=1, area_sqft=500, furnishing_status="furnished", available_from=date(2026, 1, 1), address_line="x")
    for question in ("How much is the monthly rent?", "How much is the security deposit?", "How many bedrooms are there?",
                     "How many bathrooms are there?", "What is the area of the unit?", "Is it furnished already?",
                     "When is it available?", "What is the address exactly?"):
        assert answered(question, **full), question
    assert answered("Is parking free?", "parking")
    assert not answered("Is parking free?", "parking", prompt="parking")
    assert not answered("Who repairs leaks?")


def model_says(monkeypatch, questions=None, raw=None):
    text = raw if raw is not None else json.dumps({"questions": questions})
    monkeypatch.setattr(v, "_call_llm", lambda *a, **k: text)


def test_model_questions(monkeypatch):
    good = ["Who repairs plumbing leaks quickly?", "Is there any society timing rule?", "When are electricity bills paid?"]
    model_says(monkeypatch, good + [good[0], "This is not a question at all", "How much is the monthly rent?"])
    result = v.generate_visit_questions(home(), ["Gym"], user_prompt=" rules ")
    assert result.questions == good
    for bad in ({"questions": [good[0]] * 3}, {"raw": "not json"}, {"raw": '{"questions": []}'}):
        model_says(monkeypatch, **bad)
        assert len(v.generate_visit_questions(home()).questions) == 7


def test_match_property():
    a, b = home(id=uuid.uuid4(), title="Green Villa"), home(id=uuid.uuid4(), title="Blue Villa")
    find = lambda query, hint=None, short=(), recent=(): v._match_property_by_query([a, b], query, hint, set(short), list(recent))
    assert find("") is None
    assert find("nothing here") is None
    assert find("green villa") is a
    assert find("tell me", hint="blue") is b
    assert find("villa", short=[b.id]) is b
    assert find("villa", recent=[b.id, a.id]) is b


def test_turn(db, make_user, make_property):
    user = make_user()
    first = make_property(title="Green Villa", amenities=["Gym"])
    second = make_property(title="Blue Tower", locality=None, status="draft")
    third = make_property(title="Red Court", locality=None)
    turn = lambda query="hello", **extra: v.handle_visit_questions_turn(db, user.id, query, **extra)
    save = lambda p: (db.add(models.SavedProperty(user_id=user.id, property_id=p.id)), db.commit())

    assert "couldn't find" in turn(explicit_property_id=uuid.uuid4())[0]
    assert "Save a property" in turn()[0]
    assert "Please save" in turn(explicit_property_id=second.id)[0]
    assert "Please save" in turn(session_property_ids=[second.id, uuid.uuid4()], query="this flat")[0]
    save(first)
    only = turn()[1]
    assert only.shortlisted and only.questions
    save(third)
    choose = turn()[1]
    assert len(choose.candidates) == 2
    assert turn(session_property_ids=[third.id])[1].property_title == "Red Court"
    assert turn("green villa")[1].property_title == "Green Villa"
    save(second)
    assert turn(explicit_property_id=second.id)[1].shortlisted
    assert "(Gandhinagar)" in turn(explicit_property_id=third.id)[0]

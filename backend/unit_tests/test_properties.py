import io
import uuid
from types import SimpleNamespace

import pytest
from PIL import Image
from pydantic import ValidationError

from app.api import properties
from app.db import models
from app.schemas.property import PropertyCreate, PropertyUpdate, normalize_amenity_list

API = "/api/v1/properties"


def listing(**extra):
    return {"title": "Flat", "description": "Nice", "property_type": "apartment", "monthly_rent": 10000,
            "city": "Gandhinagar", "state": "Gujarat", **extra}


def png(colour="red"):
    buf = io.BytesIO()
    Image.new("RGB", (30, 20), colour).save(buf, "PNG")
    return buf.getvalue()


def upload(client, user, path="photos", colour="red", data=None, content=None):
    return client.post(f"{API}/{path}/upload", headers=user.headers, data=data or {},
                       files={"file": ("a.png", content or png(colour), "image/png")})


def test_schema_helpers():
    assert normalize_amenity_list(None) is None
    assert normalize_amenity_list(["  Wi   Fi ", "wi fi", "", 5]) == ["Wi Fi"]
    assert PropertyCreate(**listing(amenities=None, postal_code="  ")).amenities == []
    assert PropertyCreate(**listing(postal_code=" 382007 ")).postal_code == "382007"
    assert PropertyUpdate(postal_code=" 1 ").postal_code == "1"
    assert PropertyUpdate(postal_code=None).postal_code is None
    assert PropertyUpdate(title="New title").title == "New title"
    for bad in (listing(title="   "), listing(latitude=1)):
        with pytest.raises(ValidationError):
            PropertyCreate(**bad)
    for bad in ({"title": None}, {"city": "  "}, {"description": "   "}):
        with pytest.raises(ValidationError):
            PropertyUpdate(**bad)
    with pytest.raises(ValidationError):
        PropertyUpdate.model_validate(["not a dict"])


def test_create_needs_landlord_with_phone(client, make_user):
    assert client.post(f"{API}/", headers=make_user().headers, json=listing()).status_code == 403
    assert client.post(f"{API}/", headers=make_user("landlord", phone=None).headers, json=listing()).status_code == 403
    made = client.post(f"{API}/", headers=make_user("landlord").headers,
                       json=listing(amenities=["Gym"], image_url=" http://x/a.png "))
    assert made.status_code == 201
    assert made.json()["image_url"] == "http://x/a.png" and made.json()["amenities"] == ["Gym"]


def test_images_through_api(client, make_user):
    owner, other = make_user("landlord"), make_user("landlord")
    thumb = upload(client, owner, "thumbnail").json()["id"]
    hall = upload(client, owner, colour="blue", data={"category": "hall"}).json()["id"]
    made = client.post(f"{API}/", headers=owner.headers,
                       json=listing(uploaded_image_id=thumb, uploaded_photo_ids=[thumb, hall]))
    assert made.status_code == 201 and len(made.json()["gallery_images"]) == 2
    pid = made.json()["id"]
    extra = made.json()["gallery_images"][1]["id"]
    # the same photo again is not duplicated
    again = client.put(f"{API}/{pid}", headers=owner.headers, json={"uploaded_photo_ids": [hall]})
    assert len(again.json()["gallery_images"]) == 2
    kept = client.put(f"{API}/{pid}", headers=owner.headers, json={"retained_photo_ids": [extra]})
    assert len(kept.json()["gallery_images"]) == 2
    removed = client.put(f"{API}/{pid}", headers=owner.headers, json={"retained_photo_ids": []})
    assert len(removed.json()["gallery_images"]) == 1
    # replacing the cover updates the same slot
    cover = client.put(f"{API}/{pid}", headers=owner.headers, json={"image_url": "http://x/new.png"})
    assert cover.json()["image_url"] == "http://x/new.png"
    for body in ({"uploaded_image_id": str(uuid.uuid4())}, {"uploaded_photo_ids": [str(uuid.uuid4())]}):
        assert client.put(f"{API}/{pid}", headers=owner.headers, json=body).status_code == 404
    # upload straight onto a listing
    assert upload(client, owner, "thumbnail", data={"property_id": pid}).status_code == 200
    assert upload(client, owner, colour="green", data={"property_id": pid, "category": "kitchen"}).status_code == 200
    for path in ("thumbnail", "photos"):
        assert upload(client, other, path, data={"property_id": pid}).status_code == 403
        assert upload(client, owner, path, content=b"junk").status_code == 400


def test_shortlist(client, make_user, make_property):
    user, first, second = make_user(), make_property(), make_property()
    h = user.headers
    assert client.get(f"{API}/shortlist", headers=h).json() == []
    for ids in ([], [str(uuid.uuid4())]):
        assert client.post(f"{API}/shortlist/sync", headers=h, json={"property_ids": ids}).json() == []
    synced = client.post(f"{API}/shortlist/sync", headers=h, json={"property_ids": [str(first.id), str(first.id)]})
    assert synced.json() == [str(first.id)]
    assert len(client.post(f"{API}/{second.id}/shortlist", headers=h).json()) == 2
    assert client.delete(f"{API}/{second.id}/shortlist", headers=h).json() == [str(first.id)]
    assert client.post(f"{API}/{uuid.uuid4()}/shortlist", headers=h).status_code == 404


class OtherDatabase:
    """The real session, but reporting a database that is not PostgreSQL."""

    def __init__(self, session):
        self._session = session
        self.bind = SimpleNamespace(dialect=SimpleNamespace(name="other"))

    def __getattr__(self, name):
        return getattr(self._session, name)


def test_non_postgres_paths(db, make_user, make_property):
    user, prop = make_user(), make_property()
    proxy = OtherDatabase(db)
    for _ in range(2):
        properties._insert_ignore_shortlist(proxy, user.id, [prop.id])
        db.commit()
    assert db.query(models.SavedProperty).count() == 1
    request = SimpleNamespace(questions=["Is water available?"])
    for _ in range(2):
        saved = properties.save_visit_questions(prop.id, request, db=proxy, current_user=user)
    assert len(saved) == 1


def test_visit_question_routes(client, make_user, make_property):
    user, prop = make_user(), make_property(amenities=["Parking"])
    h, base = user.headers, f"{API}/{prop.id}/visit-questions"
    assert client.post(f"{base}/generate", headers=h).status_code == 403
    client.post(f"{API}/{prop.id}/shortlist", headers=h)
    assert len(client.post(f"{base}/generate", headers=h).json()["questions"]) >= 3
    saved = client.post(f"{base}/saved", headers=h, json={"questions": ["Water?", "Water?"]}).json()
    assert len(saved) == 1
    assert len(client.get(f"{base}/saved", headers=h).json()) == 1
    assert client.delete(f"{base}/saved/{saved[0]['id']}", headers=h).status_code == 204
    assert client.delete(f"{base}/saved/{saved[0]['id']}", headers=h).status_code == 404


def test_list_filters(client, make_property):
    make_property(amenities=["Wi-Fi"], title="A")
    make_property(city="Surat", property_type="house", monthly_rent=50000, title="B")
    titles = lambda q: sorted(p["title"] for p in client.get(f"{API}/?{q}").json())
    assert titles("") == ["A", "B"]
    assert titles("city=sur&property_type=house&budget_min=40000&budget_max=60000") == ["B"]
    assert titles("amenities=wifi,&amenities=") == ["A"]
    assert titles("status=") == ["A", "B"]
    assert titles("city=nowhere") == []
    assert properties._parse_amenity_query(None) == []


def test_view_mine_update_delete(client, make_user, make_property):
    owner, other = make_user("landlord", last_name="User", phone=None), make_user("landlord")
    prop = make_property(owner)
    url = f"{API}/{prop.id}"
    assert client.get(url).json()["owner_name"] == "Test"
    assert client.get(f"{API}/{uuid.uuid4()}").status_code == 404
    assert len(client.get(f"{API}/mine", headers=owner.headers).json()) == 1
    put = lambda u, body, target=url: client.put(target, headers=u.headers, json=body)
    assert put(owner, {}, f"{API}/{uuid.uuid4()}").status_code == 404
    assert put(other, {}).status_code == 403
    assert put(owner, {}).status_code == 200
    assert put(owner, {"latitude": 23.0}).status_code == 422
    assert put(owner, {"amenities": ["Gym", "Lift"]}).json()["amenities"] == ["Gym", "Lift"]
    assert put(owner, {"amenities": []}).json()["amenities"] == []
    assert put(owner, {"amenities": None, "monthly_rent": 11000}).status_code == 200
    assert client.delete(f"{API}/{uuid.uuid4()}", headers=owner.headers).status_code == 404
    assert client.delete(url, headers=other.headers).status_code == 403
    assert client.delete(url, headers=owner.headers).status_code == 204


def test_amenity_reuse_and_serialiser_without_owner(db, make_property):
    first, second = make_property(amenities=["Gym"]), make_property()
    properties._sync_property_amenities(db, second.id, ["gym", "Pool"])
    db.commit()
    assert db.query(models.Amenity).count() == 2
    assert properties._serialize_properties_with_images(db, []) == []
    ghost = SimpleNamespace(**{c.name: getattr(first, c.name) for c in models.Property.__table__.columns})
    ghost.owner_id = uuid.uuid4()
    assert properties._serialize_properties_with_images(db, [ghost])[0].owner_name is None


def test_embedding_refresh(db, make_property, monkeypatch):
    prop = make_property()
    monkeypatch.setattr(properties, "generate_embedding", lambda text: [0.1])
    properties._refresh_property_embedding(db, prop)
    assert prop.embedding == [0.1] and prop.embedding_model
    monkeypatch.setattr(properties, "generate_embedding", lambda text: None)
    properties._refresh_property_embedding(db, prop)
    assert prop.embedding is None

    def boom(text):
        raise RuntimeError()
    prop.embedding = [1.0]
    monkeypatch.setattr(properties, "generate_embedding", boom)
    properties._refresh_property_embedding(db, prop)
    assert prop.embedding is None

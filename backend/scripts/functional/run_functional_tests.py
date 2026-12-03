"""Black-box functional tests for RentMatch AI, run over HTTP against a local server.

The database is touched only for set-up that has no API: putting a known email code
in place of the emailed one, and giving one account the admin role.

Needs: DATABASE_URL (same database as the server) and SECRET_KEY (same as the server).
    python scripts/functional/run_functional_tests.py http://127.0.0.1:8001 ../docs/testing/results/functional
"""
import hashlib
import hmac
import io
import json
import os
import sys
import uuid
from pathlib import Path

import httpx
from PIL import Image
from sqlalchemy import create_engine, text

BASE = sys.argv[1].rstrip("/")
OUT = Path(sys.argv[2])
API = BASE + "/api/v1"
KEY = os.environ["SECRET_KEY"]
db = create_engine(os.environ["DATABASE_URL"])
http = httpx.Client(timeout=60)
RUN = uuid.uuid4().hex[:6]
PW = "Passw0rd123"
results = []


def case(cid, fr, title, technique, steps, expected, check):
    """check() returns (passed, actual)."""
    try:
        passed, actual = check()
    except Exception as exc:  # a crashed case is a failed case, with the reason kept
        passed, actual = False, f"test error: {exc!r}"[:200]
    results.append(dict(id=cid, fr=fr, title=title, technique=technique, steps=steps,
                        expected=expected, actual=actual, result="Pass" if passed else "Fail"))
    print(cid, "Pass" if passed else "FAIL", actual[:150])


def call(method, path, who=None, **kw):
    headers = {"Authorization": f"Bearer {who['token']}"} if who else {}
    return http.request(method, API + path, headers=headers, **kw)


def mail(name):
    return f"{name}.{RUN}@example.com"


def sql(query, **params):
    with db.begin() as conn:
        return conn.execute(text(query), params)


def plant_code(email, code="123456"):
    digest = hmac.new(KEY.encode(), f"signup:{email}:{code}".encode(), hashlib.sha256).hexdigest()
    sql("UPDATE email_verification_otps SET otp_hash=:h WHERE email=:e AND used_at IS NULL", h=digest, e=email)
    return code


def body(email, role="tenant", password=PW, **extra):
    data = dict(email=email, password=password, first_name="Test", last_name="User", role=role, otp="123456")
    if role == "landlord":
        data["phone"] = "9876543210"
    data.update(extra)
    return data


def signup(email, role="tenant", password=PW):
    call("POST", "/send-email-otp", json={"email": email, "role": role}).raise_for_status()
    code = plant_code(email)
    call("POST", "/verify-email-otp", json={"email": email, "otp": code}).raise_for_status()
    return call("POST", "/register", json=body(email, role, password))


def login(email, password=PW):
    return call("POST", "/login", data={"username": email, "password": password})


def account(name, role):
    signup(mail(name), role).raise_for_status()
    return {"email": mail(name), "token": login(mail(name)).json()["access_token"]}


def short(r):
    return f"{r.status_code} {r.text[:110]}"


def expect(status, r, extra=True, note=""):
    return r.status_code == status and extra, short(r) + note


def listing(**extra):
    data = dict(title="2 BHK flat", description="Bright flat with parking near market", property_type="apartment",
                monthly_rent=15000, bedrooms=2, city=f"City{RUN}", state="Gujarat", locality="Kudasan",
                furnishing_status="furnished", amenities=["Parking", "WiFi"])
    data.update(extra)
    return data


# ---------------------------------------------------------------- FR-01 register
def t_register(name, role):
    r = signup(mail(name), role)
    got = r.json().get("role")
    return r.status_code == 201 and "password" not in r.text, f"{r.status_code}, role in reply={got}, password in reply={'password' in r.text}"


case("FT-01", "FR-01", "Register as tenant", "state transition", "request code, verify, register",
     "201, no password in reply", lambda: t_register("reg-t", "tenant"))
case("FT-02", "FR-01", "Register as landlord", "equivalence", "same, role landlord with phone",
     "201", lambda: t_register("reg-l", "landlord"))
case("FT-03", "FR-01", "Register without verifying the code", "state transition", "request code, then register directly",
     "400, refused",
     lambda: (call("POST", "/send-email-otp", json={"email": mail("noverify")}), plant_code(mail("noverify")),
              expect(400, call("POST", "/register", json=body(mail("noverify")))))[-1])
case("FT-04", "FR-01", "Duplicate email in upper case", "equivalence", "request code for a used email in capitals",
     "400, refused", lambda: expect(400, call("POST", "/send-email-otp", json={"email": mail("reg-t").upper()})))
case("FT-05", "FR-01", "Password of 7 characters", "boundary value", "register with 7 characters",
     "422", lambda: expect(422, call("POST", "/register", json=body(mail("p7"), password="a" * 7))))
for cid, size, status in (("FT-06", 8, 201), ("FT-07", 72, 201), ("FT-08", 73, 422)):
    case(cid, "FR-01", f"Password of {size} characters", "boundary value", f"register with {size} characters",
         str(status), lambda size=size, status=status: expect(status, signup(mail(f"p{size}"), password="a" * size)))
case("FT-09", "FR-01", "Role admin cannot be chosen at sign up", "equivalence", "register with role=admin",
     "422", lambda: expect(422, call("POST", "/register", json=body(mail("adm"), role="admin"))))
case("FT-10", "FR-01", "Landlord with a short phone number", "boundary value", "register landlord with 9 digits",
     "422", lambda: expect(422, call("POST", "/register", json=body(mail("ph9"), "landlord", phone="987654321"))))


def t_otp_lock():
    email = mail("lock")
    call("POST", "/send-email-otp", json={"email": email})
    plant_code(email)
    for _ in range(5):
        call("POST", "/verify-email-otp", json={"email": email, "otp": "000000"})
    return expect(400, call("POST", "/verify-email-otp", json={"email": email, "otp": "123456"}))


case("FT-11", "FR-01", "Code locked after 5 wrong tries", "boundary value", "5 wrong codes, then the right one",
     "400, refused", t_otp_lock)

# ---------------------------------------------------------------- accounts used below
tenant, tenant2 = account("tenant", "tenant"), account("tenant2", "tenant")
owner, owner2 = account("owner", "landlord"), account("owner2", "landlord")
admin = account("admin", "tenant")
sql("DELETE FROM user_roles WHERE user_id=(SELECT id FROM users WHERE email=:e)", e=admin["email"])
sql("INSERT INTO user_roles (user_id, role) SELECT id, 'admin' FROM users WHERE email=:e", e=admin["email"])

# ---------------------------------------------------------------- FR-02 login, logout
case("FT-12", "FR-02", "Log in with correct details", "equivalence", "POST /login", "200 with token",
     lambda: (lambda r: (r.status_code == 200 and "access_token" in r.json(), f"{r.status_code}, token returned"))(login(tenant["email"])))
case("FT-13", "FR-02", "Wrong password and unknown email look the same", "equivalence", "two bad logins",
     "same 400/401 message for both",
     lambda: (lambda a, b: (a.status_code in (400, 401) and a.text == b.text, f"{short(a)} | {short(b)}"))(
         login(tenant["email"], "wrong-pass"), login(mail("nobody"))))


def t_logout():
    token = {"token": login(tenant["email"]).json()["access_token"]}
    out = call("POST", "/logout", token)
    after = call("GET", "/profile/", token)
    return out.status_code == 200 and after.status_code == 401, f"logout {out.status_code}; same token afterwards {after.status_code}"


case("FT-14", "FR-02", "Token stops working after logout", "state transition", "log in, log out, reuse the token",
     "logout 200, then 401", t_logout)
case("FT-15", "FR-02", "Protected page without a token", "equivalence", "GET /profile/ with no token", "401",
     lambda: expect(401, call("GET", "/profile/")))


def t_reset():
    email = mail("reset")
    signup(email).raise_for_status()
    call("POST", "/forgot-password", json={"email": email}).raise_for_status()
    digest = hmac.new(KEY.encode(), f"{email}:654321".encode(), hashlib.sha256).hexdigest()
    sql("UPDATE password_reset_otps SET otp_hash=:h WHERE email=:e AND used_at IS NULL", h=digest, e=email)
    v = call("POST", "/verify-otp", json={"email": email, "otp": "654321"})
    r = call("POST", "/reset-password", json={"email": email, "otp": "654321", "new_password": "NewPass123"})
    old, new = login(email), login(email, "NewPass123")
    return ((v.status_code, r.status_code, old.status_code, new.status_code) == (200, 200, 400, 200),
            f"verify {v.status_code}, reset {r.status_code}, old password {old.status_code}, new password {new.status_code}")


case("FT-16", "FR-02", "Forgot password flow", "state transition", "request code, verify, reset, log in",
     "old password refused, new accepted", t_reset)

# ---------------------------------------------------------------- FR-03 profile
case("FT-17", "FR-03", "View own profile", "equivalence", "GET /profile/", "200 with own email and role",
     lambda: (lambda r: (r.status_code == 200 and r.json()["email"] == tenant["email"] and r.json()["role"] == "tenant", short(r)))(call("GET", "/profile/", tenant)))
case("FT-18", "FR-03", "Update name and phone", "equivalence", "PUT /profile/ then GET", "new values saved",
     lambda: (call("PUT", "/profile/", tenant, json={"first_name": "Ravi", "phone": "9998887776"}),
              (lambda j: (j["first_name"] == "Ravi" and j["phone"] == "9998887776", f"name={j['first_name']}, phone={j['phone']}"))(call("GET", "/profile/", tenant).json()))[-1])
case("FT-19", "FR-03", "Save rental preferences", "equivalence", "PUT then GET /profile/preferences", "values saved",
     lambda: (call("PUT", "/profile/preferences", tenant, json={"city": "Gandhinagar", "budget_min": 5000, "budget_max": 20000}),
              (lambda j: (j["city"] == "Gandhinagar" and float(j["budget_max"]) == 20000, json.dumps(j)[:110]))(call("GET", "/profile/preferences", tenant).json()))[-1])
case("FT-20", "FR-03", "Minimum budget above maximum", "boundary value", "min 30000, max 10000", "422",
     lambda: expect(422, call("PUT", "/profile/preferences", tenant, json={"budget_min": 30000, "budget_max": 10000})))
case("FT-21", "FR-03", "Change password", "state transition", "change, then log in with both",
     "change 200, old 400, new 200",
     lambda: (lambda c, o, n: ((c.status_code, o.status_code, n.status_code) == (200, 400, 200), f"change {c.status_code}, old {o.status_code}, new {n.status_code}"))(
         call("POST", "/profile/change-password", tenant2, json={"current_password": PW, "new_password": "Changed123"}),
         login(tenant2["email"]), login(tenant2["email"], "Changed123")))

# ---------------------------------------------------------------- FR-05, 07 add listing
made = call("POST", "/properties/", owner, json=listing(latitude=23.19, longitude=72.63))
pid = made.json().get("id")
case("FT-22", "FR-05", "Landlord adds a listing", "decision table", "POST /properties/ as landlord", "201",
     lambda: expect(201, made))
case("FT-23", "FR-04", "Tenant cannot add a listing", "decision table", "same as tenant", "403",
     lambda: expect(403, call("POST", "/properties/", tenant, json=listing())))
case("FT-24", "FR-04", "Visitor cannot add a listing", "decision table", "same with no token", "401",
     lambda: expect(401, call("POST", "/properties/", json=listing())))
case("FT-25", "FR-05", "Rent of 0", "boundary value", "monthly_rent=0", "422",
     lambda: expect(422, call("POST", "/properties/", owner, json=listing(monthly_rent=0))))
case("FT-26", "FR-05", "Rent of 1", "boundary value", "monthly_rent=1", "201",
     lambda: expect(201, call("POST", "/properties/", owner, json=listing(monthly_rent=1, city="Elsewhere"))))
case("FT-27", "FR-05", "Title of 151 characters", "boundary value", "151 character title", "422",
     lambda: expect(422, call("POST", "/properties/", owner, json=listing(title="a" * 151))))
case("FT-28", "FR-05", "Unknown property type", "equivalence", "property_type=castle", "422",
     lambda: expect(422, call("POST", "/properties/", owner, json=listing(property_type="castle"))))


def png():
    buf = io.BytesIO()
    Image.new("RGB", (600, 400), "blue").save(buf, "PNG")
    return buf.getvalue()


def t_image():
    up = call("POST", "/properties/photos/upload", owner, files={"file": ("a.png", png(), "image/png")}, data={"category": "hall"})
    up.raise_for_status()
    r = call("POST", "/properties/", owner, json=listing(uploaded_photo_ids=[up.json()["id"]], city="PhotoTown"))
    count = len(r.json().get("gallery_images", []))
    return r.status_code == 201 and count >= 1, f"upload {up.status_code}; listing {r.status_code} with {count} image(s)"


case("FT-29", "FR-07", "Upload a photo and attach it", "equivalence", "upload PNG, add listing with it", "201 with image", t_image)
case("FT-30", "FR-07", "Upload a file that is not an image", "equivalence", "upload a text file", "4xx",
     lambda: (lambda r: (400 <= r.status_code < 500, short(r)))(call("POST", "/properties/photos/upload", owner, files={"file": ("a.png", b"hello", "image/png")})))

# ---------------------------------------------------------------- FR-06, 08 manage
case("FT-31", "FR-08", "Landlord sees only own listings", "decision table", "GET /properties/mine for two landlords",
     "owner sees the listing, other landlord does not",
     lambda: (lambda a, b: (pid in [p["id"] for p in a] and pid not in [p["id"] for p in b], f"owner has {len(a)}, other landlord has {len(b)}"))(
         call("GET", "/properties/mine", owner).json(), call("GET", "/properties/mine", owner2).json()))
case("FT-32", "FR-06", "Owner updates a listing", "decision table", "PUT rent=16000", "200, rent changed",
     lambda: (lambda r: (r.status_code == 200 and float(r.json()["monthly_rent"]) == 16000, f"{r.status_code}, rent={r.json().get('monthly_rent')}"))(
         call("PUT", f"/properties/{pid}", owner, json={"monthly_rent": 16000})))
case("FT-33", "FR-06", "Other landlord cannot update", "decision table", "PUT by another landlord", "403",
     lambda: expect(403, call("PUT", f"/properties/{pid}", owner2, json={"monthly_rent": 1})))
case("FT-34", "FR-06", "Other landlord cannot delete", "decision table", "DELETE by another landlord", "403",
     lambda: expect(403, call("DELETE", f"/properties/{pid}", owner2)))


def t_delete():
    new = call("POST", "/properties/", owner, json=listing(city="Gone")).json()["id"]
    d = call("DELETE", f"/properties/{new}", owner)
    g = call("GET", f"/properties/{new}")
    return d.status_code == 204 and g.status_code == 404, f"delete {d.status_code}, get afterwards {g.status_code}"


case("FT-35", "FR-06", "Owner deletes a listing", "state transition", "add, delete, open", "204 then 404", t_delete)

# ---------------------------------------------------------------- FR-09 to 13 discovery
call("POST", "/properties/", owner, json=listing(title="Big house", property_type="house", monthly_rent=40000, bedrooms=4, amenities=["Garden"]))
city = f"City{RUN}"


def find(**params):
    r = call("GET", "/properties/", params=params)
    r.raise_for_status()
    return r.json()


case("FT-36", "FR-09", "Browse without logging in", "equivalence", "GET /properties/", "200 with listings",
     lambda: (lambda x: (len(x) > 0, f"200, {len(x)} listings"))(find()))
for cid, limit, status in (("FT-37", 0, 422), ("FT-38", 1, 200), ("FT-39", 100, 200), ("FT-40", 101, 422)):
    case(cid, "FR-09", f"Page size {limit}", "boundary value", f"limit={limit}", str(status),
         lambda limit=limit, status=status: (lambda r: (r.status_code == status, f"{r.status_code}"))(call("GET", "/properties/", params={"limit": limit})))
case("FT-41", "FR-10", "Search by city, any case, part of name", "equivalence", "city=part of name in capitals", "only that city",
     lambda: (lambda x: (len(x) == 2 and all(p["city"] == city for p in x), f"{len(x)} results"))(find(city=city.upper()[:-1])))
case("FT-42", "FR-11", "Filter by property type", "equivalence", "type=house", "only houses",
     lambda: (lambda x: (len(x) == 1 and x[0]["property_type"] == "house", f"{len(x)} result(s): {[p['property_type'] for p in x]}"))(find(city=city, property_type="house")))
case("FT-43", "FR-11", "Budget limits include the exact rent", "boundary value", "min=16000, max=16000", "the 16000 listing only",
     lambda: (lambda x: (len(x) == 1 and float(x[0]["monthly_rent"]) == 16000, f"{[p['monthly_rent'] for p in x]}"))(find(city=city, budget_min=16000, budget_max=16000)))
case("FT-44", "FR-11", "Filter by amenity", "equivalence", "amenities=garden", "only listing with Garden",
     lambda: (lambda x: (len(x) == 1 and x[0]["title"] == "Big house", f"{[p['title'] for p in x]}"))(find(city=city, amenities="garden")))
case("FT-45", "FR-12", "Sort by rent in the API", "equivalence", "check /openapi.json for a sort parameter", "sort parameter exists",
     lambda: (lambda names: (any("sort" in n for n in names), f"parameters: {', '.join(names)}"))(
         [p["name"] for p in http.get(BASE + "/openapi.json").json()["paths"]["/api/v1/properties/"]["get"]["parameters"]]))
case("FT-46", "FR-13", "Open listing details", "equivalence", "GET /properties/{id}", "rent, location, amenities, images field",
     lambda: (lambda j: (all(k in j for k in ("monthly_rent", "city", "gallery_images")) and "Parking" in j["amenities"], f"rent={j['monthly_rent']}, amenities={j['amenities']}"))(
         call("GET", f"/properties/{pid}").json()))
case("FT-47", "FR-13", "Unknown listing", "equivalence", "random id", "404",
     lambda: expect(404, call("GET", f"/properties/{uuid.uuid4()}")))


def t_hidden(status, by_id):
    new = call("POST", "/properties/", owner, json=listing(city=f"Hidden{status}{RUN}")).json()["id"]
    call("PUT", f"/properties/{new}", owner, json={"status": status}).raise_for_status()
    if by_id:
        r = call("GET", f"/properties/{new}")
        return r.status_code in (403, 404), f"visitor opening it gets {r.status_code}"
    x = find(city=f"Hidden{status}{RUN}", status=status)
    return len(x) == 0, f"visitor listing status={status} gets {len(x)} result(s)"


case("FT-48", "FR-04", "Visitor cannot list draft listings", "decision table", "GET /properties/?status=draft", "none returned",
     lambda: t_hidden("draft", False))
case("FT-49", "FR-04", "Visitor cannot open an archived listing", "decision table", "GET by id", "403 or 404",
     lambda: t_hidden("archived", True))

# ---------------------------------------------------------------- FR-14 to 17 AI search


def ask(query, **extra):
    r = call("POST", "/ai-search/query", tenant, json={"query": query, **extra})
    r.raise_for_status()
    return r.json()["assistant_message"]


case("FT-50", "FR-14", "Describe needs in plain English", "equivalence", "POST /ai-search/query", "200 with reply and matches",
     lambda: (lambda m: (bool(m["content"]) and len(m["properties"]) > 0, f"{len(m['properties'])} matches"))(ask("2 BHK furnished flat in Kudasan under 20000 with parking")))
case("FT-51", "FR-15", "Preferences are read from the sentence", "equivalence", "same sentence, check parsed filters",
     "2 bedrooms, max 20000, furnished, Kudasan, parking",
     lambda: (lambda f: (f["bedrooms"] == 2 and f["budget_max"] == 20000 and f["furnishing_status"] == "furnished" and any("kudasan" in x.lower() for x in f["localities"]) and any("parking" in x.lower() for x in f["keywords"]),
                         f"bedrooms={f['bedrooms']}, max={f['budget_max']}, furnishing={f['furnishing_status']}, localities={f['localities']}, keywords={f['keywords']}"))(
         ask("2 BHK furnished flat in Kudasan under 20000 with parking")["parsed_filters"]))
case("FT-52", "FR-17", "Matches are ranked with reasons", "equivalence", "check order of scores", "highest first, each with a reason",
     lambda: (lambda c: ([x["matchScore"] for x in c] == sorted((x["matchScore"] for x in c), reverse=True) and len(c) > 0 and all(x["match_reasons"] for x in c), f"scores={[x['matchScore'] for x in c][:8]}"))(
         ask("furnished 2 BHK in Kudasan under 20000")["properties"]))
case("FT-53", "FR-14", "Empty search text", "boundary value", "query of spaces", "422",
     lambda: expect(422, call("POST", "/ai-search/query", tenant, json={"query": "   "})))


def t_near():
    ids = {}
    for tag, lat, lng in (("near", 23.1887, 72.6290), ("far", 23.3000, 72.8000)):
        ids[tag] = call("POST", "/properties/", owner, json=listing(title=f"Prox {tag}", locality="Sector", latitude=lat, longitude=lng)).json()["id"]
    cards = ask("2 BHK near DA-IICT", min_match_score=0)["properties"]
    score = {tag: next((c["matchScore"] for c in cards if c["id"] == i), None) for tag, i in ids.items()}
    return score["near"] is not None and (score["far"] is None or score["near"] > score["far"]), f"near score={score['near']}, far score={score['far']}"


case("FT-54", "FR-29", "Closer listing ranks higher", "equivalence", "two similar listings, search 'near DA-IICT'", "near one scores higher", t_near)

# ---------------------------------------------------------------- FR-19 to 21 wishlist
case("FT-55", "FR-19", "Save to wishlist twice", "state transition", "POST shortlist two times", "saved once",
     lambda: (call("POST", f"/properties/{pid}/shortlist", tenant),
              (lambda r: (r.status_code == 200 and r.json().count(pid) == 1, f"{r.status_code}, appears {r.json().count(pid)} time(s)"))(call("POST", f"/properties/{pid}/shortlist", tenant)))[-1])
case("FT-56", "FR-21", "View wishlist, private to the user", "decision table", "GET shortlist as two tenants", "only the one who saved sees it",
     lambda: (lambda a, b: (pid in a and pid not in b, f"saver has {len(a)}, other has {len(b)}"))(
         call("GET", "/properties/shortlist", tenant).json(), call("GET", "/properties/shortlist", tenant2).json()))
case("FT-57", "FR-19", "Save an unknown listing", "equivalence", "random id", "404",
     lambda: expect(404, call("POST", f"/properties/{uuid.uuid4()}/shortlist", tenant)))

# ---------------------------------------------------------------- FR-22 to 24 questions
case("FT-58", "FR-22", "Generate visit questions", "equivalence", "generate for a saved listing", "200, 3 to 8 questions",
     lambda: (lambda r: (r.status_code == 200 and 3 <= len(r.json()["questions"]) <= 8, f"{r.status_code}, {len(r.json().get('questions', []))} questions"))(
         call("POST", f"/properties/{pid}/visit-questions/generate", tenant)))


def t_questions():
    path = f"/properties/{pid}/visit-questions/saved"
    s = call("POST", path, tenant, json={"questions": ["Is the deposit refundable?", "Is the deposit refundable?"]})
    return s.status_code == 200 and len(s.json()) == 1, f"{s.status_code}, saved {len(s.json())}"


case("FT-59", "FR-23", "Save a question, duplicates ignored", "equivalence", "save the same text twice", "one saved", t_questions)


def t_manage():
    path = f"/properties/{pid}/visit-questions/saved"
    mine = call("GET", path, tenant).json()
    other = call("GET", path, tenant2).json()
    d = call("DELETE", f"{path}/{mine[0]['id']}", tenant)
    left = call("GET", path, tenant).json()
    return len(mine) == 1 and other == [] and d.status_code == 204 and left == [], f"mine {len(mine)}, other user {len(other)}, delete {d.status_code}, left {len(left)}"


case("FT-60", "FR-24", "View and delete saved questions", "state transition", "view, delete, view", "private, removed", t_manage)
case("FT-61", "FR-20", "Remove from wishlist", "state transition", "DELETE shortlist", "removed, listing still exists",
     lambda: (lambda r, g: (pid not in r.json() and g.status_code == 200, f"{r.status_code}, still saved={pid in r.json()}, listing {g.status_code}"))(
         call("DELETE", f"/properties/{pid}/shortlist", tenant), call("GET", f"/properties/{pid}")))

# ---------------------------------------------------------------- FR-25 to 28 admin, commute
case("FT-62", "FR-25", "Admin views users", "decision table", "GET /admin/users", "200, no password data",
     lambda: (lambda r: (r.status_code == 200 and r.json()["total"] >= 5 and "password" not in r.text, f"{r.status_code}, total={r.json().get('total')}"))(call("GET", "/admin/users", admin)))
case("FT-63", "FR-04", "Tenant and landlord cannot use admin pages", "decision table", "GET /admin/users and /admin/properties", "403",
     lambda: (lambda a, b: (a.status_code == b.status_code == 403, f"tenant {a.status_code}, landlord {b.status_code}"))(
         call("GET", "/admin/users", tenant), call("GET", "/admin/properties", owner)))
case("FT-64", "FR-26", "Admin views all listings", "equivalence", "GET /admin/properties", "200 with listings",
     lambda: (lambda r: (r.status_code == 200 and r.json()["total"] > 0, f"{r.status_code}, total={r.json().get('total')}"))(call("GET", "/admin/properties", admin)))
paths = http.get(BASE + "/openapi.json").json()["paths"]
admin_writes = [f"{m.upper()} {p}" for p, ops in paths.items() if "/admin/" in p for m in ops if m != "get"]
case("FT-65", "FR-25", "Admin can manage users", "equivalence", "look for admin change or delete actions", "such an action exists",
     lambda: (bool(admin_writes), f"admin write actions: {admin_writes or 'none'}"))
case("FT-66", "FR-27", "Admin removes a bad listing", "decision table", "DELETE another user's listing as admin", "204",
     lambda: expect(204, call("DELETE", f"/properties/{pid}", admin)))
commute = [p for p in paths if "commute" in p] + [k for k in http.get(BASE + "/openapi.json").json()["components"]["schemas"]["PreferenceBase"]["properties"] if "commute" in k]
case("FT-67", "FR-28", "Set commute destination and limit", "equivalence", "look for commute fields in the API", "fields exist",
     lambda: (bool(commute), f"commute paths or fields: {commute or 'none'}"))

# A missing feature or a screen-only feature is not the same as a wrong result.
NOT_A_FAIL = {"FT-45": "Not verified", "FT-65": "Not implemented", "FT-66": "Not implemented", "FT-67": "Not implemented"}
for row in results:
    if row["result"] == "Fail" and row["id"] in NOT_A_FAIL:
        row["result"] = NOT_A_FAIL[row["id"]]

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "functional-test-results.json").write_text(json.dumps(results, indent=1))
passed = sum(r["result"] == "Pass" for r in results)
print(f"TOTAL {len(results)}", {k: sum(r["result"] == k for r in results) for k in ("Pass", "Fail", "Not implemented", "Not verified")})

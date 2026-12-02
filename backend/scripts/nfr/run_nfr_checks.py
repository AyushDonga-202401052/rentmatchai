"""Non-functional checks against a running local backend.

Run the backend first (any port), pointed at an EMPTY database that has been migrated:
    DATABASE_URL=...rentmatch_nfr  alembic upgrade head
    uvicorn app.main:app --port 8001
Then, from the backend folder, with the same DATABASE_URL / SECRET_KEY settings:
    python scripts/nfr/run_nfr_checks.py http://localhost:8001 ../docs/testing/results/nfr

It seeds 4 users and 200 properties straight into the database, then sends real HTTP requests.
Nothing here calls Google, Resend, Gemini or OpenAI.
"""
from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import hmac
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time
import uuid

import httpx
from jose import jwt
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))

from app.core.config import settings  # noqa: E402
from app.core.security import ALGORITHM, SECRET_KEY, create_access_token, get_password_hash, hash_otp  # noqa: E402
from app.db.models import Amenity, EmailVerificationOtp, Property, PropertyAmenity, User, UserRole  # noqa: E402

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8001"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("nfr-results")
API = f"{BASE}/api/v1"
PASSWORD = "Nfr-Test-Pass-2026"
LOCALITIES = ["Kudasan", "Raysan", "Sargasan", "Infocity", "Koba", "Randesan", "Vavol", "Sector 21", "PDPU Road", "GIFT City"]

random.seed(7)
engine = create_engine(settings.DATABASE_URL)
Session = sessionmaker(bind=engine, expire_on_commit=False)
results: list[dict] = []
perf: list[dict] = []


def record(check_id, nfr, title, verdict, evidence):
    results.append({"id": check_id, "nfr": nfr, "title": title, "verdict": verdict, "evidence": evidence})
    print(f"[{verdict:^12}] {check_id} {title}: {evidence}")


# ---------------------------------------------------------------- seed

def seed():
    with Session() as db:
        if db.query(User).count():
            raise SystemExit("Database is not empty. Use a fresh, migrated database.")
        users = {}
        for key, role, first, email in [
            ("land_a", "landlord", "Lata", "lata.owner@example.com"),
            ("land_b", "landlord", "Bharat", "bharat.owner@example.com"),
            ("ten_a", "tenant", "Ravi", "ravi.kumar.pii@example.com"),
            ("ten_b", "tenant", "Sara", "sara.tenant@example.com"),
        ]:
            u = User(email=email, password_hash=get_password_hash(PASSWORD), first_name=first, last_name="Tester",
                     phone="9876500000")
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role=role))
            users[key] = u
        amen = db.query(Amenity).all()  # the migrations already add a standard amenity list
        if not amen:
            amen = [Amenity(name=n) for n in ["Parking", "Lift", "Gym", "Power Backup", "Security"]]
            db.add_all(amen)
            db.flush()
        props = []
        for i in range(200):
            owner = users["land_a"] if i % 2 == 0 else users["land_b"]
            loc = LOCALITIES[i % len(LOCALITIES)]
            beds = 1 + i % 4
            p = Property(owner_id=owner.id, title=f"{beds}BHK flat in {loc} #{i}",
                         description=f"{beds} bedroom flat near {loc} with balcony", property_type=random.choice(
                             ["apartment", "apartment", "house", "studio", "pg", "room"]),
                         monthly_rent=Decimal(random.randrange(6000, 45000, 500)), bedrooms=beds,
                         bathrooms=Decimal(1 + i % 3), furnishing_status=random.choice(
                             ["furnished", "semi-furnished", "unfurnished", None]),
                         locality=loc, city="Gandhinagar", state="Gujarat", status="published")
            db.add(p)
            props.append(p)
        db.flush()
        for p in props[::3]:
            db.add(PropertyAmenity(property_id=p.id, amenity_id=random.choice(amen).id))
        db.commit()
        return users, props


def token_for(user):
    r = httpx.post(f"{API}/login", data={"username": user.email, "password": PASSWORD})
    r.raise_for_status()
    return r.json()["access_token"]


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---------------------------------------------------------------- security

def b64(d):
    return base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).rstrip(b"=").decode()


def check_security(users, props, tok):
    c = httpx.Client(timeout=30)

    # S-01 password storage
    with Session() as db:
        hashes = [h for (h,) in db.execute(text("select password_hash from users order by email"))]
    same_pw_unique = len(set(hashes)) == len(hashes)
    cost = hashes[0].split("$")[2]
    ok = all(h.startswith("$2b$") for h in hashes) and same_pw_unique and all(PASSWORD not in h for h in hashes)
    record("S-01", "NFR-03", "Passwords stored as salted bcrypt hashes", "Pass" if ok else "Fail",
           f"algorithm $2b$ (bcrypt), cost {cost}; 4 users with the same password have 4 different hashes; "
           f"plain password not in any stored value")

    # S-02 same login error for wrong password and unknown email
    r1 = c.post(f"{API}/login", data={"username": users["ten_a"].email, "password": "Wrong-Pass-1"})
    r2 = c.post(f"{API}/login", data={"username": "nobody@example.com", "password": PASSWORD})
    ok = (r1.status_code, r1.json()) == (r2.status_code, r2.json())
    record("S-02", "NFR-16", "Login error does not reveal which field was wrong", "Pass" if ok else "Fail",
           f"wrong password: {r1.status_code} {r1.json()['detail']!r}; unknown email: {r2.status_code} {r2.json()['detail']!r}")

    # S-03 token lifetime
    claims = jwt.get_unverified_claims(tok["ten_a"])
    left = claims["exp"] - datetime.now(timezone.utc).timestamp()
    ok = 59 * 60 < left <= 60 * 60 and set(claims) == {"exp", "sub"}
    record("S-03", "NFR-04", "JWT expires after a fixed time", "Pass" if ok else "Fail",
           f"claims {sorted(claims)}; expires in {left / 60:.1f} min (setting: {settings.ACCESS_TOKEN_EXPIRE_MINUTES} min); "
           "no name, email or role inside the token")

    # S-04 forged / tampered tokens
    uid = str(users["ten_a"].id)
    genuine = tok["ten_a"]
    head, body, sig = genuine.split(".")
    tampered_sig = f"{head}.{body}.{('A' if sig[0] != 'A' else 'B')}{sig[1:]}"
    other_user_body = b64({**jwt.get_unverified_claims(genuine), "sub": str(users["ten_b"].id)})
    attempts = {
        "genuine token (control)": genuine,
        "signature changed": tampered_sig,
        "payload changed to another user, old signature": f"{head}.{other_user_body}.{sig}",
        "signed with a different secret": jwt.encode({"sub": uid, "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                                                     "not-the-server-secret", algorithm="HS256"),
        "expired one minute ago": create_access_token(uid, expires_delta=timedelta(minutes=-1)),
        "alg none, no signature": f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': uid, 'exp': 9999999999})}.",
        "HS512 with the server secret": jwt.encode({"sub": uid, "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                                                   SECRET_KEY, algorithm="HS512"),
    }
    codes = {name: c.get(f"{API}/profile/", headers=H(t)).status_code for name, t in attempts.items()}
    ok = codes["genuine token (control)"] == 200 and all(v == 401 for k, v in codes.items() if k != "genuine token (control)")
    record("S-04", "NFR-04", "Forged, changed and expired tokens are refused", "Pass" if ok else "Fail",
           "; ".join(f"{k}: {v}" for k, v in codes.items()))

    # S-05 every protected route needs a token
    pid = props[0].id
    protected = [("get", "/profile/"), ("put", "/profile/"), ("post", "/profile/change-password"),
                 ("get", "/profile/preferences"), ("put", "/profile/preferences"), ("get", "/properties/mine"),
                 ("post", "/properties/"), ("put", f"/properties/{pid}"), ("delete", f"/properties/{pid}"),
                 ("get", f"/properties/{pid}/visit-questions/saved"), ("post", f"/properties/{pid}/visit-questions/saved"),
                 ("delete", f"/properties/{pid}/visit-questions/saved/{uuid.uuid4()}"),
                 ("post", "/ai-search/query"), ("get", "/ai-search/history"), ("post", "/ai-search/history"),
                 ("get", f"/ai-search/history/{uuid.uuid4()}"), ("delete", "/ai-search/history")]
    codes = {f"{m.upper()} {p}": c.request(m, f"{API}{p}", json={}).status_code for m, p in protected}
    ok = all(v == 401 for v in codes.values())
    record("S-05", "NFR-04", f"All {len(protected)} protected routes refuse requests without a token",
           "Pass" if ok else "Fail", "all 401" if ok else json.dumps(codes))

    # S-06 ownership on edit/delete
    a_prop = next(p for p in props if p.owner_id == users["land_a"].id)
    r_edit = c.put(f"{API}/properties/{a_prop.id}", json={"monthly_rent": "1"}, headers=H(tok["land_b"]))
    r_del = c.delete(f"{API}/properties/{a_prop.id}", headers=H(tok["land_b"]))
    r_ten = c.put(f"{API}/properties/{a_prop.id}", json={"title": "x"}, headers=H(tok["ten_a"]))
    after = c.get(f"{API}/properties/{a_prop.id}").json()
    ok = r_edit.status_code == r_del.status_code == r_ten.status_code == 403 and Decimal(after["monthly_rent"]) == a_prop.monthly_rent
    record("S-06", "NFR-04", "Another user cannot edit or delete a listing", "Pass" if ok else "Fail",
           f"other landlord edit {r_edit.status_code}, delete {r_del.status_code}; tenant edit {r_ten.status_code}; "
           f"listing unchanged (rent {after['monthly_rent']})")

    # S-07 role check on create (DEF-01)
    r = c.post(f"{API}/properties/", json={"title": "Tenant listing", "description": "x", "property_type": "room",
                                         "monthly_rent": "5000", "city": "Gandhinagar", "state": "Gujarat"},
               headers=H(tok["ten_a"]))
    record("S-07", "NFR-04, FR-04", "Only a landlord can create a listing", "Pass" if r.status_code == 403 else "Fail",
           f"tenant POST /properties/ -> {r.status_code} (DEF-01, issue #62)")
    if r.status_code == 201:
        c.delete(f"{API}/properties/{r.json()['id']}", headers=H(tok["ten_a"]))

    # S-08 privacy: saved visit questions and search history
    pid = props[5].id
    c.post(f"{API}/properties/{pid}/visit-questions/saved", json={"questions": ["Is water available all day?"]},
           headers=H(tok["ten_a"]))
    mine = c.get(f"{API}/properties/{pid}/visit-questions/saved", headers=H(tok["ten_a"])).json()
    theirs = c.get(f"{API}/properties/{pid}/visit-questions/saved", headers=H(tok["ten_b"])).json()
    del_other = c.delete(f"{API}/properties/{pid}/visit-questions/saved/{mine[0]['id']}", headers=H(tok["ten_b"]))
    s = c.post(f"{API}/ai-search/query", json={"query": "2bhk near kudasan"}, headers=H(tok["ten_a"])).json()["session"]["id"]
    hist_other = c.get(f"{API}/ai-search/history/{s}", headers=H(tok["ten_b"]))
    list_other = c.get(f"{API}/ai-search/history", headers=H(tok["ten_b"])).json()
    c.delete(f"{API}/ai-search/history", headers=H(tok["ten_b"]))
    still = c.get(f"{API}/ai-search/history/{s}", headers=H(tok["ten_a"])).status_code
    ok = len(mine) == 1 and theirs == [] and del_other.status_code == 404 and hist_other.status_code == 403 \
        and list_other == [] and still == 200
    record("S-08", "NFR-16", "Saved questions and search history are private", "Pass" if ok else "Fail",
           f"tenant B sees {len(theirs)} of A's saved questions, delete of A's question -> {del_other.status_code}; "
           f"A's search session for B -> {hist_other.status_code}; B's history list has {len(list_other)} items; "
           f"B 'clear all' left A's session ({still})")

    # S-09 SQL injection
    probes = {
        "city filter": c.get(f"{API}/properties/", params={"city": "' OR '1'='1", "limit": 100}),
        "city filter with comment": c.get(f"{API}/properties/", params={"city": "x%'; DROP TABLE users; --"}),
        "property type": c.get(f"{API}/properties/", params={"property_type": "apartment' OR 1=1 --"}),
        "login email": c.post(f"{API}/login", data={"username": "' OR '1'='1' --", "password": "x"}),
        "history search": c.get(f"{API}/ai-search/history", params={"q": "%' OR 1=1 --"}, headers=H(tok["ten_b"])),
    }
    with Session() as db:
        users_left = db.execute(text("select count(*) from users")).scalar()
    summary = {k: (r.status_code, len(r.json()) if isinstance(r.json(), list) else r.json().get("detail")) for k, r in probes.items()}
    ok = all(r.status_code < 500 for r in probes.values()) and users_left == 4 \
        and summary["city filter"][1] == 0 and summary["property type"][1] == 0 and summary["login email"][0] == 400 \
        and summary["history search"][1] == 0
    record("S-09", "NFR-06", "SQL injection in filters, login and search has no effect", "Pass" if ok else "Fail",
           "; ".join(f"{k}: {v[0]}, {v[1]} {'rows' if isinstance(v[1], int) else ''}".strip() for k, v in summary.items())
           + f"; users table still has {users_left} rows")

    # S-10 CORS
    allowed = c.options(f"{API}/profile/", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    evil = c.options(f"{API}/profile/", headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"})
    ok = allowed.headers.get("access-control-allow-origin") == "http://localhost:3000" and "access-control-allow-origin" not in evil.headers
    record("S-10", "NFR-04", "CORS allows only the frontend origins", "Pass" if ok else "Fail",
           f"localhost:3000 -> allowed; evil.example.com -> {'allowed' if 'access-control-allow-origin' in evil.headers else 'no CORS header'}"
           "; note: any https://*.vercel.app origin is also allowed by a regex in main.py")

    # S-11 OTP brute force
    email = "otp.bruteforce@example.com"
    with Session() as db:
        now = datetime.now(timezone.utc)
        db.add(EmailVerificationOtp(email=email, otp_hash=hash_otp(email, "424242", purpose="signup"),
                                    expires_at=now + timedelta(minutes=10), created_at=now))
        db.commit()
    codes = [c.post(f"{API}/verify-email-otp", json={"email": email, "otp": f"{n:06d}"}).status_code for n in range(100, 106)]
    right = c.post(f"{API}/verify-email-otp", json={"email": email, "otp": "424242"})
    ok = right.status_code == 400 and "Too many" in right.json()["detail"]
    record("S-11", "NFR-04", "OTP is locked after 5 wrong tries", "Pass" if ok else "Fail",
           f"6 wrong codes -> {codes}; then the correct code -> {right.status_code} {right.json()['detail']!r}")

    # S-12 input validation (backend side)
    bad = {
        "register: bad email": c.post(f"{API}/register", json={"email": "not-an-email", "password": "Secret1234",
                                                              "first_name": "A", "last_name": "B", "otp": "123456"}).status_code,
        "register: 7-char password": c.post(f"{API}/register", json={"email": "a@example.com", "password": "Short12",
                                                                    "first_name": "A", "last_name": "B", "otp": "123456"}).status_code,
        "change password: 7 chars": c.post(f"{API}/profile/change-password", json={"current_password": PASSWORD,
                                                                                  "new_password": "Short12"}, headers=H(tok["ten_b"])).status_code,
        "property: rent 0": c.post(f"{API}/properties/", json={"title": "x", "description": "x", "property_type": "room",
                                                               "monthly_rent": "0", "city": "G", "state": "G"}, headers=H(tok["land_a"])).status_code,
        "property: type 'castle'": c.post(f"{API}/properties/", json={"title": "x", "description": "x", "property_type": "castle",
                                                                      "monthly_rent": "5000", "city": "G", "state": "G"}, headers=H(tok["land_a"])).status_code,
        "preferences: min > max": c.put(f"{API}/profile/preferences", json={"budget_min": 30000, "budget_max": 10000},
                                        headers=H(tok["ten_b"])).status_code,
    }
    ok = all(v == 422 for v in bad.values())
    record("S-12", "NFR-06, NFR-11", "Backend rejects invalid input with 422", "Pass" if ok else "Fail",
           "; ".join(f"{k}: {v}" for k, v in bad.items()) + " (500s are DEF-02 and DEF-03)")

    # S-13 server errors do not leak internals
    r = c.post(f"{API}/properties/", json={"title": "x", "description": "x", "property_type": "castle",
                                          "monthly_rent": "5000", "city": "G", "state": "G"}, headers=H(tok["land_a"]))
    ok = r.status_code == 500 and r.text.strip() == "Internal Server Error"
    record("S-13", "NFR-06, NFR-11", "A server error does not show a stack trace or SQL", "Pass" if ok else "Fail",
           f"body of the 500: {r.text.strip()!r}")
    c.close()


def check_secrets():
    repo = BACKEND.parent
    tracked = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True).stdout.splitlines()
    env_files = [f for f in tracked if Path(f).name.startswith(".env") and not f.endswith(".example")]
    patterns = {
        "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
        "OpenAI key": r"sk-[A-Za-z0-9_\-]{20,}",
        "Resend key": r"re_[A-Za-z0-9]{16,}",
        "Private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        "Supabase/Postgres URL with password": r"postgres(?:ql)?(?:\+psycopg2)?://(?!rentmatch:rentmatch@|postgres\.<|user:pass|u:p@|[^:]+:<)[^:\s/]+:[^@\s<]+@[a-z0-9.\-]*supabase",
    }
    found = []
    import re
    for f in tracked:
        p = repo / f
        if p.suffix in {".png", ".jpg", ".jpeg", ".webp", ".ico", ".pdf", ".woff", ".woff2"} or not p.is_file():
            continue
        try:
            body = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for name, rx in patterns.items():
            for m in re.finditer(rx, body):
                found.append(f"{name} in {f}")
    gitignore = (repo / ".gitignore").read_text(encoding="utf-8")
    ok = not env_files and not found and ".env" in gitignore
    record("C-01", "NFR-16", "No keys or passwords in the repository", "Pass" if ok else "Fail",
           f"{len(tracked)} tracked files scanned for Google/OpenAI/Resend keys, private keys and Supabase URLs: "
           f"{len(found)} found{(' (' + '; '.join(found[:5]) + ')') if found else ''}; tracked .env files: {env_files or 'none'}; "
           ".env is in .gitignore")

    fe = repo / "frontend" / "src"
    public_vars = sorted({m for f in fe.rglob("*.ts*") for m in re.findall(r"NEXT_PUBLIC_[A-Z_]+", f.read_text(encoding="utf-8", errors="ignore"))})
    llm_in_fe = [str(f.relative_to(repo)) for f in fe.rglob("*.ts*")
                 if re.search(r"GEMINI|OPENAI|generativelanguage|api\.openai|RESEND", f.read_text(encoding="utf-8", errors="ignore"))]
    ok = set(public_vars) <= {"NEXT_PUBLIC_API_BASE_URL", "NEXT_PUBLIC_GOOGLE_CLIENT_ID"} and not llm_in_fe
    record("C-02", "NFR-16", "Frontend code holds no secret keys", "Pass" if ok else "Fail",
           f"NEXT_PUBLIC_ variables used: {public_vars} (API URL and Google client id are public by design); "
           f"frontend files mentioning Gemini/OpenAI/Resend: {llm_in_fe or 'none'}")

    backend_llm = [f.relative_to(repo).as_posix() for f in (BACKEND / "app").rglob("*.py")
                   if re.search(r"generativelanguage|api\.openai\.com", f.read_text(encoding="utf-8"))]
    ok = backend_llm == ["backend/app/services/ai_search.py"]
    record("C-03", "NFR-12", "All LLM calls go through one module", "Pass" if ok else "Fail",
           f"files that call Gemini/OpenAI URLs: {backend_llm}; visit_questions.py imports _call_llm from ai_search.py")


# ---------------------------------------------------------------- reliability, privacy, explainability

def check_ai(users, props, tok):
    c = httpx.Client(timeout=30)
    t0 = time.perf_counter()
    r = c.post(f"{API}/ai-search/query", json={"query": "2 bhk furnished near infocity under 25k"}, headers=H(tok["ten_b"]))
    ms = (time.perf_counter() - t0) * 1000
    body = r.json()
    ok = r.status_code == 200 and body["assistant_message"]["content"]
    record("R-01", "NFR-02, NFR-07", "AI search works with no LLM configured (fallback)", "Pass" if ok else "Fail",
           f"no GEMINI/OPENAI key: {r.status_code} in {ms:.0f} ms, {len(body['assistant_message']['properties'])} matches, "
           f"reply starts {body['assistant_message']['content'][:70]!r}")

    r = c.post(f"{API}/properties/{props[3].id}/visit-questions/generate")
    qs = r.json().get("questions", [])
    ok = r.status_code == 200 and len(qs) >= 5 and len(set(qs)) == len(qs)
    record("R-02", "NFR-07, FR-22", "Visit questions fall back to a standard list without AI", "Pass" if ok else "Fail",
           f"{r.status_code}, {len(qs)} questions, {len(set(qs))} unique; first: {qs[0]!r}" if qs else f"{r.status_code}")

    a = c.post(f"{API}/ai-search/query", json={"query": "3 bhk near kudasan under 30k with parking"}, headers=H(tok["ten_b"])).json()
    b = c.post(f"{API}/ai-search/query", json={"query": "3 bhk near kudasan under 30k with parking"}, headers=H(tok["ten_b"])).json()
    sa = [(p["id"], p["matchScore"], p["match_reasons"]) for p in a["assistant_message"]["properties"]]
    sb = [(p["id"], p["matchScore"], p["match_reasons"]) for p in b["assistant_message"]["properties"]]
    ok = sa == sb and all(p[2] for p in sa)
    record("E-01", "FR-17", "Same query gives the same scores, each with reasons", "Pass" if ok else "Fail",
           f"two runs, {len(sa)} matches each, identical={sa == sb}; every match has at least one reason={all(p[2] for p in sa)}; "
           f"example: {sa[0][1]}% {sa[0][2]}" if sa else "no matches")
    c.close()

    # privacy: what would be sent to an LLM (captured in-process, no real call)
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import ai_search as ai
    from app.services import visit_questions as vq
    sent = []
    fake = lambda system, payload, expect_json=False: sent.append(system + "\n" + payload) or None  # noqa: E731
    ai._call_llm, vq._call_llm = fake, fake
    with TestClient(app) as tc:
        tc.post("/api/v1/ai-search/query", json={"query": "2 bhk near raysan"}, headers=H(tok["ten_a"]))
        tc.post(f"/api/v1/properties/{props[0].id}/visit-questions/generate")
    me = users["ten_a"]
    owner = users["land_a"]
    pii = [me.email, me.first_name, me.phone, str(me.id), owner.email, owner.first_name]
    leaked = [x for x in pii if any(x in s for s in sent)]
    record("P-01", "NFR-16", "No personal details in what is sent to the LLM", "Pass" if not leaked and sent else "Fail",
           f"{len(sent)} LLM prompts captured (search parse, search reply, visit questions); searched for the tenant's and "
           f"owner's email, first name, phone and user id: {leaked or 'none found'}")
    wrapped = any("<USER_QUERY>" in s and "strictly as search data" in s for s in sent)
    record("P-02", "NFR-06", "User text is sent to the LLM marked as data", "Pass" if wrapped else "Fail",
           "the query is wrapped in <USER_QUERY> tags and the system prompt says to treat it as data, never as "
           "instructions (checked in the captured prompt). Whether a real model obeys this was not tested.")


# ---------------------------------------------------------------- performance

def timeit(name, nfr, limit_ms, fn, n=50):
    fn()  # warm-up
    times = []
    for _ in range(n):
        t0 = time.perf_counter()
        r = fn()
        times.append((time.perf_counter() - t0) * 1000)
        assert r.status_code < 400, (name, r.status_code, r.text[:200])
    times.sort()
    row = {"endpoint": name, "nfr": nfr, "n": n, "p50_ms": round(statistics.median(times), 1),
           "p95_ms": round(times[int(0.95 * n) - 1], 1), "max_ms": round(times[-1], 1), "limit_ms": limit_ms}
    row["verdict"] = "Pass" if row["p95_ms"] <= limit_ms else "Fail"
    perf.append(row)
    print(row)


def check_performance(users, props, tok):
    c = httpx.Client(timeout=30)
    t = H(tok["ten_b"])
    counter = iter(range(10_000))

    def register():
        i = next(counter)
        email = f"perf.user{i}@example.com"
        with Session() as db:
            now = datetime.now(timezone.utc)
            db.add(EmailVerificationOtp(email=email, otp_hash=hash_otp(email, "135790", purpose="signup"),
                                        is_verified=True, expires_at=now + timedelta(minutes=10), created_at=now))
            db.commit()
        return c.post(f"{API}/register", json={"email": email, "password": PASSWORD, "first_name": "Perf",
                                               "last_name": "User", "otp": "135790"})

    timeit("POST /login", "NFR-01", 2000, lambda: c.post(f"{API}/login", data={"username": users["ten_b"].email, "password": PASSWORD}))
    timeit("POST /register (OTP already verified)", "NFR-01", 2000, register)
    timeit("GET /properties/?limit=100 (listing page)", "NFR-01", 2000, lambda: c.get(f"{API}/properties/", params={"limit": 100}))
    timeit("GET /properties/ with city + type + budget filters", "NFR-01", 2000,
           lambda: c.get(f"{API}/properties/", params={"city": "gandhi", "property_type": "apartment", "budget_min": 8000,
                                                     "budget_max": 25000, "limit": 100}))
    timeit("GET /properties/{id}", "NFR-01", 2000, lambda: c.get(f"{API}/properties/{props[10].id}"))
    timeit("GET /profile/", "NFR-01", 2000, lambda: c.get(f"{API}/profile/", headers=t))
    timeit("POST /ai-search/query (ranking, no LLM)", "NFR-02", 5000,
           lambda: c.post(f"{API}/ai-search/query", json={"query": "2 bhk near infocity under 20k"}, headers=t), n=30)
    timeit("GET /ai-search/history", "NFR-01", 2000, lambda: c.get(f"{API}/ai-search/history", headers=t))
    timeit("POST /properties/{id}/visit-questions/generate (no LLM)", "NFR-01", 2000,
           lambda: c.post(f"{API}/properties/{props[7].id}/visit-questions/generate"))
    c.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    users, props = seed()
    tok = {k: token_for(u) for k, u in users.items()}
    check_security(users, props, tok)
    check_secrets()
    check_ai(users, props, tok)
    check_performance(users, props, tok)
    (OUT / "nfr-checks.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    (OUT / "nfr-performance.json").write_text(json.dumps(perf, indent=1), encoding="utf-8")
    print(f"\n{sum(r['verdict'] == 'Pass' for r in results)}/{len(results)} checks passed; "
          f"{sum(p['verdict'] == 'Pass' for p in perf)}/{len(perf)} endpoints within the limit")


if __name__ == "__main__":
    main()

"""Scalability check: how response time changes as the number of published listings grows.

Run after run_nfr_checks.py, against the same server and database:
    python scripts/nfr/scale_check.py http://127.0.0.1:8001 ../docs/testing/results/nfr
It adds listings in steps (to 1,000 and 5,000 in total) and times the main endpoints at each step.
"""
from decimal import Decimal
import json
from pathlib import Path
import random
import statistics
import sys
import time

import httpx
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))
from app.core.config import settings  # noqa: E402
from app.db.models import Property, User  # noqa: E402

BASE = sys.argv[1].rstrip("/")
OUT = Path(sys.argv[2])
API = f"{BASE}/api/v1"
LOCALITIES = ["Kudasan", "Raysan", "Sargasan", "Infocity", "Koba", "Randesan", "Vavol", "Sector 21", "PDPU Road", "GIFT City"]
Session = sessionmaker(bind=create_engine(settings.DATABASE_URL))
random.seed(11)


def add_until(total):
    with Session() as db:
        have = db.scalar(select(func.count()).select_from(Property))
        owner = db.scalar(select(User).where(User.email == "lata.owner@example.com"))
        rows = []
        for i in range(have, total):
            loc = LOCALITIES[i % len(LOCALITIES)]
            beds = 1 + i % 4
            rows.append(dict(owner_id=owner.id, title=f"{beds}BHK in {loc} #{i}", description=f"{beds} bedroom flat near {loc}",
                             property_type=random.choice(["apartment", "house", "studio", "pg", "room"]),
                             monthly_rent=Decimal(random.randrange(6000, 45000, 500)), bedrooms=beds, bathrooms=Decimal(1),
                             furnishing_status=random.choice(["furnished", "semi-furnished", "unfurnished"]), locality=loc,
                             city="Gandhinagar", state="Gujarat", status="published"))
        if rows:
            db.execute(Property.__table__.insert(), rows)
            db.commit()
        return db.scalar(select(func.count()).select_from(Property))


def p95(fn, n=30):
    fn()
    t = []
    for _ in range(n):
        s = time.perf_counter()
        r = fn()
        t.append((time.perf_counter() - s) * 1000)
        assert r.status_code == 200, r.text[:200]
    t.sort()
    return round(statistics.median(t), 1), round(t[int(0.95 * n) - 1], 1)


def main():
    c = httpx.Client(timeout=60)
    tok = c.post(f"{API}/login", data={"username": "sara.tenant@example.com", "password": "Nfr-Test-Pass-2026"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    rows = []
    for target in (200, 1000, 5000):
        total = add_until(target)
        for name, fn in [
            ("GET /properties/?limit=100", lambda: c.get(f"{API}/properties/", params={"limit": 100})),
            ("GET /properties/ with filters", lambda: c.get(f"{API}/properties/", params={"city": "gandhi", "property_type": "apartment", "budget_max": 20000, "limit": 100})),
            ("POST /ai-search/query", lambda: c.post(f"{API}/ai-search/query", json={"query": "2 bhk near infocity under 20k"}, headers=h)),
        ]:
            p50, p95v = p95(fn, n=20 if "ai-search" in name else 30)
            rows.append({"listings": total, "endpoint": name, "p50_ms": p50, "p95_ms": p95v})
            print(rows[-1], flush=True)
    (OUT / "nfr-scalability.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

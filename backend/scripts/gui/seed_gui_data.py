"""Seed data for GUI testing: 3 accounts and 12 listings in an empty, migrated database.

    DATABASE_URL=postgresql+psycopg2://rentmatch:rentmatch@localhost:5432/rentmatch_gui python scripts/gui/seed_gui_data.py
"""
from decimal import Decimal
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.db.models import Property, User, UserRole  # noqa: E402

PASSWORD = "GuiTest-Pass-2026"
ACCOUNTS = [
    ("landlord", "Lata", "Shah", "gui.landlord@example.com"),
    ("tenant", "Ravi", "Kumar", "gui.tenant.a@example.com"),
    ("tenant", "Sara", "Mehta", "gui.tenant.b@example.com"),
]
LISTINGS = [
    ("2BHK near Infocity", "apartment", 18000, 2, "furnished", "Infocity"),
    ("Studio near DA-IICT", "studio", 9500, 1, "furnished", "Infocity"),
    ("3BHK family flat in Kudasan", "apartment", 26000, 3, "semi-furnished", "Kudasan"),
    ("PG for students near PDEU", "pg", 7000, 1, "furnished", "Raysan"),
    ("Independent house in Koba", "house", 32000, 4, "unfurnished", "Koba"),
    ("1BHK in Sargasan", "apartment", 11000, 1, "semi-furnished", "Sargasan"),
    ("2BHK with parking in Randesan", "apartment", 16500, 2, "unfurnished", "Randesan"),
    ("Room near GIFT City", "room", 8000, 1, "furnished", "GIFT City"),
    ("3BHK in Sector 21", "apartment", 24000, 3, "furnished", "Sector 21"),
    ("2BHK in Vavol", "apartment", 13500, 2, "semi-furnished", "Vavol"),
    ("Studio in Raysan", "studio", 10500, 1, "unfurnished", "Raysan"),
    ("4BHK villa in Kudasan", "house", 45000, 4, "furnished", "Kudasan"),
]


def main():
    with SessionLocal() as db:
        if db.query(User).count():
            raise SystemExit("Database is not empty.")
        users = {}
        for role, first, last, email in ACCOUNTS:
            u = User(email=email, password_hash=get_password_hash(PASSWORD), first_name=first, last_name=last,
                     phone="9876500000")
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role=role))
            users[email] = u
        owner = users["gui.landlord@example.com"]
        for title, ptype, rent, beds, furn, loc in LISTINGS:
            db.add(Property(owner_id=owner.id, title=title, description=f"{title}. Close to shops and bus stop.",
                            property_type=ptype, monthly_rent=Decimal(rent), bedrooms=beds, bathrooms=Decimal(1),
                            furnishing_status=furn, locality=loc, city="Gandhinagar", state="Gujarat",
                            status="published"))
        db.commit()
    print(f"seeded {len(ACCOUNTS)} accounts and {len(LISTINGS)} listings")


if __name__ == "__main__":
    main()

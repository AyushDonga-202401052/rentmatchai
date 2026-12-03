"""Backfill semantic embeddings for existing properties where embedding IS NULL.

Usage (from backend/):
    python scripts/backfill_embeddings.py
"""
from __future__ import annotations

import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.core.database import SessionLocal
from app.db.models import Amenity, Property, PropertyAmenity
from app.services.embeddings import (
    EMBEDDING_MODEL,
    build_property_embedding_text,
    generate_embedding,
)


def backfill_embeddings() -> int:
    if not settings.GEMINI_API_KEY:
        print("GEMINI_API_KEY is not set in backend/.env. Configure it before running backfill.")
        return 0

    updated = 0
    db = SessionLocal()
    try:
        props = db.query(Property).filter(Property.embedding.is_(None)).all()
        total = len(props)
        if total == 0:
            print("All properties already have embeddings.")
            return 0

        for idx, prop in enumerate(props):
            amenity_names = [
                row[0]
                for row in db.query(Amenity.name)
                .join(PropertyAmenity, PropertyAmenity.amenity_id == Amenity.id)
                .filter(PropertyAmenity.property_id == prop.id)
                .order_by(Amenity.name.asc())
                .all()
            ]
            emb_text = build_property_embedding_text(prop, amenity_names)
            vector = generate_embedding(emb_text)
            if idx < total - 1:
                time.sleep(0.1)
            if vector is None:
                print(f"Skipped property {prop.id} ({prop.title}): embedding generation failed.")
                continue
            prop.embedding = vector
            prop.embedding_model = EMBEDDING_MODEL
            db.commit()
            updated += 1

        print(f"Successfully backfilled embeddings for {updated}/{total} properties.")
        return updated
    finally:
        db.close()


if __name__ == "__main__":
    backfill_embeddings()

from __future__ import annotations

import logging
import math
from typing import Any, Optional, Sequence

import httpx

from app.core.config import settings

logger = logging.getLogger("rentmatch.embeddings")

EMBEDDING_MODEL = "gemini-embedding-001"


def _rent_tier_label(monthly_rent: float) -> str:
    if monthly_rent <= 12000:
        return "affordable budget"
    if monthly_rent <= 22000:
        return "mid-range"
    if monthly_rent <= 35000:
        return "upper mid-range"
    return "premium luxury"


def build_property_embedding_text(prop: Any, amenities: Sequence[str] = ()) -> str:
    """Build a clean, descriptive text representation of a property for semantic embedding."""
    rent = float(getattr(prop, "monthly_rent", 0) or 0)
    bedrooms = getattr(prop, "bedrooms", 1)
    prop_type = getattr(prop, "property_type", "apartment") or "apartment"
    unit_label = "Studio" if prop_type == "studio" else f"{bedrooms} BHK {prop_type}"
    furnishing = getattr(prop, "furnishing_status", None) or "unfurnished"
    locality = getattr(prop, "locality", None)
    city = getattr(prop, "city", None)
    location_str = ", ".join(part for part in (locality, city) if part) or "Gandhinagar"

    parts = [
        f"Title: {getattr(prop, 'title', '')}",
        f"Configuration: {unit_label}, {furnishing}",
        f"Location: {location_str}",
        f"Rent: ₹{int(round(rent))}/month ({_rent_tier_label(rent)})",
    ]

    clean_amenities = [str(a).strip() for a in amenities if str(a).strip()]
    if clean_amenities:
        parts.append(f"Amenities: {', '.join(clean_amenities)}")

    description = (getattr(prop, "description", None) or "").strip()
    if description:
        parts.append(f"Description: {description}")

    return " | ".join(parts)


def generate_embedding(text: str) -> Optional[list[float]]:
    """Generate an embedding vector using Google Gemini Embedding API; returns None on failure or missing key."""
    cleaned = (text or "").strip()
    if not cleaned:
        return None

    api_key = settings.GEMINI_API_KEY
    if not api_key:
        logger.debug("GEMINI_API_KEY is not configured; skipping embedding generation.")
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{EMBEDDING_MODEL}:embedContent"
    )
    headers = {"x-goog-api-key": api_key}
    payload = {
        "model": f"models/{EMBEDDING_MODEL}",
        "content": {"parts": [{"text": cleaned}]},
    }
    try:
        with httpx.Client(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            values = (data.get("embedding") or {}).get("values")
            if isinstance(values, list) and values:
                return [float(v) for v in values]
            logger.warning("Gemini embedding response missing embedding.values")
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Gemini embedding request failed with HTTP status %s; continuing without vector.",
            exc.response.status_code,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Gemini embedding request failed (%s); continuing without vector.",
            type(exc).__name__,
        )
    return None


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute pure-Python cosine similarity clamped to [0.0, 1.0]."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for a, b in zip(vec_a, vec_b):
        fa = float(a)
        fb = float(b)
        dot += fa * fb
        norm_a += fa * fa
        norm_b += fb * fb

    if norm_a <= 0.0 or norm_b <= 0.0:
        return 0.0

    raw = dot / (math.sqrt(norm_a) * math.sqrt(norm_b))
    return max(0.0, min(1.0, raw))

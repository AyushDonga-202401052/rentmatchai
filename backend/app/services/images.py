"""Image validation, resizing, and compressed WebP conversion helpers."""
from __future__ import annotations

import base64
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB raw upload cap
MAX_THUMBNAIL_DIM = 1280
TARGET_WEBP_BYTES = 350 * 1024


def compress_image_to_webp(raw_bytes: bytes) -> tuple[bytes, int, int]:
    """Validate an uploaded image, normalize orientation, resize if large, and encode as compressed WebP."""
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Image exceeds the 15 MB upload size limit.")

    try:
        with Image.open(BytesIO(raw_bytes)) as opened:
            opened.load()
            img = ImageOps.exif_transpose(opened)
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                img = img.convert("RGBA")
            else:
                img = img.convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ValueError("Uploaded file is not a valid supported image.") from exc

    if max(img.size) > MAX_THUMBNAIL_DIM:
        img.thumbnail((MAX_THUMBNAIL_DIM, MAX_THUMBNAIL_DIM), Image.Resampling.LANCZOS)

    for quality in (78, 62, 48):
        buf = BytesIO()
        img.save(buf, format="WEBP", quality=quality, method=6)
        webp_bytes = buf.getvalue()
        if len(webp_bytes) <= TARGET_WEBP_BYTES or quality == 48:
            return webp_bytes, img.width, img.height

    raise ValueError("Could not compress image to WebP.")


def to_webp_data_uri(webp_bytes: bytes) -> str:
    """Encode raw WebP bytes as a base64 data URI suitable for DB storage and direct <img> rendering."""
    encoded = base64.b64encode(webp_bytes).decode("ascii")
    return f"data:image/webp;base64,{encoded}"

"""Secure server-side file storage for uploads (e.g., complaint photos).

Files are saved under the backend's `uploads/` directory and referenced by
relative path in the database. Only safe image types and reasonable sizes accepted.
"""

import base64
import os
import re
import uuid
from typing import Optional

from app.core.config import settings

UPLOADS_ROOT = "uploads"
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB

_MIME_TO_EXT = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
}


def _detect_mime_and_bytes(data_url_or_b64: str) -> tuple:
    """Parse a data URL or raw base64 string. Returns (mime, raw_bytes)."""
    payload = data_url_or_b64.strip()
    mime = "image/jpeg"
    if payload.startswith("data:"):
        header, _, body = payload.partition(",")
        meta = header[5:]
        mime = meta.split(";")[0].strip().lower() or mime
        payload = body
    else:
        body = payload
    try:
        raw = base64.b64decode(body, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image payload.") from exc
    return mime.lower(), raw


def save_base64_image(data: Optional[str], folder: str) -> Optional[str]:
    """Save an image (data URL or base64 string) to uploads/<folder>/.

    Returns the stored relative path, or None for empty input.
    Raises ValueError for invalid or oversized payloads.
    """
    if data is None or not data.strip():
        return None

    mime, raw = _detect_mime_and_bytes(data)
    if mime not in _MIME_TO_EXT:
        raise ValueError(f"Unsupported image type: {mime}. Use PNG, JPEG, WebP or GIF.")
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Image is too large (max 8 MB). Please re-take a smaller photo.")
    if len(raw) == 0:
        raise ValueError("Empty image payload.")

    # Defensive: reject anything that isn't actually an image header
    if not raw[:8].lower().startswith((b"\x89png", b"\xff\xd8\xff", b"riff")):
        raise ValueError("Payload does not look like a supported image file.")

    folder_path = os.path.join(UPLOADS_ROOT, folder)
    os.makedirs(folder_path, exist_ok=True)
    ext = _MIME_TO_EXT[mime]
    filename = f"{uuid.uuid4().hex}.{ext}"
    rel_path = os.path.join(UPLOADS_ROOT, folder, filename)
    with open(rel_path, "wb") as f:
        f.write(raw)
    return rel_path.replace(os.sep, "/")

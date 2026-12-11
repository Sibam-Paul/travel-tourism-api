# apps/catalog/storage.py
import uuid
from io import BytesIO

import httpx
from django.conf import settings
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_FORMATS = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}


def upload_destination_image(uploaded_file) -> str:
    key = settings.SUPABASE_SERVICE_ROLE_KEY.strip()
    if not settings.SUPABASE_URL or not key:
        raise ValidationError(
            {
                "file": "Supabase Storage is not configured on the server. "
                "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, or paste an HTTPS image URL instead."
            }
        )

    if uploaded_file.size > MAX_IMAGE_BYTES:
        raise ValidationError({"file": "Image file size must not exceed 5 MB."})

    raw_bytes = uploaded_file.read()
    try:
        img = Image.open(BytesIO(raw_bytes))
        img.verify()
        fmt = (img.format or "").upper()
    except (UnidentifiedImageError, Exception) as exc:
        raise ValidationError({"file": "Invalid or corrupted image file."}) from exc

    if fmt not in ALLOWED_FORMATS:
        raise ValidationError({"file": "Only JPEG, PNG, and WEBP images are supported."})

    ext, content_type = ALLOWED_FORMATS[fmt]
    object_path = f"destinations/{uuid.uuid4().hex}.{ext}"
    bucket = settings.SUPABASE_STORAGE_BUCKET

    upload_url = f"{settings.SUPABASE_URL}/storage/v1/object/{bucket}/{object_path}"
    headers = {
        "apikey": key,
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"

    try:
        response = httpx.post(upload_url, content=raw_bytes, headers=headers, timeout=20.0)
    except httpx.RequestError as exc:
        raise ValidationError({"file": "Failed to connect to Supabase Storage."}) from exc

    if response.status_code not in (200, 201):
        raise ValidationError(
            {"file": f"Storage upload failed ({response.status_code}): {response.text}"}
        )

    return f"{settings.SUPABASE_URL}/storage/v1/object/public/{bucket}/{object_path}"
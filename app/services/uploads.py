import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile

MEDIA_ROOT = Path("media")
MAX_IMAGE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


async def save_image(upload: UploadFile, directory: str) -> str:
    extension = ALLOWED_IMAGE_TYPES.get(upload.content_type or "")
    if extension is None or Path(upload.filename or "").suffix.lower() != extension:
        raise HTTPException(415, "Only JPEG, PNG, and WebP images are supported")
    content = await upload.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image exceeds the 5 MB limit")
    relative_path = f"{directory}/{secrets.token_urlsafe(16)}{extension}"
    destination = MEDIA_ROOT / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return relative_path
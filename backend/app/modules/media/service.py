"""Business logic of the `media` module.

This is the module's public interface: other modules may import from here
(and from events.py), never from models, repositories or api.

Files never pass through the API: it signs an upload policy (S3 presigned POST) and the
browser sends the file straight to storage, which enforces the content type and the size
limit written into the signed policy. Storage is any S3: MinIO from compose (free,
self-hosted) by default, Cloudflare R2 or AWS S3 later by changing S3_* settings only.
"""

import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

import boto3
from botocore.config import Config

from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.media.schemas import UploadIn, UploadOut

MODULE = "media"
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}

logger = logging.getLogger("app.modules.media")


@lru_cache
def _client() -> Any:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def public_url(key: str) -> str:
    settings = get_settings()
    return f"{settings.s3_public_url.rstrip('/')}/{settings.s3_bucket}/{key}"


def create_upload(user_id: uuid.UUID, data: UploadIn) -> UploadOut:
    settings = get_settings()
    if not (settings.s3_access_key and settings.s3_secret_key):
        raise AppError(MODULE, "STORAGE_NOT_CONFIGURED", "File storage is not configured", 503)
    if data.size > settings.media_max_bytes:
        raise AppError(
            MODULE,
            "FILE_TOO_LARGE",
            f"Files up to {settings.media_max_bytes // (1024 * 1024)} MB are accepted",
            413,
        )
    now = datetime.now(UTC)
    key = f"{data.purpose}/{now:%Y/%m}/{uuid.uuid4().hex}.{EXTENSIONS[data.content_type]}"
    post = _client().generate_presigned_post(
        Bucket=settings.s3_bucket,
        Key=key,
        Fields={"Content-Type": data.content_type},
        Conditions=[
            {"Content-Type": data.content_type},
            ["content-length-range", 1, settings.media_max_bytes],
        ],
        ExpiresIn=settings.media_upload_ttl_seconds,
    )
    logger.info(
        "upload signed",
        extra={"extra_fields": {"user_id": str(user_id), "key": key, "size": str(data.size)}},
    )
    return UploadOut(
        # The signature covers the policy, not the address: browsers use the public one.
        url=f"{settings.s3_public_url.rstrip('/')}/{settings.s3_bucket}",
        fields={k: str(v) for k, v in post["fields"].items()},
        key=key,
        public_url=public_url(key),
        expires_in=settings.media_upload_ttl_seconds,
        max_bytes=settings.media_max_bytes,
    )

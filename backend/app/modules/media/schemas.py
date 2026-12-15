"""Request and response bodies of the `media` API."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

ContentType = Literal["image/jpeg", "image/png", "image/webp"]
Purpose = Literal["product", "review", "store"]


class UploadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Purpose
    content_type: ContentType
    size: Annotated[int, Field(gt=0, description="file size in bytes")]


class UploadOut(BaseModel):
    """Send the file with ``multipart/form-data`` POST to ``url``: every entry of ``fields``
    first, then the file itself as the field ``file``. Storage checks the type and size
    itself. Afterwards use ``public_url`` (product image, review photo, store logo)."""

    url: str
    fields: dict[str, str]
    key: str
    public_url: str
    expires_in: int
    max_bytes: int

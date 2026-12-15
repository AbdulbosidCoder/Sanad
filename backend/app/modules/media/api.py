"""HTTP endpoints of the `media` module. Business logic lives in service.py."""

from fastapi import Depends

from app.core.auth import Principal, get_principal
from app.core.modules import module_router
from app.core.ratelimit import rate_limit
from app.modules.media import service
from app.modules.media.schemas import UploadIn, UploadOut

router = module_router("media")


@router.post("/media/uploads", dependencies=[Depends(rate_limit("media.upload", 100, 3600))])
async def create_upload(data: UploadIn, principal: Principal = Depends(get_principal)) -> UploadOut:
    """Signs a direct upload of one image (JPEG, PNG or WebP) to storage. Any signed-in
    user: sellers for products and store logos, buyers for review photos."""
    return service.create_upload(principal.user_id, data)

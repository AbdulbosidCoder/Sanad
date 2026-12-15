"""Self-description of the `media` module (see app/core/modules.py)."""

from app.core.modules import ModuleInfo
from app.modules.media.api import router

MODULE = ModuleInfo(
    name="media",
    summary="Фото в S3 (MinIO): подписанная загрузка из браузера, проверка типа и размера.",
    router=router,
    depends_on=(),
    emits=(),
    listens_to=(),
    tables=(),
)

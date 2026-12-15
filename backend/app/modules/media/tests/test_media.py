import pytest

from app.core.config import get_settings
from app.modules.media import service
from tests.factories import API, user_with_role

pytestmark = pytest.mark.usefixtures("database")


@pytest.fixture
def storage():
    settings = get_settings()
    settings.s3_access_key, settings.s3_secret_key = "test-key", "test-secret"
    settings.s3_public_url = "https://shop.example/media"
    service._client.cache_clear()
    yield settings
    settings.s3_access_key = settings.s3_secret_key = ""
    service._client.cache_clear()


async def test_signed_upload_limits_type_and_size(client, storage):
    user, _ = await user_with_role(client)
    r = await client.post(
        f"{API}/media/uploads",
        json={"purpose": "product", "content_type": "image/webp", "size": 200_000},
        headers=user.auth,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["url"] == "https://shop.example/media/sanad-media"
    assert body["key"].startswith("product/") and body["key"].endswith(".webp")
    assert body["public_url"] == f"https://shop.example/media/sanad-media/{body['key']}"
    assert body["fields"]["Content-Type"] == "image/webp"
    assert {"policy", "x-amz-signature"} <= set(body["fields"])


async def test_upload_rules(client, storage):
    user, _ = await user_with_role(client)
    too_big = {"purpose": "review", "content_type": "image/png", "size": 50 * 1024 * 1024}
    r = await client.post(f"{API}/media/uploads", json=too_big, headers=user.auth)
    assert r.json()["code"] == "MEDIA.FILE_TOO_LARGE"
    svg = {"purpose": "review", "content_type": "image/svg+xml", "size": 10}
    r = await client.post(f"{API}/media/uploads", json=svg, headers=user.auth)
    assert r.status_code == 422
    ok = {"purpose": "review", "content_type": "image/png", "size": 10}
    assert (await client.post(f"{API}/media/uploads", json=ok)).status_code == 401


async def test_storage_not_configured(client):
    user, _ = await user_with_role(client)
    r = await client.post(
        f"{API}/media/uploads",
        json={"purpose": "store", "content_type": "image/jpeg", "size": 10},
        headers=user.auth,
    )
    assert r.status_code == 503
    assert r.json()["code"] == "MEDIA.STORAGE_NOT_CONFIGURED"

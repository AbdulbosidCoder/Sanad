import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.modules.identity.code_senders import ConsoleSender
from app.modules.identity.tests.helpers import API, PASSWORD, login, unique_phone

pytestmark = pytest.mark.usefixtures("database")


async def _start(client, phone):
    return await client.post(f"{API}/auth/phone/start", json={"phone": phone})


async def _verify(client, phone, code, **extra):
    return await client.post(
        f"{API}/auth/phone/verify", json={"phone": phone, "code": code, **extra}
    )


async def _age_codes(phone, seconds):
    """Moves this phone's codes into the past (resend pause, expiry)."""
    async with get_sessionmaker()() as db:
        await db.execute(
            text(
                "UPDATE phone_codes SET created_at = created_at - make_interval(secs => :s),"
                " expires_at = expires_at - make_interval(secs => :s) WHERE phone = :p"
            ),
            {"s": seconds, "p": phone},
        )
        await db.commit()


async def test_new_phone_gets_an_account_and_signs_in(client):
    phone = unique_phone()
    r = await _start(client, phone)
    assert r.status_code == 200, r.text
    assert r.json()["sent_via"] == "console"
    code = ConsoleSender.last_codes[phone]
    assert len(code) == 6

    r = await _verify(client, phone, code, full_name="Ali", locale="ru")
    assert r.status_code == 200, r.text
    assert r.json()["new_user"] is True
    me = (
        await client.get(
            f"{API}/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}
        )
    ).json()
    assert me["phone"] == phone
    assert me["phone_verified"] is True
    assert me["full_name"] == "Ali"
    assert "customer" in me["roles"]

    # The code works once; the next sign-in finds the same account.
    assert (await _verify(client, phone, code)).json()["code"] == "IDENTITY.CODE_EXPIRED"
    await _age_codes(phone, 120)
    await _start(client, phone)
    again = await _verify(client, phone, ConsoleSender.last_codes[phone])
    assert again.status_code == 200
    assert again.json()["new_user"] is False


async def test_wrong_codes_are_limited(client):
    phone = unique_phone()
    await _start(client, phone)
    right = ConsoleSender.last_codes[phone]
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        assert (await _verify(client, phone, wrong)).json()["code"] == "IDENTITY.WRONG_CODE"
    r = await _verify(client, phone, right)
    assert r.status_code == 429
    assert r.json()["code"] == "IDENTITY.TOO_MANY_ATTEMPTS"


async def test_resend_pause_and_expiry(client):
    phone = unique_phone()
    await _start(client, phone)
    r = await _start(client, phone)
    assert r.status_code == 429
    assert r.json()["code"] == "IDENTITY.CODE_RESEND_TOO_SOON"
    assert int(r.headers["Retry-After"]) > 0

    code = ConsoleSender.last_codes[phone]
    await _age_codes(phone, 3600)
    assert (await _verify(client, phone, code)).json()["code"] == "IDENTITY.CODE_EXPIRED"


async def test_phone_owner_takes_over_an_unverified_registration(client):
    """Someone registered this phone with a password but never proved it was theirs:
    after the owner signs in by code, that password and its sessions stop working."""
    phone = unique_phone()
    r = await client.post(f"{API}/auth/register", json={"phone": phone, "password": PASSWORD})
    assert r.status_code == 201
    squatter = r.json()["access_token"]

    await _start(client, phone)
    r = await _verify(client, phone, ConsoleSender.last_codes[phone])
    assert r.status_code == 200
    assert r.json()["new_user"] is False

    assert (await login(client, phone)).status_code == 401
    r = await client.get(f"{API}/me", headers={"Authorization": f"Bearer {squatter}"})
    assert r.status_code == 401


async def test_bad_input(client):
    assert (await _start(client, "12345")).status_code == 422
    assert (await _verify(client, unique_phone(), "12ab56")).status_code == 422
    r = await _verify(client, unique_phone(), "123456")
    assert r.json()["code"] == "IDENTITY.CODE_EXPIRED"


async def test_codes_per_hour_are_limited(client):
    phone = unique_phone()
    for _ in range(5):
        assert (await _start(client, phone)).status_code == 200
        await _age_codes(phone, 61)
    # aged codes moved back 5*61 s: still inside the hour
    r = await _start(client, phone)
    assert r.json()["code"] == "IDENTITY.TOO_MANY_CODES"

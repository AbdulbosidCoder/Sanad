"""Delivery of one-time sign-in codes to a phone.

``telegram``: Telegram Gateway API (https://core.telegram.org/gateway/api). Telegram
itself delivers the code from its "Verification Codes" account to the Telegram app of the
user with that phone number, the same service other big apps use. No own bot is needed;
the user must have a Telegram account on that number.

``console``: dev/test only, the code is written to the log (and kept in memory for tests).

The code is generated here, by us, and passed to the gateway, so checking it does not
depend on the provider. Adding SMS later = one more class + an entry in ``get_sender()``.
"""

import contextlib
import logging
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger("app.modules.identity")


class CodeNotSent(Exception):
    """The provider refused. ``reason`` is safe to show: ``no_telegram`` or ``unavailable``."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


@dataclass(frozen=True)
class SentCode:
    request_id: str | None


class CodeSender(Protocol):
    code: str

    async def send(self, phone: str, code: str, ttl_seconds: int) -> SentCode: ...

    async def confirmed(self, request_id: str | None, code: str) -> None:
        """Tells the provider the user entered the right code (conversion statistics)."""


class ConsoleSender:
    code = "console"
    last_codes: dict[str, str] = {}  # noqa: RUF012 - tests read the code from here

    async def send(self, phone: str, code: str, ttl_seconds: int) -> SentCode:
        self.last_codes[phone] = code
        logger.info("sign-in code for %s: %s (console sender, dev only)", phone, code)
        return SentCode(None)

    async def confirmed(self, request_id: str | None, code: str) -> None:
        return None


# Gateway errors that mean "this number cannot get a code through Telegram".
_NO_TELEGRAM = ("PHONE_NUMBER_NOT_FOUND", "PHONE_NUMBER_INVALID", "PHONE_NUMBER_BANNED")


class TelegramGatewaySender:
    code = "telegram"
    TIMEOUT_S = 10

    async def _call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        settings = get_settings()
        try:
            async with httpx.AsyncClient(timeout=self.TIMEOUT_S) as client:
                r = await client.post(
                    f"{settings.telegram_gateway_url}/{method}",
                    json=payload,
                    headers={"Authorization": f"Bearer {settings.telegram_gateway_token}"},
                )
            body: dict[str, Any] = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("telegram gateway %s failed: %s", method, exc)
            raise CodeNotSent("unavailable", str(exc)) from exc
        if not body.get("ok"):
            error = str(body.get("error", "UNKNOWN"))
            logger.warning("telegram gateway %s refused: %s", method, error)
            reason = "no_telegram" if error.startswith(_NO_TELEGRAM) else "unavailable"
            raise CodeNotSent(reason, error)
        result: dict[str, Any] = body.get("result") or {}
        return result

    async def send(self, phone: str, code: str, ttl_seconds: int) -> SentCode:
        # checkSendAbility first: a number without Telegram fails here, and the paid
        # request it opens is reused by sendVerificationMessage (charged once).
        ability = await self._call("checkSendAbility", {"phone_number": phone})
        request_id = ability.get("request_id")
        status = await self._call(
            "sendVerificationMessage",
            {
                "phone_number": phone,
                "request_id": request_id,
                "code": code,
                "ttl": max(30, min(3600, ttl_seconds)),
            },
        )
        return SentCode(str(status.get("request_id") or request_id or "") or None)

    async def confirmed(self, request_id: str | None, code: str) -> None:
        if not request_id:
            return
        # Statistics only: the sign-in has already succeeded.
        with contextlib.suppress(CodeNotSent):
            await self._call("checkVerificationStatus", {"request_id": request_id, "code": code})


def get_sender() -> CodeSender:
    if get_settings().phone_otp_sender == "telegram":
        return TelegramGatewaySender()
    return ConsoleSender()

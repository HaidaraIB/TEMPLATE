"""Optional MTProto client (Telethon) for things the Bot API can't do.

Enabled only when API_ID and API_HASH are set; install with `pip install .[mtproto]`.
Usage inside a handler:  `client = mtproto.get_client()`
"""

import logging
from typing import TYPE_CHECKING

from bot.config import Settings

if TYPE_CHECKING:
    from telethon import TelegramClient

log = logging.getLogger(__name__)
_client: "TelegramClient | None" = None


async def start(settings: Settings) -> None:
    global _client
    if not settings.mtproto_enabled:
        return
    from telethon import TelegramClient  # optional dependency

    client = TelegramClient(str(settings.data_dir / "mtproto"), settings.api_id, settings.api_hash)
    await client.start(bot_token=settings.bot_token)
    _client = client
    log.info("MTProto client started")


async def stop() -> None:
    global _client
    if _client is not None:
        await _client.disconnect()
        _client = None


def get_client() -> "TelegramClient":
    if _client is None:
        raise RuntimeError("MTProto client is not running: set API_ID and API_HASH")
    return _client

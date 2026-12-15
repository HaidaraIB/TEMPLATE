import logging
from collections.abc import Iterable
from dataclasses import dataclass

from telegram import Bot
from telegram.error import TelegramError

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BroadcastResult:
    sent: int
    failed: int


async def send_copies(
    bot: Bot, from_chat_id: int, message_id: int, recipients: Iterable[int]
) -> BroadcastResult:
    """Copy one message to every recipient. Works for any message type.

    Flood limits (RetryAfter) are handled by the application's AIORateLimiter;
    users who blocked the bot or deleted their account count as failed.
    """
    sent = failed = 0
    for chat_id in recipients:
        try:
            await bot.copy_message(chat_id, from_chat_id, message_id)
            sent += 1
        except TelegramError as exc:
            failed += 1
            log.debug("Broadcast to %s failed: %s", chat_id, exc)
    return BroadcastResult(sent=sent, failed=failed)

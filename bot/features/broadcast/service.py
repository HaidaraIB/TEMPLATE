import logging
from collections.abc import Iterable
from dataclasses import dataclass, field

from telegram import Bot
from telegram.error import Forbidden, TelegramError

from bot.core.db import session_scope
from bot.repositories import UserRepository

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BroadcastResult:
    sent: int
    failed: int
    blocked: list[int] = field(default_factory=list)  # subset of failed: bot blocked/deleted


async def send_copies(
    bot: Bot, from_chat_id: int, message_id: int, recipients: Iterable[int]
) -> BroadcastResult:
    """Copy one message to every recipient. Works for any message type.

    Flood limits (RetryAfter) are handled by the application's AIORateLimiter.
    """
    sent = failed = 0
    blocked: list[int] = []
    for chat_id in recipients:
        try:
            await bot.copy_message(chat_id, from_chat_id, message_id)
            sent += 1
        except Forbidden:
            failed += 1
            blocked.append(chat_id)
        except TelegramError as exc:
            failed += 1
            log.debug("Broadcast to %s failed: %s", chat_id, exc)
    return BroadcastResult(sent=sent, failed=failed, blocked=blocked)


async def broadcast(
    bot: Bot, from_chat_id: int, message_id: int, recipients: Iterable[int]
) -> BroadcastResult:
    """Send, then remember who blocked the bot so stats and future broadcasts skip them."""
    result = await send_copies(bot, from_chat_id, message_id, recipients)
    async with session_scope() as session:
        await UserRepository(session).mark_blocked(result.blocked)
    return result

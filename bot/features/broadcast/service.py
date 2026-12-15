"""Durable broadcasts: a DB queue (one row per recipient) worked off by a repeating job.

Every delivery is committed individually, so a restart resumes exactly where it stopped
(no duplicates, nothing lost). Cancelling flips the status; the worker stops at the next batch.
"""

import logging
from collections.abc import Iterable
from time import monotonic

from sqlalchemy.ext.asyncio import AsyncSession
from telegram import Bot
from telegram.error import Forbidden, TelegramError

from bot.config import get_settings
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.i18n import t
from bot.features.broadcast.keyboards import progress_markup
from bot.models import Broadcast, BroadcastStatus, DeliveryStatus, Language
from bot.models.base import utcnow
from bot.repositories import BroadcastProgress, BroadcastRepository, UserRepository

log = logging.getLogger(__name__)

TICK_SECONDS = 5  # how often the queue job runs
TICK_BUDGET = 4.0  # seconds of sending per run, so runs don't overlap
BATCH_SIZE = 25  # recipients fetched per query; cancellation is checked per batch


async def deliver(bot: Bot, broadcast: Broadcast, chat_id: int) -> DeliveryStatus:
    """Copy the message to one chat. Flood limits are handled by AIORateLimiter."""
    try:
        await bot.copy_message(chat_id, broadcast.from_chat_id, broadcast.message_id)
    except Forbidden:
        return DeliveryStatus.BLOCKED
    except TelegramError as exc:
        log.debug("Broadcast %s to %s failed: %s", broadcast.id, chat_id, exc)
        return DeliveryStatus.FAILED
    return DeliveryStatus.SENT


async def enqueue(
    bot: Bot,
    *,
    lang: Language,
    created_by: int,
    report_chat_id: int,
    from_chat_id: int,
    message_id: int,
    recipients: Iterable[int],
) -> int:
    """Queue a broadcast and post its live progress message. Returns the broadcast id."""
    async with session_scope() as session:
        repo = BroadcastRepository(session)
        broadcast = await repo.create(
            created_by=created_by,
            from_chat_id=from_chat_id,
            message_id=message_id,
            report_chat_id=report_chat_id,
            recipients=recipients,
        )
        progress = await repo.progress(broadcast.id)
        message = await bot.send_message(
            report_chat_id,
            render(lang, broadcast, progress),
            reply_markup=progress_markup(lang, broadcast.id),
        )
        broadcast.progress_message_id = message.message_id
        return broadcast.id


async def process_queue(
    bot: Bot, *, budget: float = TICK_BUDGET, max_messages: int | None = None
) -> None:
    """Send as much as fits in `budget` seconds (or `max_messages`, used by tests)."""
    deadline, handled = monotonic() + budget, 0

    def out_of_budget() -> bool:
        return monotonic() >= deadline or (max_messages is not None and handled >= max_messages)

    async with session_scope() as session:
        broadcast_ids = [b.id for b in await BroadcastRepository(session).running()]

    for broadcast_id in broadcast_ids:
        while True:
            async with session_scope() as session:
                repo = BroadcastRepository(session)
                broadcast = await repo.get(broadcast_id)
                if broadcast is None or broadcast.status != BroadcastStatus.RUNNING:
                    break  # cancelled meanwhile
                batch = await repo.next_pending(broadcast_id, BATCH_SIZE)
            if not batch:
                await _complete(bot, broadcast_id)
                break

            for chat_id in batch:
                if monotonic() >= deadline or (
                    max_messages is not None and handled >= max_messages
                ):
                    await refresh_progress(bot, broadcast_id)
                    return
                status = await deliver(bot, broadcast, chat_id)
                async with session_scope() as session:
                    await BroadcastRepository(session).set_delivery(broadcast_id, chat_id, status)
                    if status == DeliveryStatus.BLOCKED:
                        await UserRepository(session).mark_blocked([chat_id])
                handled += 1
            await refresh_progress(bot, broadcast_id)


async def cancel(bot: Bot, broadcast_id: int) -> bool:
    """Returns False if the broadcast had already finished."""
    async with session_scope() as session:
        repo = BroadcastRepository(session)
        broadcast = await repo.get(broadcast_id)
        if broadcast is None or broadcast.status != BroadcastStatus.RUNNING:
            return False
        repo.finish(broadcast, BroadcastStatus.CANCELLED, utcnow())
    await refresh_progress(bot, broadcast_id)
    return True


async def refresh_progress(bot: Bot, broadcast_id: int) -> None:
    """Re-render the progress message (Cancel button only while running)."""
    async with session_scope() as session:
        broadcast = await BroadcastRepository(session).get(broadcast_id)
        if broadcast is None or broadcast.progress_message_id is None:
            return
        progress = await BroadcastRepository(session).progress(broadcast_id)
        lang = await _creator_lang(session, broadcast)
    running = broadcast.status == BroadcastStatus.RUNNING
    try:
        await bot.edit_message_text(
            render(lang, broadcast, progress),
            chat_id=broadcast.report_chat_id,
            message_id=broadcast.progress_message_id,
            reply_markup=progress_markup(lang, broadcast_id) if running else None,
        )
    except TelegramError as exc:  # "message is not modified", message deleted, ...
        log.debug("Progress update for broadcast %s skipped: %s", broadcast_id, exc)


def render(lang: Language, broadcast: Broadcast, p: BroadcastProgress) -> str:
    key = {
        BroadcastStatus.RUNNING: "broadcast.progress",
        BroadcastStatus.DONE: "broadcast.finished",
        BroadcastStatus.CANCELLED: "broadcast.cancelled",
    }[broadcast.status]
    return t(
        lang,
        key,
        id=broadcast.id,
        done=p.done,
        total=p.total,
        sent=p.sent,
        failed=p.failed + p.blocked,
        blocked=p.blocked,
    )


async def _complete(bot: Bot, broadcast_id: int) -> None:
    async with session_scope() as session:
        repo = BroadcastRepository(session)
        broadcast = await repo.get(broadcast_id)
        if broadcast is None:
            return
        repo.finish(broadcast, BroadcastStatus.DONE, utcnow())
        progress = await repo.progress(broadcast_id)
        lang = await _creator_lang(session, broadcast)
    await refresh_progress(bot, broadcast_id)
    # A new message (edits don't notify) so the admin learns it's done.
    await bot.send_message(broadcast.report_chat_id, render(lang, broadcast, progress))


async def _creator_lang(session: AsyncSession, broadcast: Broadcast) -> Language:
    user = await UserRepository(session).get(broadcast.created_by)
    return user.lang if user else get_settings().default_language


async def queue_job(context: BotContext) -> None:
    """Repeating job callback (scheduled by the feature's `setup`)."""
    await process_queue(context.bot)

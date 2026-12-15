"""Maintenance mode: while on, only admins can use the bot.

The flag lives in `bot_data` (persisted with the rest of the bot state) and is enforced by
`core.middleware`; the owner toggles it from the admin panel (features/maintenance).
"""

from typing import Any

from cachetools import TTLCache
from telegram import Update
from telegram.constants import ChatType
from telegram.ext import Application

from bot.core.context import BotContext

KEY = "maintenance.enabled"
_notified: TTLCache[int, bool] = TTLCache(100_000, ttl=60)  # one notice per user per minute


def is_enabled(bot_data: dict[Any, Any]) -> bool:
    return bool(bot_data.get(KEY))


async def set_enabled(app: Application[Any, Any, Any, Any, Any, Any], enabled: bool) -> None:
    app.bot_data[KEY] = enabled
    await app.update_persistence()  # survive a crash right after toggling


async def notify(update: Update, context: BotContext) -> None:
    """Tell a blocked user why nothing happens, without spamming them."""
    text = context.t("maintenance.message")
    if update.callback_query:
        await update.callback_query.answer(text, show_alert=True)
        return
    user, chat = update.effective_user, update.effective_chat
    if user is None or chat is None or chat.type != ChatType.PRIVATE or user.id in _notified:
        return
    _notified[user.id] = True
    if update.effective_message:
        await update.effective_message.reply_text(text)

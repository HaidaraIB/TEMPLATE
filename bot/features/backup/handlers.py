from typing import Any

from telegram import Update
from telegram.ext import Application, CallbackQueryHandler

from bot.config import get_settings
from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.features.backup.callbacks import CB
from bot.features.backup.service import daily_backup, send_backup


@guard(owner=True)  # a backup contains every user's data
async def backup_now(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None and update.effective_chat is not None
    await update.callback_query.answer(context.t("backup.creating"))
    await send_backup(context.bot, update.effective_chat.id, context.lang)


def schedule_daily_backup(app: Application[Any, Any, Any, Any, Any, Any]) -> None:
    settings = get_settings()
    if settings.backup_enabled and app.job_queue is not None:
        # In-memory job store on purpose: it's re-scheduled on every start.
        app.job_queue.run_daily(daily_backup, time=settings.backup_time, name="backup.daily")


handlers = [CallbackQueryHandler(backup_now, pattern(CB.NOW))]

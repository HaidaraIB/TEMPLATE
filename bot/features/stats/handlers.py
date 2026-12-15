from dataclasses import asdict

from telegram import Update
from telegram.ext import CallbackQueryHandler

from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.features.stats.callbacks import CB
from bot.features.stats.keyboards import stats_markup
from bot.models import Permission
from bot.models.base import utcnow
from bot.repositories import UserRepository


@guard(permission=Permission.VIEW_STATS)
async def show_stats(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None
    now = utcnow()
    async with session_scope() as session:
        stats = await UserRepository(session).stats(now)
    await update.callback_query.answer()
    # The timestamp makes every refresh a real edit (Telegram rejects identical edits).
    await update.callback_query.edit_message_text(
        context.t("stats.text", **asdict(stats), updated=f"{now:%Y-%m-%d %H:%M:%S}"),
        reply_markup=stats_markup(context),
    )


handlers = [CallbackQueryHandler(show_stats, pattern(CB.MENU))]

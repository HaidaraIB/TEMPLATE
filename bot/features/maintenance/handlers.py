from telegram import Update
from telegram.ext import CallbackQueryHandler

from bot.core import maintenance
from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.features.maintenance.callbacks import CB
from bot.features.maintenance.keyboards import maintenance_markup


@guard(owner=True)
async def show_maintenance(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None
    if query.data == CB.TOGGLE:
        await maintenance.set_enabled(
            context.application, not maintenance.is_enabled(context.bot_data)
        )
    enabled = maintenance.is_enabled(context.bot_data)
    await query.answer()
    await query.edit_message_text(
        context.t(
            "maintenance.title",
            status=context.t("maintenance.status_on" if enabled else "maintenance.status_off"),
        ),
        reply_markup=maintenance_markup(context, enabled),
    )


handlers = [CallbackQueryHandler(show_maintenance, pattern(CB.MENU, CB.TOGGLE))]

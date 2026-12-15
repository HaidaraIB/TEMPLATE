from telegram import Update
from telegram.ext import CallbackQueryHandler

from bot.core.callbacks import arg_pattern, get_arg, pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.features.user_settings.callbacks import CB
from bot.features.user_settings.keyboards import languages_markup, settings_markup
from bot.models import Language
from bot.repositories import UserRepository


@guard()
async def show_settings(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("settings.title"), reply_markup=settings_markup(context)
    )


@guard()
async def show_languages(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("settings.choose_language"), reply_markup=languages_markup(context)
    )


@guard()
async def set_language(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None and context.db_user is not None
    lang = Language(get_arg(query.data))
    if lang == context.lang:
        await query.answer()  # nothing changes; editing would raise "message is not modified"
        return

    async with session_scope() as session:
        user = await UserRepository(session).get(context.db_user.user_id)
        assert user is not None
        user.lang = lang
    context.db_user = user

    await query.answer(context.t("settings.language_changed"), show_alert=True)
    await query.edit_message_text(
        context.t("settings.choose_language"), reply_markup=languages_markup(context)
    )


handlers = [
    CallbackQueryHandler(show_settings, pattern(CB.MENU)),
    CallbackQueryHandler(show_languages, pattern(CB.LANGUAGE)),
    CallbackQueryHandler(set_language, arg_pattern(CB.SET_LANGUAGE)),
]

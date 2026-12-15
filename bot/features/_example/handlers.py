"""Example feature: a menu screen and a one-step conversation.

Copy this folder, rename it, rename the `example.*` locale keys, add the feature to
`FEATURES` in `bot/app.py`. Delete what you don't need.
"""

from enum import IntEnum, auto
from html import escape

from telegram import Update
from telegram.ext import CallbackQueryHandler, ConversationHandler, MessageHandler, filters

from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.core.keyboards import Home, menu
from bot.core.menu import user_home_markup
from bot.features._example.callbacks import CB
from bot.features._example.keyboards import example_menu_markup
from bot.features.home import fallbacks


class State(IntEnum):
    TEXT = auto()


@guard()  # `@guard(permission=Permission.X)` for admin features
async def show_menu(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("example.title"), reply_markup=example_menu_markup(context)
    )
    return ConversationHandler.END


@guard()
async def ask_text(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("example.ask"), reply_markup=menu(context, back=CB.MENU, home=Home.USER)
    )
    return State.TEXT


@guard()
async def receive_text(update: Update, context: BotContext) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    # Real features: open `session_scope()` and call a repository / service here.
    await message.reply_text(
        context.t("example.done", text=escape(message.text)),
        reply_markup=user_home_markup(context),
    )
    return ConversationHandler.END


menu_handler = CallbackQueryHandler(show_menu, pattern(CB.MENU))

handlers = [
    ConversationHandler(
        entry_points=[CallbackQueryHandler(ask_text, pattern(CB.ASK))],
        states={State.TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_text)]},
        fallbacks=[menu_handler, *fallbacks()],
        name="example",
        persistent=True,
    ),
    menu_handler,
]

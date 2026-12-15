from datetime import timedelta
from typing import Any

from telegram import BotCommand, BotCommandScopeChat, ReplyKeyboardRemove, Update
from telegram.ext import (
    BaseHandler,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    TypeHandler,
)

from bot.core.callbacks import CommonCB, pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.core.menu import admin_home_markup, user_home_markup
from bot.features.id_finder.keyboards import ids_reply_markup

CONVERSATION_TIMEOUT = timedelta(minutes=10)


async def set_chat_commands(update: Update, context: BotContext) -> None:
    commands = [BotCommand("start", context.t("cmd.start"))]
    if context.is_admin:
        commands.append(BotCommand("admin", context.t("cmd.admin")))
    assert update.effective_chat is not None
    await context.bot.set_my_commands(commands, scope=BotCommandScopeChat(update.effective_chat.id))


@guard()
async def start(update: Update, context: BotContext) -> int:
    assert update.effective_message is not None
    await set_chat_commands(update, context)
    await update.effective_message.reply_text(
        context.t("home.user_welcome"), reply_markup=user_home_markup(context)
    )
    return ConversationHandler.END


@guard(admin=True)
async def admin(update: Update, context: BotContext) -> int:
    assert update.effective_message is not None
    await set_chat_commands(update, context)
    await update.effective_message.reply_text(
        context.t("home.admin_welcome"), reply_markup=ids_reply_markup(context)
    )
    await update.effective_message.reply_text(
        context.t("home.currently_admin"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


@guard()
async def user_home(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("common.home"), reply_markup=user_home_markup(context)
    )
    return ConversationHandler.END


@guard(admin=True)
async def admin_home(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("common.home"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


start_handler = CommandHandler("start", start)
admin_handler = CommandHandler("admin", admin)
user_home_handler = CallbackQueryHandler(user_home, pattern(CommonCB.USER_HOME))
admin_home_handler = CallbackQueryHandler(admin_home, pattern(CommonCB.ADMIN_HOME))


def fallbacks() -> list[BaseHandler[Any, Any, Any]]:
    """Exits every conversation: /start, /admin and the "home" buttons."""
    return [start_handler, admin_handler, user_home_handler, admin_home_handler]


async def session_expired(update: Update, context: BotContext) -> None:
    if update.effective_chat is not None:
        await context.bot.send_message(
            update.effective_chat.id,
            context.t("common.session_expired"),
            reply_markup=ReplyKeyboardRemove(),  # drop any user/chat picker keyboard
        )


def conversation(
    name: str,
    *,
    entry_points: list[BaseHandler[Any, Any, Any]],
    states: dict[object, list[BaseHandler[Any, Any, Any]]],
    extra_fallbacks: list[BaseHandler[Any, Any, Any]] | None = None,
) -> ConversationHandler[Any]:
    """The only way features build conversations, so they all behave the same:
    persistent across restarts, exit via /start, /admin or Home, expire when idle.
    """
    return ConversationHandler(
        entry_points=entry_points,
        states={
            **states,
            ConversationHandler.TIMEOUT: [TypeHandler(Update, session_expired)],
        },
        fallbacks=[*(extra_fallbacks or []), *fallbacks()],
        name=name,
        persistent=True,
        conversation_timeout=CONVERSATION_TIMEOUT,
    )


handlers = fallbacks()

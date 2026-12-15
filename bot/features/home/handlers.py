from typing import Any

from telegram import BotCommand, BotCommandScopeChat, Update
from telegram.ext import BaseHandler, CallbackQueryHandler, CommandHandler, ConversationHandler

from bot.core.callbacks import CommonCB, pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.core.menu import admin_home_markup, user_home_markup
from bot.features.id_finder.keyboards import ids_reply_markup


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


handlers = fallbacks()

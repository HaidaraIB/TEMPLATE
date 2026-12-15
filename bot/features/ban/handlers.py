"""Ban / unban a user. Banned users are ignored by `core.middleware`."""

from enum import IntEnum, auto

from telegram import ReplyKeyboardRemove, Update
from telegram.error import TelegramError
from telegram.ext import CallbackQueryHandler, ConversationHandler, MessageHandler

from bot.config import get_settings
from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.formatting import user_card
from bot.core.guards import guard
from bot.core.input import USER_ID_INPUT, shared_or_typed_user_id
from bot.core.keyboards import RequestId, pick_user_keyboard
from bot.core.menu import admin_home_markup
from bot.features.ban.callbacks import CB
from bot.features.ban.keyboards import confirm_markup
from bot.features.home import fallbacks
from bot.models import Permission
from bot.repositories import UserRepository

TARGET_KEY = "ban.target_id"


class State(IntEnum):
    USER = auto()
    CONFIRM = auto()


@guard(permission=Permission.BAN_USERS)
async def ask_user(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None and update.effective_chat is not None
    await update.callback_query.delete_message()
    await context.bot.send_message(
        update.effective_chat.id,
        context.t("ban.instruction"),
        reply_markup=pick_user_keyboard(context.t("ban.btn_select_user"), RequestId.BAN_USER),
    )
    return State.USER


@guard(permission=Permission.BAN_USERS)
async def receive_user(update: Update, context: BotContext) -> State | None:
    message = update.effective_message
    assert message is not None
    settings = get_settings()
    user_id = shared_or_typed_user_id(message)
    if user_id == settings.owner_id:
        await message.reply_text(context.t("ban.cannot_ban_owner"))
        return None

    async with session_scope() as session:
        repo = UserRepository(session)
        user = await repo.get(user_id)
        if user is None:
            try:
                chat = await context.bot.get_chat(user_id)
            except TelegramError:
                await message.reply_text(context.t("common.user_not_found"))
                return None
            user = await repo.upsert(
                chat.id,
                name=chat.full_name or str(chat.id),
                username=chat.username,
                lang=settings.default_language,
            )

    context.user_data[TARGET_KEY] = user_id
    await message.reply_text(context.t("common.user_found"), reply_markup=ReplyKeyboardRemove())
    await message.reply_text(
        context.t(
            "ban.confirmation",
            user_info=user_card(context, user),
            ban_status=context.t(
                "ban.status_banned" if user.is_banned else "ban.status_not_banned"
            ),
            action=context.t("ban.action_unban" if user.is_banned else "ban.action_ban"),
        ),
        reply_markup=confirm_markup(context),
    )
    return State.CONFIRM


@guard(permission=Permission.BAN_USERS)
async def confirm(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    async with session_scope() as session:
        user = await UserRepository(session).get(context.user_data.pop(TARGET_KEY))
        if user is not None:
            user.is_banned = not user.is_banned
    await update.callback_query.edit_message_text(
        context.t("common.operation_success"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


ask_user_handler = CallbackQueryHandler(ask_user, pattern(CB.MENU))

handlers = [
    ConversationHandler(
        entry_points=[ask_user_handler],
        states={
            State.USER: [MessageHandler(USER_ID_INPUT, receive_user)],
            State.CONFIRM: [CallbackQueryHandler(confirm, pattern(CB.CONFIRM))],
        },
        fallbacks=[ask_user_handler, *fallbacks()],
        name="ban",
        persistent=True,
    )
]

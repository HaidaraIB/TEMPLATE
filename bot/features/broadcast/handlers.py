"""Broadcast any message to users, admins, a list of IDs, or a channel/group."""

from collections.abc import Iterable
from enum import IntEnum, auto
from html import escape
from typing import Any

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)

from bot.core.callbacks import arg_pattern, get_arg, pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.core.keyboards import menu
from bot.core.menu import admin_home_markup
from bot.features.broadcast import service
from bot.features.broadcast.callbacks import CB
from bot.features.broadcast.keyboards import audience_markup
from bot.features.home import conversation
from bot.models import Permission
from bot.repositories import UserRepository

MESSAGE_KEY = "broadcast.message"  # (chat_id, message_id) of the admin's message to copy
ID_LINES = filters.Regex(r"^-?\d+(?:\n-?\d+)*$")
AUDIENCE_ADMINS_FILTER = {CB.EVERYONE: None, CB.ALL_USERS: False, CB.ALL_ADMINS: True}


class State(IntEnum):
    MESSAGE = auto()
    AUDIENCE = auto()
    USER_IDS = auto()
    CHAT_ID = auto()


@guard(permission=Permission.BROADCAST)
async def ask_message(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("broadcast.send_message"), reply_markup=menu(context)
    )
    return State.MESSAGE


@guard(permission=Permission.BROADCAST)
async def receive_message(update: Update, context: BotContext) -> State:
    message = update.effective_message
    assert message is not None
    context.user_data[MESSAGE_KEY] = (message.chat_id, message.message_id)
    await message.reply_text(
        context.t("broadcast.choose_audience"), reply_markup=audience_markup(context)
    )
    return State.AUDIENCE


@guard(permission=Permission.BROADCAST)
async def show_audience(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("broadcast.choose_audience"), reply_markup=audience_markup(context)
    )
    return State.AUDIENCE


@guard(permission=Permission.BROADCAST)
async def choose_audience(update: Update, context: BotContext) -> State | int:
    query = update.callback_query
    assert query is not None and query.data is not None
    if query.data == CB.SPECIFIC_USERS:
        await query.edit_message_text(
            context.t("broadcast.send_user_ids"), reply_markup=menu(context, back=CB.AUDIENCE)
        )
        return State.USER_IDS
    if query.data == CB.CHANNEL_OR_GROUP:
        await query.edit_message_text(
            context.t("broadcast.send_chat_id"), reply_markup=menu(context, back=CB.AUDIENCE)
        )
        return State.CHAT_ID

    async with session_scope() as session:
        recipients = await UserRepository(session).active_ids(
            admins=AUDIENCE_ADMINS_FILTER[CB(query.data)]
        )
    await _enqueue(update, context, recipients)
    await query.edit_message_text(
        context.t("broadcast.started"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


@guard(permission=Permission.BROADCAST)
async def receive_user_ids(update: Update, context: BotContext) -> int:
    message = update.effective_message
    assert message is not None and message.text is not None
    await _enqueue(update, context, [int(line) for line in message.text.split()])
    await message.reply_text(
        context.t("broadcast.started"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


@guard(permission=Permission.BROADCAST)
async def receive_chat_id(update: Update, context: BotContext) -> int | None:
    message = update.effective_message
    assert message is not None and message.text is not None
    from_chat_id, message_id = context.user_data[MESSAGE_KEY]
    try:
        chat = await context.bot.get_chat(int(message.text))
        await context.bot.copy_message(chat.id, from_chat_id, message_id)
    except TelegramError:
        await message.reply_text(context.t("broadcast.bot_must_be_member"))
        return None
    await message.reply_text(
        context.t("broadcast.published", chat_title=escape(chat.title or str(chat.id))),
        reply_markup=admin_home_markup(context),
    )
    return ConversationHandler.END


@guard(permission=Permission.BROADCAST)
async def cancel_broadcast(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None
    cancelled = await service.cancel(context.bot, int(get_arg(query.data)))
    await query.answer(
        context.t("broadcast.cancel_done" if cancelled else "broadcast.already_finished")
    )


async def _enqueue(update: Update, context: BotContext, recipients: Iterable[int]) -> None:
    assert update.effective_chat is not None and context.db_user is not None
    from_chat_id, message_id = context.user_data.pop(MESSAGE_KEY)
    await service.enqueue(
        context.bot,
        lang=context.lang,
        created_by=context.db_user.user_id,
        report_chat_id=update.effective_chat.id,
        from_chat_id=from_chat_id,
        message_id=message_id,
        recipients=recipients,
    )


ask_message_handler = CallbackQueryHandler(ask_message, pattern(CB.MENU))

handlers = [
    conversation(
        "broadcast",
        entry_points=[ask_message_handler],
        states={
            State.MESSAGE: [
                MessageHandler(~filters.COMMAND & ~filters.StatusUpdate.ALL, receive_message)
            ],
            State.AUDIENCE: [
                CallbackQueryHandler(
                    choose_audience,
                    pattern(
                        CB.EVERYONE,
                        CB.ALL_USERS,
                        CB.ALL_ADMINS,
                        CB.SPECIFIC_USERS,
                        CB.CHANNEL_OR_GROUP,
                    ),
                )
            ],
            State.USER_IDS: [MessageHandler(ID_LINES, receive_user_ids)],
            State.CHAT_ID: [MessageHandler(ID_LINES, receive_chat_id)],
        },
        extra_fallbacks=[
            ask_message_handler,
            CallbackQueryHandler(show_audience, pattern(CB.AUDIENCE)),
        ],
    ),
    CallbackQueryHandler(cancel_broadcast, arg_pattern(CB.CANCEL)),
]


def schedule_queue(app: Application[Any, Any, Any, Any, Any, Any]) -> None:
    """Works off queued broadcasts, including ones interrupted by a restart."""
    if app.job_queue is not None:
        app.job_queue.run_repeating(
            service.queue_job, interval=service.TICK_SECONDS, first=1, name="broadcast.queue"
        )

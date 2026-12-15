"""Force-join: a gate that blocks users until they join required chats, plus admin settings."""

from enum import IntEnum, auto
from html import escape

from telegram import ReplyKeyboardRemove, Update
from telegram.constants import ChatType
from telegram.error import TelegramError
from telegram.ext import (
    ApplicationHandlerStop,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    TypeHandler,
    filters,
)

from bot.core.callbacks import arg_pattern, get_arg, pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.core.input import CHAT_ID_INPUT, shared_or_typed_chat_id
from bot.core.keyboards import menu
from bot.core.menu import admin_home_markup, user_home_markup
from bot.features.force_join import service
from bot.features.force_join.callbacks import CB
from bot.features.force_join.keyboards import (
    join_markup,
    pick_chat_keyboard,
    remove_markup,
    settings_markup,
)
from bot.features.home import conversation
from bot.models import Permission
from bot.repositories import ForceJoinChatRepository

PENDING_KEY = "force_join.pending"  # {"chat_id": int, "title": str}


class State(IntEnum):
    CHAT_ID = auto()
    CHAT_LINK = auto()


# --- user side ---------------------------------------------------------------


async def gate(update: Update, context: BotContext) -> None:
    """Blocks private updates from non-admins who haven't joined every required chat."""
    chat, user = update.effective_chat, context.db_user
    if chat is None or chat.type != ChatType.PRIVATE or user is None or context.is_admin:
        return
    if update.message is None and update.callback_query is None:
        return  # only user actions are gated (not edits, member updates, ...)
    if update.callback_query and update.callback_query.data == CB.VERIFY:
        return
    if user.user_id in service.verified:
        return

    missing = await service.missing_chats(context.bot, user.user_id)
    if not missing:
        service.verified[user.user_id] = True
        return

    text = context.t("force_join.prompt_one" if len(missing) == 1 else "force_join.prompt_many")
    markup = join_markup(context, missing)
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=markup)
    elif update.effective_message:
        await update.effective_message.reply_text(text, reply_markup=markup)
    raise ApplicationHandlerStop


@guard()
async def verify(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None and context.db_user is not None
    missing = await service.missing_chats(context.bot, context.db_user.user_id)
    if missing:
        key = "force_join.join_first" if len(missing) == 1 else "force_join.join_all_first"
        await query.answer(context.t(key), show_alert=True)
        return
    service.verified[context.db_user.user_id] = True
    await query.edit_message_text(
        context.t("home.user_welcome"), reply_markup=user_home_markup(context)
    )


# --- admin side --------------------------------------------------------------


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def show_menu(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("force_join.title"), reply_markup=settings_markup(context)
    )
    return ConversationHandler.END


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def show_chats(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None
    async with session_scope() as session:
        chats = await ForceJoinChatRepository(session).all()
    if not chats:
        await query.answer(context.t("force_join.empty"), show_alert=True)
        return
    cards = [
        context.t(
            "force_join.chat_card",
            chat_id=c.chat_id,
            link=escape(c.chat_link),
            title=escape(c.chat_title or ""),
        )
        for c in chats
    ]
    await query.edit_message_text(
        context.t("force_join.list_title") + "\n\n" + "\n\n".join(cards),
        reply_markup=menu(context, back=CB.MENU),
    )


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def remove_chat(update: Update, context: BotContext) -> None:
    """Lists chats; when called with a row id, deletes that chat first."""
    query = update.callback_query
    assert query is not None
    async with session_scope() as session:
        repo = ForceJoinChatRepository(session)
        removed = query.data != CB.REMOVE and await repo.delete(int(get_arg(query.data)))
        chats = await repo.all()

    if removed or not chats:
        await query.answer(
            context.t("force_join.removed" if removed else "force_join.empty"), show_alert=True
        )
    if chats:
        await query.edit_message_text(
            context.t("force_join.remove_instruction"), reply_markup=remove_markup(context, chats)
        )
    elif removed:
        await query.edit_message_text(
            context.t("force_join.title"), reply_markup=settings_markup(context)
        )


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def ask_chat(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None and update.effective_chat is not None
    await update.callback_query.delete_message()
    await context.bot.send_message(
        update.effective_chat.id,
        context.t("force_join.add_instruction"),
        reply_markup=pick_chat_keyboard(context),
    )
    return State.CHAT_ID


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def receive_chat(update: Update, context: BotContext) -> State | int:
    message = update.effective_message
    assert message is not None
    chat_id = shared_or_typed_chat_id(message)
    try:
        chat = await context.bot.get_chat(chat_id)
    except TelegramError:
        await message.reply_text(
            context.t("force_join.chat_not_found"), reply_markup=ReplyKeyboardRemove()
        )
        await message.reply_text(context.t("common.home"), reply_markup=admin_home_markup(context))
        return ConversationHandler.END

    title = chat.title or str(chat_id)
    link = chat.invite_link or (f"https://t.me/{chat.username}" if chat.username else None)
    if link:
        return await _save(update, context, chat_id, link, title)

    context.user_data[PENDING_KEY] = {"chat_id": chat_id, "title": title}
    await message.reply_text(
        context.t("force_join.enter_link", chat_title=escape(title)),
        reply_markup=ReplyKeyboardRemove(),
    )
    return State.CHAT_LINK


@guard(permission=Permission.MANAGE_FORCE_JOIN)
async def receive_link(update: Update, context: BotContext) -> int | None:
    message = update.effective_message
    assert message is not None and message.text is not None
    link = service.normalize_link(message.text)
    if link is None:
        await message.reply_text(context.t("force_join.invalid_link"))
        return None
    pending = context.user_data.pop(PENDING_KEY)
    return await _save(update, context, pending["chat_id"], link, pending["title"])


async def _save(update: Update, context: BotContext, chat_id: int, link: str, title: str) -> int:
    async with session_scope() as session:
        await ForceJoinChatRepository(session).upsert(chat_id, link=link, title=title)
    service.verified.clear()  # everyone must pass the new requirement

    assert update.effective_message is not None
    await update.effective_message.reply_text(
        context.t("force_join.added"), reply_markup=ReplyKeyboardRemove()
    )
    await update.effective_message.reply_text(
        context.t("common.home"), reply_markup=admin_home_markup(context)
    )
    return ConversationHandler.END


# --- registration ------------------------------------------------------------

menu_handler = CallbackQueryHandler(show_menu, pattern(CB.MENU))

gates = [TypeHandler(Update, gate)]

handlers = [
    conversation(
        "force_join.add",
        entry_points=[CallbackQueryHandler(ask_chat, pattern(CB.ADD))],
        states={
            State.CHAT_ID: [MessageHandler(CHAT_ID_INPUT, receive_chat)],
            State.CHAT_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_link)],
        },
        extra_fallbacks=[menu_handler],
    ),
    menu_handler,
    CallbackQueryHandler(verify, pattern(CB.VERIFY)),
    CallbackQueryHandler(show_chats, pattern(CB.SHOW)),
    CallbackQueryHandler(remove_chat, f"{pattern(CB.REMOVE)}|{arg_pattern(CB.REMOVE_ONE)}"),
]

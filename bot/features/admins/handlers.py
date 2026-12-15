"""Owner-only admin management: add (with permissions), remove, list, edit permissions."""

from collections.abc import Iterable
from enum import IntEnum, auto
from html import escape

from telegram import InlineKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.error import TelegramError
from telegram.ext import CallbackQueryHandler, ConversationHandler, MessageHandler

from bot.config import get_settings
from bot.core.callbacks import arg_pattern, get_arg, pattern, with_arg
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.formatting import user_card
from bot.core.guards import guard
from bot.core.input import USER_ID_INPUT, shared_or_typed_user_id
from bot.core.keyboards import RequestId, menu, pick_user_keyboard
from bot.core.menu import admin_home_markup
from bot.features.admins.callbacks import CB
from bot.features.admins.keyboards import admins_menu_markup, permissions_markup, pick_admin_markup
from bot.features.home import fallbacks
from bot.models import Permission, User
from bot.repositories import UserRepository

PENDING_KEY = "admins.pending"  # {"user_id": int, "permissions": list[str]}


class State(IntEnum):
    NEW_ADMIN_ID = auto()
    SELECT_PERMISSIONS = auto()


# --- menu & list -------------------------------------------------------------


@guard(owner=True)
async def show_menu(update: Update, context: BotContext) -> int:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("admins.title"), reply_markup=admins_menu_markup(context)
    )
    return ConversationHandler.END


@guard(owner=True)
async def show_admins(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None
    owner_id = get_settings().owner_id
    async with session_scope() as session:
        admins = await UserRepository(session).admins()
    cards = [
        (f"<b>{context.t('admins.owner_label')}</b>\n" if a.user_id == owner_id else "")
        + user_card(context, a)
        for a in admins
    ]
    await update.callback_query.edit_message_text(
        "\n\n".join(cards), reply_markup=menu(context, back=CB.MENU)
    )


# --- add (conversation: wait for an ID, then pick permissions) --------------


@guard(owner=True)
async def ask_new_admin(update: Update, context: BotContext) -> State:
    assert update.callback_query is not None and update.effective_chat is not None
    await update.callback_query.delete_message()
    await context.bot.send_message(
        update.effective_chat.id,
        context.t("admins.add_instruction"),
        reply_markup=pick_user_keyboard(context.t("admins.btn_select_admin"), RequestId.ADD_ADMIN),
    )
    return State.NEW_ADMIN_ID


@guard(owner=True)
async def receive_new_admin(update: Update, context: BotContext) -> State | None:
    message = update.effective_message
    assert message is not None
    user_id = shared_or_typed_user_id(message)
    try:
        await context.bot.get_chat(user_id)
    except TelegramError:
        await message.reply_text(context.t("common.user_not_found"))
        return None

    async with session_scope() as session:
        existing = await UserRepository(session).get(user_id)
    selected = sorted(existing.permission_set) if existing else []
    context.user_data[PENDING_KEY] = {"user_id": user_id, "permissions": selected}

    await message.reply_text(context.t("common.user_found"), reply_markup=ReplyKeyboardRemove())
    await message.reply_text(
        context.t("admins.select_permissions"),
        reply_markup=_pending_markup(context, selected),
    )
    return State.SELECT_PERMISSIONS


@guard(owner=True)
async def toggle_pending_permission(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None
    pending = context.user_data[PENDING_KEY]
    selected = {Permission(p) for p in pending["permissions"]} ^ {Permission(get_arg(query.data))}
    pending["permissions"] = sorted(selected)
    await query.edit_message_reply_markup(_pending_markup(context, selected))


@guard(owner=True)
async def save_new_admin(update: Update, context: BotContext) -> int:
    query = update.callback_query
    assert query is not None
    pending = context.user_data.pop(PENDING_KEY)
    chat = await context.bot.get_chat(pending["user_id"])
    async with session_scope() as session:
        repo = UserRepository(session)
        user = await repo.upsert(
            chat.id,
            name=chat.full_name or str(chat.id),
            username=chat.username,
            lang=get_settings().default_language,
        )
        repo.promote(user, map(Permission, pending["permissions"]))

    await query.answer(context.t("admins.added"), show_alert=True)
    await query.edit_message_text(context.t("common.home"), reply_markup=admin_home_markup(context))
    return ConversationHandler.END


def _pending_markup(context: BotContext, selected: Iterable[str]) -> InlineKeyboardMarkup:
    return permissions_markup(
        context,
        map(Permission, selected),
        toggle_data=lambda p: with_arg(CB.ADD_TOGGLE, p.value),
        back=CB.ADD,
        save=True,
    )


# --- remove ------------------------------------------------------------------


@guard(owner=True)
async def remove_admin(update: Update, context: BotContext) -> None:
    """Lists admins; when called with an ID, removes that admin first."""
    query = update.callback_query
    assert query is not None
    async with session_scope() as session:
        repo = UserRepository(session)
        if query.data != CB.REMOVE:
            target = int(get_arg(query.data))
            if target == get_settings().owner_id:
                await query.answer(context.t("admins.cannot_remove_owner"), show_alert=True)
                return
            if user := await repo.get(target):
                repo.demote(user)
            await query.answer(context.t("admins.removed"), show_alert=True)
        admins = await repo.admins()

    await query.edit_message_text(
        context.t("admins.remove_instruction"),
        reply_markup=pick_admin_markup(context, admins, CB.REMOVE_ONE),
    )


# --- edit permissions --------------------------------------------------------


@guard(owner=True)
async def choose_admin_to_edit(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None
    async with session_scope() as session:
        admins = await UserRepository(session).admins(exclude=get_settings().owner_id)
    if not admins:
        await query.answer(context.t("admins.none_to_edit"), show_alert=True)
        return
    await query.edit_message_text(
        context.t("admins.choose_to_edit"),
        reply_markup=pick_admin_markup(context, admins, CB.EDIT_ONE),
    )


@guard(owner=True)
async def edit_admin(update: Update, context: BotContext) -> None:
    """Shows an admin's permissions; with EDIT_TOGGLE data, flips one first."""
    query = update.callback_query
    assert query is not None
    admin_id, _, perm = get_arg(query.data).partition(":")
    if int(admin_id) == get_settings().owner_id:
        await query.answer(context.t("admins.cannot_edit_owner"), show_alert=True)
        return

    async with session_scope() as session:
        repo = UserRepository(session)
        user = await repo.get(int(admin_id))
        if user is None:
            await query.answer(context.t("common.user_not_found"), show_alert=True)
            return
        if perm:
            granted = repo.toggle_permission(user, Permission(perm))
            await query.answer(
                context.t("admins.permission_granted" if granted else "admins.permission_revoked"),
                show_alert=True,
            )

    await query.edit_message_text(
        _permissions_text(context, user),
        reply_markup=permissions_markup(
            context,
            user.permission_set,
            toggle_data=lambda p: with_arg(CB.EDIT_TOGGLE, f"{user.user_id}:{p.value}"),
            back=CB.EDIT,
        ),
    )


def _permissions_text(context: BotContext, user: User) -> str:
    perms = "\n".join(
        f"✅ {context.t(f'perm.{p.value}')}" for p in sorted(user.permission_set)
    ) or context.t("admins.no_permissions")
    return (
        f"<b>{escape(user.name)}</b>\n{user_card(context, user)}\n\n"
        f"{context.t('admins.current_permissions')}\n{perms}\n\n"
        f"{context.t('admins.select_permissions')}"
    )


# --- registration ------------------------------------------------------------

menu_handler = CallbackQueryHandler(show_menu, pattern(CB.MENU))
ask_new_admin_handler = CallbackQueryHandler(ask_new_admin, pattern(CB.ADD))

add_admin_conversation = ConversationHandler(
    entry_points=[ask_new_admin_handler],
    states={
        State.NEW_ADMIN_ID: [MessageHandler(USER_ID_INPUT, receive_new_admin)],
        State.SELECT_PERMISSIONS: [
            CallbackQueryHandler(toggle_pending_permission, arg_pattern(CB.ADD_TOGGLE)),
            CallbackQueryHandler(save_new_admin, pattern(CB.ADD_SAVE)),
        ],
    },
    fallbacks=[ask_new_admin_handler, menu_handler, *fallbacks()],
    name="admins.add",
    persistent=True,
)

handlers = [
    add_admin_conversation,
    menu_handler,
    CallbackQueryHandler(show_admins, pattern(CB.SHOW)),
    CallbackQueryHandler(remove_admin, f"{pattern(CB.REMOVE)}|{arg_pattern(CB.REMOVE_ONE)}"),
    CallbackQueryHandler(choose_admin_to_edit, pattern(CB.EDIT)),
    CallbackQueryHandler(edit_admin, f"{arg_pattern(CB.EDIT_ONE)}|{arg_pattern(CB.EDIT_TOGGLE)}"),
]

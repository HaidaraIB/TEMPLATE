import asyncio
from datetime import datetime

from telegram import InputFile, Update
from telegram.ext import CallbackQueryHandler

from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.core.menu import admin_home_markup
from bot.features.users.callbacks import CB
from bot.features.users.keyboards import users_menu_markup
from bot.features.users.service import build_users_workbook
from bot.models import Permission
from bot.repositories import UserRepository


@guard(permission=Permission.MANAGE_USERS)
async def show_menu(update: Update, context: BotContext) -> None:
    assert update.callback_query is not None
    await update.callback_query.edit_message_text(
        context.t("users.title"), reply_markup=users_menu_markup(context)
    )


@guard(permission=Permission.MANAGE_USERS)
async def export_users(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None and update.effective_chat is not None
    await query.answer(context.t("users.exporting"), show_alert=True)
    await query.delete_message()

    async with session_scope() as session:
        users = await UserRepository(session).all()
    data = await asyncio.to_thread(build_users_workbook, users, context.lang)

    chat_id = update.effective_chat.id
    filename = f"users_export_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    await context.bot.send_document(
        chat_id, InputFile(data, filename=filename), caption=context.t("users.exported")
    )
    await context.bot.send_message(
        chat_id, context.t("common.home"), reply_markup=admin_home_markup(context)
    )


handlers = [
    CallbackQueryHandler(show_menu, pattern(CB.MENU)),
    CallbackQueryHandler(export_users, pattern(CB.EXPORT)),
]

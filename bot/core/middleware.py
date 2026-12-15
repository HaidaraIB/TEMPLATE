"""Runs before every handler (group `USER_LOADER_GROUP`).

- registers / refreshes the Telegram user (private chats only)
- records activity (`last_seen_at`) and whether the user blocked the bot
- puts the DB user on `context.db_user`
- silently drops updates from banned users
- in maintenance mode, stops non-admins (with a short notice)
"""

from telegram import Update
from telegram.constants import ChatMemberStatus, ChatType
from telegram.ext import ApplicationHandlerStop, TypeHandler

from bot.config import get_settings
from bot.core import maintenance
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.models import User
from bot.models.base import utcnow
from bot.repositories import UserRepository

USER_LOADER_GROUP = -100
FIRST_GATE_GROUP = -99  # feature gates (e.g. force-join) get -99, -98, ... after the loader


async def load_user(update: Update, context: BotContext) -> None:
    tg_user = update.effective_user
    if tg_user is None or tg_user.is_bot:
        return

    settings = get_settings()
    chat = update.effective_chat
    private = chat is not None and chat.type == ChatType.PRIVATE
    # In a private chat, my_chat_member means the user blocked (BANNED) or unblocked the bot.
    member_change = update.my_chat_member if private else None

    async with session_scope() as session:
        repo = UserRepository(session)
        user: User | None
        if private:
            user = await repo.upsert(
                tg_user.id,
                name=tg_user.full_name,
                username=tg_user.username,
                lang=settings.default_language,
                is_admin=tg_user.id == settings.owner_id,
            )
            blocked = (
                member_change is not None
                and member_change.new_chat_member.status == ChatMemberStatus.BANNED
            )
            repo.record_activity(user, blocked=blocked, now=utcnow())
        else:
            user = await repo.get(tg_user.id)

    context.db_user = user
    if member_change is not None:
        raise ApplicationHandlerStop  # bookkeeping only; nothing else should react
    if user is not None and user.is_banned and not context.is_owner:
        raise ApplicationHandlerStop
    if maintenance.is_enabled(context.bot_data) and not context.is_admin:
        await maintenance.notify(update, context)
        raise ApplicationHandlerStop


user_loader = TypeHandler(Update, load_user)

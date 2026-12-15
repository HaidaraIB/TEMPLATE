"""Membership checks for required ("force join") chats."""

import logging
from collections.abc import Sequence

from cachetools import TTLCache
from telegram import Bot
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError

from bot.core.db import session_scope
from bot.models import ForceJoinChat
from bot.repositories import ForceJoinChatRepository

log = logging.getLogger(__name__)

# shortcut: in-process cache of users who passed the check; a user who leaves a chat is
# blocked again after TTL seconds. Move to Redis if you run several bot processes.
verified: TTLCache[int, bool] = TTLCache(maxsize=50_000, ttl=60)

NOT_MEMBER = {ChatMemberStatus.LEFT, ChatMemberStatus.BANNED}


async def missing_chats(bot: Bot, user_id: int) -> Sequence[ForceJoinChat]:
    """Required chats the user has not joined.

    Chats the bot cannot inspect (not admin there) are skipped, so a misconfigured chat
    never locks every user out.
    """
    async with session_scope() as session:
        chats = await ForceJoinChatRepository(session).all()

    missing = []
    for chat in chats:
        try:
            member = await bot.get_chat_member(chat.chat_id, user_id)
        except TelegramError as exc:
            log.warning("Cannot check membership in force-join chat %s: %s", chat.chat_id, exc)
            continue
        if member.status in NOT_MEMBER or (
            member.status == ChatMemberStatus.RESTRICTED and not getattr(member, "is_member", True)
        ):
            missing.append(chat)
    return missing


def normalize_link(text: str) -> str | None:
    """`@name` -> `https://t.me/name`; accepts t.me links; anything else -> None."""
    text = text.strip()
    if text.startswith("@") and len(text) > 1:
        return f"https://t.me/{text[1:]}"
    if text.startswith(("https://t.me/", "http://t.me/")):
        return text
    return None

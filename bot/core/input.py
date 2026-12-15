"""Parsing of user input that several features share."""

from telegram import Message
from telegram.ext import filters

# "Send an ID or pick a user with the button" steps accept exactly this.
USER_ID_INPUT = filters.Regex(r"^\d+$") | filters.StatusUpdate.USERS_SHARED
CHAT_ID_INPUT = filters.Regex(r"^-?\d+$") | filters.StatusUpdate.CHAT_SHARED


def shared_or_typed_user_id(message: Message) -> int:
    if message.users_shared:
        return message.users_shared.users[0].user_id
    return int(message.text or "")


def shared_or_typed_chat_id(message: Message) -> int:
    if message.chat_shared:
        return message.chat_shared.chat_id
    return int(message.text or "")

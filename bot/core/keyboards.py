"""Generic keyboard builders. Every inline menu is built with `menu()`."""

from collections.abc import Sequence
from enum import IntEnum, StrEnum

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    KeyboardButtonRequestChat,
    KeyboardButtonRequestUsers,
    ReplyKeyboardMarkup,
)

from bot.core.callbacks import CommonCB
from bot.core.context import BotContext

Rows = list[list[InlineKeyboardButton]]


class Home(StrEnum):
    ADMIN = CommonCB.ADMIN_HOME
    USER = CommonCB.USER_HOME


class RequestId(IntEnum):
    """`request_id` of every reply-keyboard user/chat picker. Must be unique bot-wide."""

    IDS_USER = 0
    IDS_CHANNEL = 1
    IDS_GROUP = 2
    IDS_BOT = 3
    ADD_ADMIN = 4
    BAN_USER = 5
    FORCE_JOIN_CHANNEL = 6
    FORCE_JOIN_GROUP = 7


def button(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def grid(buttons: Sequence[InlineKeyboardButton], columns: int = 1) -> Rows:
    return [list(buttons[i : i + columns]) for i in range(0, len(buttons), columns)]


def menu(
    context: BotContext,
    rows: Rows | None = None,
    *,
    back: str | None = None,
    home: Home | None = Home.ADMIN,
) -> InlineKeyboardMarkup:
    """`rows` + optional Back row + optional Home row."""
    keyboard = list(rows or [])
    if back:
        keyboard.append([button(context.t("btn.back"), back)])
    if home:
        keyboard.append([button(context.t("btn.home"), home)])
    return InlineKeyboardMarkup(keyboard)


def pick_user_button(text: str, request_id: RequestId, *, bot: bool = False) -> KeyboardButton:
    return KeyboardButton(
        text, request_users=KeyboardButtonRequestUsers(request_id, user_is_bot=bot)
    )


def pick_chat_button(text: str, request_id: RequestId, *, channel: bool) -> KeyboardButton:
    return KeyboardButton(
        text, request_chat=KeyboardButtonRequestChat(request_id, chat_is_channel=channel)
    )


def reply_keyboard(rows: list[list[KeyboardButton]]) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)


def pick_user_keyboard(text: str, request_id: RequestId) -> ReplyKeyboardMarkup:
    return reply_keyboard([[pick_user_button(text, request_id)]])

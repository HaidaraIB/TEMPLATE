from collections.abc import Sequence

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

from bot.core.callbacks import with_arg
from bot.core.context import BotContext
from bot.core.keyboards import RequestId, button, grid, menu, pick_chat_button, reply_keyboard
from bot.features.force_join.callbacks import CB
from bot.models import ForceJoinChat


def join_markup(context: BotContext, chats: Sequence[ForceJoinChat]) -> InlineKeyboardMarkup:
    buttons = [InlineKeyboardButton(c.chat_title or str(c.chat_id), url=c.chat_link) for c in chats]
    buttons.append(button(context.t("force_join.btn_verify"), CB.VERIFY))
    return InlineKeyboardMarkup.from_column(buttons)


def settings_markup(context: BotContext) -> InlineKeyboardMarkup:
    t = context.t
    return menu(
        context,
        [
            [
                button(t("force_join.btn_add"), CB.ADD),
                button(t("force_join.btn_remove"), CB.REMOVE),
            ],
            [button(t("force_join.btn_show"), CB.SHOW)],
        ],
    )


def pick_chat_keyboard(context: BotContext) -> ReplyKeyboardMarkup:
    t = context.t
    return reply_keyboard(
        [
            [
                pick_chat_button(
                    t("force_join.btn_channel"), RequestId.FORCE_JOIN_CHANNEL, channel=True
                ),
                pick_chat_button(
                    t("force_join.btn_group"), RequestId.FORCE_JOIN_GROUP, channel=False
                ),
            ]
        ]
    )


def remove_markup(context: BotContext, chats: Sequence[ForceJoinChat]) -> InlineKeyboardMarkup:
    buttons = [button(c.chat_title or str(c.chat_id), with_arg(CB.REMOVE_ONE, c.id)) for c in chats]
    return menu(context, grid(buttons), back=CB.MENU)

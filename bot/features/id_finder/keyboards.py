from telegram import ReplyKeyboardMarkup, ReplyKeyboardRemove

from bot.core.context import BotContext
from bot.core.keyboards import RequestId, pick_chat_button, pick_user_button, reply_keyboard
from bot.models import Permission

HIDDEN_KEY = "ids.keyboard_hidden"  # context.user_data flag
REQUEST_IDS = {RequestId.IDS_USER, RequestId.IDS_CHANNEL, RequestId.IDS_GROUP, RequestId.IDS_BOT}


def ids_reply_markup(context: BotContext) -> ReplyKeyboardMarkup | ReplyKeyboardRemove:
    """The "find any ID" reply keyboard, or a removal if hidden / not permitted."""
    if not context.can(Permission.VIEW_IDS) or context.user_data.get(HIDDEN_KEY):
        return ReplyKeyboardRemove()
    t = context.t
    return reply_keyboard(
        [
            [
                pick_user_button(t("ids.btn_user"), RequestId.IDS_USER),
                pick_chat_button(t("ids.btn_channel"), RequestId.IDS_CHANNEL, channel=True),
            ],
            [
                pick_chat_button(t("ids.btn_group"), RequestId.IDS_GROUP, channel=False),
                pick_user_button(t("ids.btn_bot"), RequestId.IDS_BOT, bot=True),
            ],
        ]
    )

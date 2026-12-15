from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, menu
from bot.features.broadcast.callbacks import CB


def audience_markup(context: BotContext) -> InlineKeyboardMarkup:
    t = context.t
    return menu(
        context,
        [
            [
                button(t("broadcast.btn_everyone"), CB.EVERYONE),
                button(t("broadcast.btn_specific_users"), CB.SPECIFIC_USERS),
            ],
            [
                button(t("broadcast.btn_all_users"), CB.ALL_USERS),
                button(t("broadcast.btn_all_admins"), CB.ALL_ADMINS),
            ],
            [button(t("broadcast.btn_channel_or_group"), CB.CHANNEL_OR_GROUP)],
        ],
        back=CB.MENU,
    )

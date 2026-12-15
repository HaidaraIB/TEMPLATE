from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, menu
from bot.features.users.callbacks import CB


def users_menu_markup(context: BotContext) -> InlineKeyboardMarkup:
    return menu(context, [[button(context.t("users.btn_export"), CB.EXPORT)]])

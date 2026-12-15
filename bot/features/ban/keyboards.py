from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, menu
from bot.features.ban.callbacks import CB


def confirm_markup(context: BotContext) -> InlineKeyboardMarkup:
    return menu(context, [[button(context.t("btn.confirm"), CB.CONFIRM)]], back=CB.MENU)

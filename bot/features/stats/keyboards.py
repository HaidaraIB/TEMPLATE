from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, menu
from bot.features.stats.callbacks import CB


def stats_markup(context: BotContext) -> InlineKeyboardMarkup:
    return menu(context, [[button(context.t("stats.btn_refresh"), CB.MENU)]])

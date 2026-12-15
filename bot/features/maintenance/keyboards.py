from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, menu
from bot.features.maintenance.callbacks import CB


def maintenance_markup(context: BotContext, enabled: bool) -> InlineKeyboardMarkup:
    key = "maintenance.btn_disable" if enabled else "maintenance.btn_enable"
    return menu(context, [[button(context.t(key), CB.TOGGLE)]])

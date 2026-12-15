from telegram import InlineKeyboardMarkup

from bot.core.callbacks import with_arg
from bot.core.context import BotContext
from bot.core.keyboards import Home, button, grid, menu
from bot.features.user_settings.callbacks import CB
from bot.models import Language


def settings_markup(context: BotContext) -> InlineKeyboardMarkup:
    return menu(
        context, [[button(context.t("settings.btn_language"), CB.LANGUAGE)]], home=Home.USER
    )


def languages_markup(context: BotContext) -> InlineKeyboardMarkup:
    buttons = [
        button(context.t(f"lang.{lang.value}"), with_arg(CB.SET_LANGUAGE, lang.value))
        for lang in Language
    ]
    return menu(context, grid(buttons, columns=2), back=CB.MENU, home=Home.USER)

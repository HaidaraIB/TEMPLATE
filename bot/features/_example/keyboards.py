from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import Home, button, menu
from bot.features._example.callbacks import CB


def example_menu_markup(context: BotContext) -> InlineKeyboardMarkup:
    # `menu()` appends the Back / Home rows, so every screen looks the same.
    return menu(context, [[button(context.t("example.btn_ask"), CB.ASK)]], home=Home.USER)

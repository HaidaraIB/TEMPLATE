"""Home menus assembled from what each feature declares (`user_menu` / `admin_menu`)."""

from dataclasses import dataclass

from telegram import InlineKeyboardMarkup

from bot.core.context import BotContext
from bot.core.keyboards import button, grid
from bot.models import Permission


@dataclass(frozen=True, slots=True)
class MenuItem:
    text_key: str
    callback_data: str
    permission: Permission | None = None
    owner_only: bool = False

    def visible_to(self, context: BotContext) -> bool:
        if self.owner_only:
            return context.is_owner
        return self.permission is None or context.can(self.permission)


USER_MENU: list[MenuItem] = []
ADMIN_MENU: list[MenuItem] = []


def _markup(context: BotContext, items: list[MenuItem]) -> InlineKeyboardMarkup:
    buttons = [
        button(context.t(i.text_key), i.callback_data) for i in items if i.visible_to(context)
    ]
    return InlineKeyboardMarkup(grid(buttons))


def user_home_markup(context: BotContext) -> InlineKeyboardMarkup:
    return _markup(context, USER_MENU)


def admin_home_markup(context: BotContext) -> InlineKeyboardMarkup:
    return _markup(context, ADMIN_MENU)

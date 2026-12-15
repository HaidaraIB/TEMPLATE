from collections.abc import Callable, Iterable, Sequence

from telegram import InlineKeyboardMarkup

from bot.core.callbacks import with_arg
from bot.core.context import BotContext
from bot.core.keyboards import button, grid, menu
from bot.features.admins.callbacks import CB
from bot.models import Permission, User


def admins_menu_markup(context: BotContext) -> InlineKeyboardMarkup:
    t = context.t
    return menu(
        context,
        [
            [button(t("admins.btn_add"), CB.ADD), button(t("admins.btn_remove"), CB.REMOVE)],
            [button(t("admins.btn_show"), CB.SHOW)],
            [button(t("admins.btn_edit_permissions"), CB.EDIT)],
        ],
    )


def pick_admin_markup(
    context: BotContext, admins: Sequence[User], action: CB
) -> InlineKeyboardMarkup:
    buttons = [button(a.name, with_arg(action, a.user_id)) for a in admins]
    return menu(context, grid(buttons), back=CB.MENU)


def permissions_markup(
    context: BotContext,
    selected: Iterable[Permission],
    *,
    toggle_data: Callable[[Permission], str],
    back: str,
    save: bool = False,
) -> InlineKeyboardMarkup:
    chosen = set(selected)
    rows = [
        [button(f"{'🟢' if p in chosen else '🔴'} {context.t(f'perm.{p.value}')}", toggle_data(p))]
        for p in Permission
    ]
    if save:
        rows.append([button(context.t("btn.save"), CB.ADD_SAVE)])
    return menu(context, rows, back=back)

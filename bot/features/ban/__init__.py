"""Ban / unban users."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.ban.callbacks import CB
from bot.features.ban.handlers import handlers
from bot.models import Permission

feature = Feature(
    name="ban",
    handlers=handlers,
    admin_menu=[MenuItem("ban.btn_menu", CB.MENU, Permission.BAN_USERS)],
)

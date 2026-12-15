"""Manage users: export all users to Excel."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.users.callbacks import CB
from bot.features.users.handlers import handlers
from bot.models import Permission

feature = Feature(
    name="users",
    handlers=handlers,
    admin_menu=[MenuItem("users.btn_menu", CB.MENU, Permission.MANAGE_USERS)],
)

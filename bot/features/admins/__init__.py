"""Admin management (owner only): add with permissions, remove, list, edit permissions."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.admins.callbacks import CB
from bot.features.admins.handlers import handlers

feature = Feature(
    name="admins",
    handlers=handlers,
    admin_menu=[MenuItem("admins.btn_menu", CB.MENU, owner_only=True)],
)

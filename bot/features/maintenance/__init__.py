"""Maintenance mode switch (owner only). Enforcement lives in core.middleware."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.maintenance.callbacks import CB
from bot.features.maintenance.handlers import handlers

feature = Feature(
    name="maintenance",
    handlers=handlers,
    admin_menu=[MenuItem("maintenance.btn_menu", CB.MENU, owner_only=True)],
)

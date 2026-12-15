"""User settings: language picker."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.user_settings.callbacks import CB
from bot.features.user_settings.handlers import handlers

feature = Feature(
    name="user_settings",
    handlers=handlers,
    user_menu=[MenuItem("settings.btn", CB.MENU)],
)

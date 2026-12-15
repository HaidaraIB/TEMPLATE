"""Scaffold to copy for new features. Not registered in `bot/app.py`."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features._example.callbacks import CB
from bot.features._example.handlers import handlers

feature = Feature(
    name="example",
    handlers=handlers,
    # Show a button on the user home screen. For admins: `admin_menu=[MenuItem(..., permission)]`
    user_menu=[MenuItem("example.btn_menu", CB.MENU)],
)

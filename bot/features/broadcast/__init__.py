"""Broadcast any message to all users / admins / given IDs / a channel or group."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.broadcast.callbacks import CB
from bot.features.broadcast.handlers import handlers
from bot.models import Permission

feature = Feature(
    name="broadcast",
    handlers=handlers,
    admin_menu=[MenuItem("broadcast.btn_menu", CB.MENU, Permission.BROADCAST)],
)

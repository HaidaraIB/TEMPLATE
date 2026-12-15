"""Broadcast any message to all users / admins / given IDs / a channel or group.

Delivery is queued in the database and survives restarts (see service.py).
"""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.broadcast.callbacks import CB
from bot.features.broadcast.handlers import handlers, schedule_queue
from bot.models import Permission

feature = Feature(
    name="broadcast",
    handlers=handlers,
    admin_menu=[MenuItem("broadcast.btn_menu", CB.MENU, Permission.BROADCAST)],
    setup=schedule_queue,
)

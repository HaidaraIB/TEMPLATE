"""Force-join: users must join configured chats before using the bot."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.force_join.callbacks import CB
from bot.features.force_join.handlers import gates, handlers
from bot.models import Permission

feature = Feature(
    name="force_join",
    handlers=handlers,
    gates=gates,
    admin_menu=[MenuItem("force_join.btn_menu", CB.MENU, Permission.MANAGE_FORCE_JOIN)],
)

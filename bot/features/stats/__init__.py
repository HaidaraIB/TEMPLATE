"""Statistics: users, growth, activity, reachability."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.stats.callbacks import CB
from bot.features.stats.handlers import handlers
from bot.models import Permission

feature = Feature(
    name="stats",
    handlers=handlers,
    admin_menu=[MenuItem("stats.btn_menu", CB.MENU, Permission.VIEW_STATS)],
)

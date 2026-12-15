"""ID finder: a reply keyboard that reveals the ID of any shared user, bot, group or channel."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.id_finder.callbacks import CB
from bot.features.id_finder.handlers import handlers
from bot.models import Permission

feature = Feature(
    name="id_finder",
    handlers=handlers,
    admin_menu=[MenuItem("ids.btn_menu", CB.TOGGLE_KEYBOARD, Permission.VIEW_IDS)],
)

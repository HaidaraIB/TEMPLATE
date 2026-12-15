"""Template for `python -m bot new-feature <name>`. Not registered in `bot/app.py`."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features._example.callbacks import CB
from bot.features._example.handlers import handlers

feature = Feature(
    name="example",
    handlers=handlers,
    # Home-screen button: `user_menu` for users, `admin_menu` (+ a Permission) for admins.
    user_menu=[MenuItem("example.btn_menu", CB.MENU)],
)

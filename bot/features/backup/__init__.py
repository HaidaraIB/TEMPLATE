"""Database backups: daily to BACKUP_CHAT_ID (default: owner) plus a "Backup now" button."""

from bot.core.feature import Feature
from bot.core.menu import MenuItem
from bot.features.backup.callbacks import CB
from bot.features.backup.handlers import handlers, schedule_daily_backup

feature = Feature(
    name="backup",
    handlers=handlers,
    admin_menu=[MenuItem("backup.btn_menu", CB.NOW, owner_only=True)],
    setup=schedule_daily_backup,
)

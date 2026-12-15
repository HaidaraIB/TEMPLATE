"""Database backups sent to Telegram. SQLite only; Postgres should use pg_dump/provider backups."""

import asyncio
import gzip
import sqlite3
import tempfile
from pathlib import Path

from sqlalchemy.engine import URL
from telegram import Bot, InputFile

from bot.config import get_settings
from bot.core.context import BotContext
from bot.core.db import current_url
from bot.core.i18n import t
from bot.models import Language
from bot.models.base import utcnow

MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # Bot API document limit


def sqlite_path(url: URL) -> Path | None:
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        return None
    return Path(url.database)


def snapshot(db_path: Path) -> bytes:
    """Consistent gzipped copy, safe while the bot is writing (SQLite online backup API).

    Blocking: call through `asyncio.to_thread`.
    """
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "backup.db"
        source, target = sqlite3.connect(db_path), sqlite3.connect(copy_path)
        try:
            source.backup(target)
        finally:
            source.close()
            target.close()
        return gzip.compress(copy_path.read_bytes())


async def send_backup(bot: Bot, chat_id: int, lang: Language) -> None:
    path = sqlite_path(current_url())
    if path is None:
        await bot.send_message(chat_id, t(lang, "backup.unsupported"))
        return

    data = await asyncio.to_thread(snapshot, path)
    if len(data) > MAX_UPLOAD_BYTES:
        await bot.send_message(
            chat_id, t(lang, "backup.too_large", size=round(len(data) / 1024 / 1024))
        )
        return

    now = utcnow()
    await bot.send_document(
        chat_id,
        InputFile(data, filename=f"backup_{now:%Y%m%d_%H%M%S}.db.gz"),
        caption=t(lang, "backup.caption", date=f"{now:%Y-%m-%d %H:%M} UTC"),
    )


async def daily_backup(context: BotContext) -> None:
    """Job callback (scheduled in `schedule_daily_backup`)."""
    settings = get_settings()
    chat_id = settings.backup_chat_id or settings.owner_id
    await send_backup(context.bot, chat_id, settings.default_language)

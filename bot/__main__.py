"""Entry point: `python -m bot`. Applies DB migrations, then starts polling."""

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from telegram import Update

from bot.app import build_application
from bot.config import get_settings
from bot.logging_setup import setup_logging

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_migrations(database_url: str) -> None:
    config = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    config.attributes["configure_logger"] = False
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")
    # migrations/env.py uses asyncio.run(), which leaves no current loop; run_polling needs one.
    asyncio.set_event_loop(asyncio.new_event_loop())


def main() -> None:
    settings = get_settings()
    setup_logging(settings)
    run_migrations(settings.database_url)
    build_application(settings).run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

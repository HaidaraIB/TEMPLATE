"""Command line.

python -m bot                          start the bot (applies DB migrations first)
python -m bot check                    preflight: settings, migrations, app build (no Telegram)
python -m bot new-feature NAME         generate a user feature from features/_example
python -m bot new-feature NAME --admin generate an admin feature
"""

import argparse
import asyncio
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config as AlembicConfig

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_migrations(database_url: str) -> None:
    config = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
    config.attributes["configure_logger"] = False
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")
    # migrations/env.py uses asyncio.run(), which leaves no current loop; run_polling needs one.
    asyncio.set_event_loop(asyncio.new_event_loop())


def _prepare() -> tuple[Any, Any]:
    """Validate settings, migrate the DB, build the app. Never contacts Telegram."""
    # Imported here so `new-feature` works without a .env / BOT_TOKEN.
    from bot.app import build_application
    from bot.config import get_settings
    from bot.logging_setup import setup_logging

    settings = get_settings()
    setup_logging(settings)
    run_migrations(settings.database_url)
    return settings, build_application(settings)


def run() -> None:
    from telegram import Update

    _, app = _prepare()
    app.run_polling(allowed_updates=Update.ALL_TYPES)


def check() -> None:
    """Deploy preflight (also run by CI inside the Docker image)."""
    from sqlalchemy.engine import make_url

    from bot.app import FEATURES

    settings, app = _prepare()
    handlers = sum(len(group) for group in app.handlers.values())
    backend = make_url(settings.database_url).get_backend_name()  # no credentials in output
    print(
        f"OK: settings valid, {backend} database migrated, "
        f"{len(FEATURES)} features / {handlers} handlers loaded. Telegram was not contacted."
    )


def new_feature(name: str, *, admin: bool) -> None:
    from bot.scaffold import create_feature

    path = create_feature(name, admin=admin).relative_to(PROJECT_ROOT)
    kind = "admin" if admin else "user"
    print(
        f"Created {kind} feature '{name}' in {path.as_posix()}\n"
        f"  - registered in FEATURES (bot/app.py)\n"
        f"  - texts: keys '{name}.*' added to every bot/locales/*.json (translate them)\n"
        f"Next: edit {path.as_posix()}/handlers.py, then run `pytest`."
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bot", description="Bot command line.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("run", help="start the bot (default)")
    commands.add_parser("check", help="validate settings, migrate, build the app; no Telegram")
    scaffold = commands.add_parser("new-feature", help="generate a feature from features/_example")
    scaffold.add_argument("name", help="snake_case feature name, e.g. orders")
    scaffold.add_argument("--admin", action="store_true", help="admin menu + admin-only guard")
    args = parser.parse_args(argv)

    if args.command == "new-feature":
        from bot.scaffold import ScaffoldError

        try:
            new_feature(args.name, admin=args.admin)
        except ScaffoldError as exc:
            parser.exit(2, f"error: {exc}\n")
    elif args.command == "check":
        check()
    else:
        run()


if __name__ == "__main__":
    main()

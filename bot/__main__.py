"""Command line.

python -m bot                          start the bot (applies DB migrations first)
python -m bot new-feature NAME         generate a user feature from features/_example
python -m bot new-feature NAME --admin generate an admin feature
"""

import argparse
import asyncio
from pathlib import Path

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


def run() -> None:
    # Imported here so `new-feature` works without a .env / BOT_TOKEN.
    from telegram import Update

    from bot.app import build_application
    from bot.config import get_settings
    from bot.logging_setup import setup_logging

    settings = get_settings()
    setup_logging(settings)
    run_migrations(settings.database_url)
    build_application(settings).run_polling(allowed_updates=Update.ALL_TYPES)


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
    else:
        run()


if __name__ == "__main__":
    main()

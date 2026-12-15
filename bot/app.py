"""Composition root: builds the PTB Application and wires every feature in."""

import logging
from typing import Any

from ptbcontrib.ptb_jobstores.sqlalchemy import PTBSQLAlchemyJobStore
from telegram import BotCommand
from telegram.constants import ParseMode
from telegram.ext import (
    AIORateLimiter,
    Application,
    ApplicationBuilder,
    ContextTypes,
    Defaults,
    PicklePersistence,
)
from telegram.request import BaseRequest

from bot.config import Settings
from bot.core import mtproto
from bot.core.context import BotContext
from bot.core.db import dispose_engine, init_engine
from bot.core.errors import error_handler
from bot.core.feature import PERSISTENT_JOBSTORE, Feature
from bot.core.i18n import t
from bot.core.menu import ADMIN_MENU, USER_MENU
from bot.core.middleware import FIRST_GATE_GROUP, USER_LOADER_GROUP, user_loader
from bot.core.throttle import THROTTLE_GROUP, make_throttle
from bot.features import (
    admins,
    backup,
    ban,
    broadcast,
    force_join,
    home,
    id_finder,
    maintenance,
    stats,
    user_settings,
    users,
)

log = logging.getLogger(__name__)

# Order matters:
# - handler order inside group 0 = this order; conversations must come before plain
#   handlers that could match the same update (e.g. id_finder's USERS_SHARED handler).
# - `home` is last so /start and /admin act as conversation fallbacks first.
# - menu buttons appear in this order.
FEATURES: list[Feature] = [
    user_settings.feature,
    stats.feature,
    admins.feature,
    users.feature,
    force_join.feature,
    ban.feature,
    broadcast.feature,
    backup.feature,
    maintenance.feature,
    id_finder.feature,
    home.feature,
]

App = Application[Any, BotContext, Any, Any, Any, Any]


def register(app: App, features: list[Feature]) -> None:
    USER_MENU.clear()
    ADMIN_MENU.clear()
    gate_group = FIRST_GATE_GROUP
    for feature in features:
        app.add_handlers(list(feature.handlers))
        for gate in feature.gates:  # one group per gate: PTB runs one handler per group
            app.add_handler(gate, group=gate_group)
            gate_group += 1
        USER_MENU.extend(feature.user_menu)
        ADMIN_MENU.extend(feature.admin_menu)
        if feature.setup is not None:
            feature.setup(app)


def build_application(settings: Settings, request: BaseRequest | None = None) -> App:
    """`request` replaces the HTTP transport (tests pass a fake Telegram)."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)

    async def on_startup(app: App) -> None:
        init_engine(settings.database_url)
        await mtproto.start(settings)
        await app.bot.set_my_commands(
            [BotCommand("start", t(settings.default_language, "cmd.start"))]
        )
        log.info("Bot @%s started", app.bot.username)

    async def on_shutdown(_: App) -> None:
        await mtproto.stop()
        await dispose_engine()

    builder = (
        ApplicationBuilder()
        .token(settings.bot_token)
        .context_types(ContextTypes(context=BotContext))
        .defaults(Defaults(parse_mode=ParseMode.HTML))
        .persistence(PicklePersistence(settings.data_dir / "persistence", single_file=False))
        .rate_limiter(AIORateLimiter(max_retries=3))
        .concurrent_updates(True)
        .post_init(on_startup)
        .post_shutdown(on_shutdown)
    )
    if request is not None:
        builder = builder.request(request).get_updates_request(request)
    app: App = builder.build()
    if app.job_queue is not None:
        # Opt-in store for jobs that must survive restarts:
        #   job_queue.run_once(cb, when, job_kwargs={"jobstore": PERSISTENT_JOBSTORE})
        # The default store stays in-memory: PTB's own jobs (conversation timeouts)
        # can't be pickled.
        app.job_queue.scheduler.add_jobstore(
            PTBSQLAlchemyJobStore(application=app, url=settings.jobs_database_url),
            alias=PERSISTENT_JOBSTORE,
        )

    if (throttle := make_throttle(settings)) is not None:
        app.add_handler(throttle, group=THROTTLE_GROUP)
    app.add_handler(user_loader, group=USER_LOADER_GROUP)
    register(app, FEATURES)
    app.add_error_handler(error_handler)
    return app

"""The contract every feature package fulfils: `bot/features/<name>/__init__.py` exposes
`feature = Feature(...)`, and `bot/app.py` lists it in `FEATURES`.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from telegram.ext import Application, BaseHandler

from bot.core.menu import MenuItem

# Job store alias for jobs that must survive restarts (see README "Schedule a job").
PERSISTENT_JOBSTORE = "persistent"


@dataclass(frozen=True)
class Feature:
    name: str
    handlers: Sequence[BaseHandler[Any, Any, Any]] = ()
    # Run before all feature handlers, after the user is loaded. Raise
    # ApplicationHandlerStop to block the update (see force_join).
    gates: Sequence[BaseHandler[Any, Any, Any]] = ()
    user_menu: Sequence[MenuItem] = ()
    admin_menu: Sequence[MenuItem] = ()
    # Called once with the built Application, e.g. to schedule jobs (see backup).
    setup: Callable[[Application[Any, Any, Any, Any, Any, Any]], None] | None = None

"""The contract every feature package fulfils: `bot/features/<name>/__init__.py` exposes
`feature = Feature(...)`, and `bot/app.py` lists it in `FEATURES`.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from telegram.ext import BaseHandler

from bot.core.menu import MenuItem


@dataclass(frozen=True)
class Feature:
    name: str
    handlers: Sequence[BaseHandler[Any, Any, Any]] = ()
    # Run before all feature handlers, after the user is loaded. Raise
    # ApplicationHandlerStop to block the update (see force_join).
    gates: Sequence[BaseHandler[Any, Any, Any]] = ()
    user_menu: Sequence[MenuItem] = field(default_factory=tuple)
    admin_menu: Sequence[MenuItem] = field(default_factory=tuple)

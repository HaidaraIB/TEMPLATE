"""Callback-data helpers. Each feature declares its strings in a `CB` StrEnum.

Static button:   `CB.MENU`                  matched by `pattern(CB.MENU, ...)`
Button with arg: `with_arg(CB.REMOVE, 42)`  -> "admins.remove:42"
                                            matched by `arg_pattern(CB.REMOVE)`
"""

import re
from enum import StrEnum

SEP = ":"


def pattern(*values: str) -> str:
    return "^(?:" + "|".join(re.escape(v) for v in values) + ")$"


def with_arg(prefix: str, arg: object) -> str:
    return f"{prefix}{SEP}{arg}"


def arg_pattern(prefix: str) -> str:
    return f"^{re.escape(prefix)}{re.escape(SEP)}"


def get_arg(data: str | None) -> str:
    if not data or SEP not in data:
        raise ValueError(f"callback data has no argument: {data!r}")
    return data.split(SEP, 1)[1]


class CommonCB(StrEnum):
    USER_HOME = "home.user"
    ADMIN_HOME = "home.admin"

"""HTML snippets reused across features. Always escape user-provided text."""

from datetime import datetime
from html import escape

from bot.core.context import BotContext
from bot.models import User


def user_card(context: BotContext, user: User) -> str:
    return context.t(
        "common.user_card",
        user_id=user.user_id,
        username=f"@{escape(user.username)}" if user.username else context.t("common.na"),
        name=escape(user.name),
    )


def format_datetime(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")

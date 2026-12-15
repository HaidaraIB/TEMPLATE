"""Per-user flood protection. Runs first (group `THROTTLE_GROUP`), before any DB work.

Each user gets a token bucket: up to THROTTLE_BURST actions at once, refilled at
THROTTLE_RATE per second. Over the limit, updates are dropped and the user is told to slow
down at most once per WARN_EVERY seconds. The owner is never throttled.
"""

from time import monotonic
from typing import Any

from cachetools import TTLCache
from telegram import Update
from telegram.constants import ChatType
from telegram.ext import ApplicationHandlerStop, TypeHandler

from bot.config import Settings
from bot.core.i18n import t

THROTTLE_GROUP = -101
WARN_EVERY = 30.0


class RateLimiter:
    """Token bucket per key. Idle keys expire, which equals a full refill."""

    def __init__(self, rate: float, burst: int, *, maxsize: int = 100_000) -> None:
        self.rate, self.burst = rate, burst
        ttl = max(600.0, burst / rate)
        self._buckets: TTLCache[int, tuple[float, float]] = TTLCache(maxsize, ttl=ttl)

    def allow(self, key: int, now: float) -> bool:
        tokens, last = self._buckets.get(key, (float(self.burst), now))
        tokens = min(float(self.burst), tokens + (now - last) * self.rate)
        allowed = tokens >= 1
        self._buckets[key] = (tokens - 1 if allowed else tokens, now)
        return allowed


def make_throttle(settings: Settings) -> TypeHandler[Update, Any, None] | None:
    """None when disabled (THROTTLE_RATE <= 0). One limiter per application."""
    if settings.throttle_rate <= 0:
        return None
    limiter = RateLimiter(settings.throttle_rate, settings.throttle_burst)
    warned: TTLCache[int, bool] = TTLCache(100_000, ttl=WARN_EVERY)

    async def throttle(update: Update, _: Any) -> None:
        user = update.effective_user
        if user is None or user.id == settings.owner_id or limiter.allow(user.id, monotonic()):
            return
        # The DB user isn't loaded yet (on purpose), so use the default language.
        text = None if user.id in warned else t(settings.default_language, "common.slow_down")
        warned[user.id] = True
        chat, message = update.effective_chat, update.effective_message
        if update.callback_query:
            await update.callback_query.answer(text)  # also stops the button spinner
        elif text and message and chat and chat.type == ChatType.PRIVATE:
            await message.reply_text(text)
        raise ApplicationHandlerStop

    return TypeHandler(Update, throttle)

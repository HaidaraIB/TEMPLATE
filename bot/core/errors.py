import html
import logging
import traceback

from telegram.error import NetworkError, TelegramError

from bot.config import get_settings
from bot.core.context import BotContext

log = logging.getLogger(__name__)
MAX_MESSAGE = 4000


async def error_handler(update: object, context: BotContext) -> None:
    """Log every unhandled error and forward the traceback to ERRORS_CHANNEL."""
    if isinstance(context.error, NetworkError):  # includes TimedOut; PTB retries these
        log.warning("Network error: %s", context.error)
        return

    log.error("Unhandled error while processing %r", update, exc_info=context.error)

    channel = get_settings().errors_channel
    if channel is None or context.error is None:
        return
    tb = "".join(traceback.format_exception(context.error))
    try:
        await context.bot.send_message(
            chat_id=channel, text=f"<pre>{html.escape(tb[-MAX_MESSAGE:])}</pre>"
        )
    except TelegramError:
        log.exception("Could not send error report to ERRORS_CHANNEL=%s", channel)

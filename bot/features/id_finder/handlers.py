from telegram import Update
from telegram.ext import CallbackQueryHandler, MessageHandler, filters

from bot.core.callbacks import pattern
from bot.core.context import BotContext
from bot.core.guards import guard
from bot.core.menu import admin_home_markup
from bot.features.id_finder.callbacks import CB
from bot.features.id_finder.keyboards import HIDDEN_KEY, REQUEST_IDS, ids_reply_markup
from bot.models import Permission


@guard(permission=Permission.VIEW_IDS)
async def show_shared_id(update: Update, context: BotContext) -> None:
    message = update.effective_message
    assert message is not None
    if message.users_shared and message.users_shared.request_id in REQUEST_IDS:
        shared_id = message.users_shared.users[0].user_id
    elif message.chat_shared and message.chat_shared.request_id in REQUEST_IDS:
        shared_id = message.chat_shared.chat_id
    else:
        return  # a picker that belongs to another feature
    await message.reply_text(f"<code>{shared_id}</code>")


@guard(permission=Permission.VIEW_IDS)
async def toggle_keyboard(update: Update, context: BotContext) -> None:
    query = update.callback_query
    assert query is not None and update.effective_chat is not None
    hidden = not context.user_data.get(HIDDEN_KEY, False)
    context.user_data[HIDDEN_KEY] = hidden

    await query.delete_message()
    chat_id = update.effective_chat.id
    await context.bot.send_message(
        chat_id,
        context.t("ids.hidden" if hidden else "ids.shown"),
        reply_markup=ids_reply_markup(context),
    )
    await context.bot.send_message(
        chat_id, context.t("common.home"), reply_markup=admin_home_markup(context)
    )


handlers = [
    CallbackQueryHandler(toggle_keyboard, pattern(CB.TOGGLE_KEYBOARD)),
    # Registered after conversations, which consume pickers they own while active.
    MessageHandler(
        filters.StatusUpdate.USERS_SHARED | filters.StatusUpdate.CHAT_SHARED, show_shared_id
    ),
]

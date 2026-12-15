"""Access control for handlers. One decorator, read from the already-loaded context.

@guard()                                   private chat only
@guard(admin=True)                         any admin
@guard(permission=Permission.BROADCAST)    admin with that permission (owner always passes)
@guard(owner=True)                         bot owner only
"""

from collections.abc import Callable, Coroutine
from functools import wraps
from typing import Any, TypeVar

from telegram import Update
from telegram.constants import ChatType

from bot.core.context import BotContext
from bot.models import Permission

R = TypeVar("R")
Handler = Callable[[Update, BotContext], Coroutine[Any, Any, R]]


def is_allowed(
    update: Update,
    context: BotContext,
    *,
    private: bool,
    admin: bool,
    owner: bool,
    permission: Permission | None,
) -> bool:
    chat = update.effective_chat
    if private and (chat is None or chat.type != ChatType.PRIVATE):
        return False
    if owner:
        return context.is_owner
    if permission is not None:
        return context.can(permission)
    return not admin or context.is_admin


def guard(
    *,
    private: bool = True,
    admin: bool = False,
    owner: bool = False,
    permission: Permission | None = None,
) -> Callable[[Handler[R]], Handler[Any]]:
    # Returns Handler[Any]: PTB's handler generics are invariant in the return type.
    def decorator(func: Handler[R]) -> Handler[Any]:
        @wraps(func)
        async def wrapper(update: Update, context: BotContext) -> R | None:
            if is_allowed(
                update, context, private=private, admin=admin, owner=owner, permission=permission
            ):
                return await func(update, context)
            if update.callback_query:
                await update.callback_query.answer(
                    context.t("common.no_permission"), show_alert=True
                )
            return None  # in a conversation: stay in the current state

        return wrapper

    return decorator

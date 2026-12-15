"""Custom CallbackContext: every handler gets the DB user, language and `t()`."""

from typing import Any

from telegram.ext import Application, CallbackContext, ExtBot

from bot.config import get_settings
from bot.core.i18n import t
from bot.models import Language, Permission, User


class BotContext(CallbackContext[ExtBot[None], dict[Any, Any], dict[Any, Any], dict[Any, Any]]):
    """`db_user` is filled by `core.middleware.load_user` before any feature handler runs.

    PTB builds one context per update and reuses it across handler groups.
    """

    def __init__(
        self,
        application: Application[Any, Any, Any, Any, Any, Any],
        chat_id: int | None = None,
        user_id: int | None = None,
    ) -> None:
        super().__init__(application=application, chat_id=chat_id, user_id=user_id)
        self.db_user: User | None = None

    @property
    def user_data(self) -> dict[Any, Any]:
        """Same as PTB's, but typed non-optional: every update we handle has a user."""
        data = super().user_data
        if data is None:
            raise RuntimeError("user_data is not available: the update has no user")
        return data

    @user_data.setter
    def user_data(self, _: object) -> None:
        raise AttributeError("user_data can't be reassigned; mutate it instead")

    @property
    def lang(self) -> Language:
        return self.db_user.lang if self.db_user else get_settings().default_language

    def t(self, key: str, /, **kwargs: object) -> str:
        return t(self.lang, key, **kwargs)

    @property
    def is_owner(self) -> bool:
        return self.db_user is not None and self.db_user.user_id == get_settings().owner_id

    @property
    def is_admin(self) -> bool:
        return self.is_owner or (self.db_user is not None and self.db_user.is_admin)

    def can(self, permission: Permission) -> bool:
        """Owner can do everything; admins need the explicit permission."""
        if self.is_owner:
            return True
        return self.is_admin and permission in self.db_user.permission_set  # type: ignore[union-attr]

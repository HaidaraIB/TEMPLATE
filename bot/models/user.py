from datetime import datetime

from sqlalchemy import BigInteger, Enum, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bot.models.admin_permission import AdminPermission
from bot.models.base import Base, TimestampMixin, UTCDateTime
from bot.models.enums import Language, Permission


class User(TimestampMixin, Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None]
    name: Mapped[str]
    lang: Mapped[Language] = mapped_column(
        Enum(Language, native_enum=False, length=32), default=Language.ARABIC
    )
    is_banned: Mapped[bool] = mapped_column(default=False)
    is_admin: Mapped[bool] = mapped_column(default=False)
    # Set when the user blocks the bot (my_chat_member) or a broadcast gets Forbidden.
    has_blocked_bot: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Refreshed at most every `SEEN_RESOLUTION` to avoid a write per update.
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    # Eager-loaded: the middleware reads permissions on every update.
    permissions: Mapped[list[AdminPermission]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def permission_set(self) -> set[Permission]:
        return {p.permission for p in self.permissions}

    def __repr__(self) -> str:
        return f"User(user_id={self.user_id}, username={self.username!r})"

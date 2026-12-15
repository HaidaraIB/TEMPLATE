from sqlalchemy import BigInteger
from sqlalchemy.orm import Mapped, mapped_column

from bot.models.base import Base, TimestampMixin


class ForceJoinChat(TimestampMixin, Base):
    __tablename__ = "force_join_chats"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    chat_link: Mapped[str]
    chat_title: Mapped[str | None]

    def __repr__(self) -> str:
        return f"ForceJoinChat(id={self.id}, chat_id={self.chat_id})"

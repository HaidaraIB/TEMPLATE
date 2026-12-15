from sqlalchemy import BigInteger, Enum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from bot.models.base import Base, TimestampMixin
from bot.models.enums import Permission


class AdminPermission(TimestampMixin, Base):
    __tablename__ = "admin_permissions"
    __table_args__ = (UniqueConstraint("admin_id", "permission", name="unique_admin_permission"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"), index=True
    )
    permission: Mapped[Permission] = mapped_column(Enum(Permission, native_enum=False, length=64))

    def __repr__(self) -> str:
        return f"AdminPermission(admin_id={self.admin_id}, permission={self.permission})"

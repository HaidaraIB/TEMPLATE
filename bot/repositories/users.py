from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import AdminPermission, Language, Permission, User


class UserRepository:
    """All queries on `users` and their admin permissions (one aggregate)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def upsert(
        self,
        user_id: int,
        *,
        name: str,
        username: str | None,
        lang: Language,
        is_admin: bool = False,
    ) -> User:
        """Create the user, or refresh name/username. Never demotes an admin."""
        user = await self.get(user_id)
        if user is None:
            user = User(user_id=user_id, name=name, username=username, lang=lang, is_admin=is_admin)
            self.session.add(user)
            user.permissions = []
            await self.session.flush()
            return user
        if (user.name, user.username) != (name, username):
            user.name, user.username = name, username
        if is_admin:
            user.is_admin = True
        return user

    async def all(self) -> Sequence[User]:
        return (await self.session.scalars(select(User).order_by(User.created_at))).all()

    async def admins(self, *, exclude: int | None = None) -> Sequence[User]:
        stmt = select(User).where(User.is_admin.is_(True)).order_by(User.created_at)
        if exclude is not None:
            stmt = stmt.where(User.user_id != exclude)
        return (await self.session.scalars(stmt)).all()

    async def active_ids(self, *, admins: bool | None = None) -> list[int]:
        """IDs of non-banned users. `admins`: None = everyone, True/False = filter."""
        stmt = select(User.user_id).where(User.is_banned.is_(False))
        if admins is not None:
            stmt = stmt.where(User.is_admin.is_(admins))
        return list((await self.session.scalars(stmt)).all())

    @staticmethod
    def set_permissions(user: User, permissions: Iterable[Permission]) -> None:
        wanted = set(permissions)
        user.permissions = [p for p in user.permissions if p.permission in wanted]
        current = user.permission_set
        user.permissions.extend(AdminPermission(permission=p) for p in wanted - current)

    def toggle_permission(self, user: User, permission: Permission) -> bool:
        """Returns True if the permission is now granted."""
        granted = permission not in user.permission_set
        self.set_permissions(user, user.permission_set ^ {permission})
        return granted

    def promote(self, user: User, permissions: Iterable[Permission]) -> None:
        """Make `user` an admin with exactly `permissions`."""
        user.is_admin = True
        self.set_permissions(user, permissions)

    def demote(self, user: User) -> None:
        user.is_admin = False
        self.set_permissions(user, ())

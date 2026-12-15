from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import AdminPermission, Language, Permission, User

SEEN_RESOLUTION = timedelta(minutes=5)
REACHABLE = (User.is_banned.is_(False), User.has_blocked_bot.is_(False))


@dataclass(frozen=True, slots=True)
class UserStats:
    total: int
    new_day: int
    new_week: int
    active_day: int
    active_week: int
    reachable: int
    blocked: int
    banned: int
    admins: int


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
        """IDs reachable by a broadcast (not banned, bot not blocked).

        `admins`: None = everyone, True/False = only admins / only non-admins.
        """
        stmt = select(User.user_id).where(*REACHABLE)
        if admins is not None:
            stmt = stmt.where(User.is_admin.is_(admins))
        return list((await self.session.scalars(stmt)).all())

    @staticmethod
    def record_activity(user: User, *, blocked: bool, now: datetime) -> None:
        """Called by the middleware on every private update; writes only when needed."""
        if user.has_blocked_bot != blocked:
            user.has_blocked_bot = blocked
        if not blocked and (user.last_seen_at is None or now - user.last_seen_at > SEEN_RESOLUTION):
            user.last_seen_at = now

    async def mark_blocked(self, user_ids: Iterable[int]) -> None:
        ids = list(user_ids)
        if ids:
            await self.session.execute(
                update(User).where(User.user_id.in_(ids)).values(has_blocked_bot=True)
            )

    async def stats(self, now: datetime) -> UserStats:
        day, week = now - timedelta(days=1), now - timedelta(days=7)
        count = func.count
        row = (
            await self.session.execute(
                select(
                    count(),
                    count().filter(User.created_at >= day),
                    count().filter(User.created_at >= week),
                    count().filter(User.last_seen_at >= day),
                    count().filter(User.last_seen_at >= week),
                    count().filter(*REACHABLE),
                    count().filter(User.has_blocked_bot.is_(True)),
                    count().filter(User.is_banned.is_(True)),
                    count().filter(User.is_admin.is_(True)),
                )
            )
        ).one()
        return UserStats(*row)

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

import pytest

from bot.core.db import session_scope
from bot.models import Language, Permission
from bot.repositories import ForceJoinChatRepository, UserRepository

pytestmark = pytest.mark.usefixtures("database")


async def _add(user_id: int, **kwargs: object) -> None:
    async with session_scope() as s:
        await UserRepository(s).upsert(
            user_id, name=f"n{user_id}", username=None, lang=Language.ENGLISH, **kwargs
        )


async def test_upsert_creates_then_refreshes_without_demoting() -> None:
    await _add(1, is_admin=True)
    async with session_scope() as s:
        user = await UserRepository(s).upsert(1, name="New", username="new", lang=Language.ARABIC)
    assert (user.name, user.username, user.is_admin) == ("New", "new", True)
    assert user.lang == Language.ENGLISH  # existing preference is kept


async def test_session_scope_rolls_back_and_reraises() -> None:
    with pytest.raises(RuntimeError):
        async with session_scope() as s:
            await UserRepository(s).upsert(5, name="x", username=None, lang=Language.ENGLISH)
            raise RuntimeError("boom")
    async with session_scope() as s:
        assert await UserRepository(s).get(5) is None


async def test_permissions_promote_toggle_demote() -> None:
    await _add(2)
    async with session_scope() as s:
        repo = UserRepository(s)
        user = await repo.get(2)
        assert user is not None
        repo.promote(user, [Permission.BROADCAST, Permission.BAN_USERS])

    async with session_scope() as s:
        repo = UserRepository(s)
        user = await repo.get(2)
        assert user is not None
        assert user.is_admin
        assert user.permission_set == {Permission.BROADCAST, Permission.BAN_USERS}
        assert repo.toggle_permission(user, Permission.BROADCAST) is False
        assert repo.toggle_permission(user, Permission.VIEW_IDS) is True
        # re-promoting with an overlapping set must not hit the unique constraint
        repo.promote(user, [Permission.VIEW_IDS, Permission.MANAGE_USERS])

    async with session_scope() as s:
        repo = UserRepository(s)
        user = await repo.get(2)
        assert user is not None
        assert user.permission_set == {Permission.VIEW_IDS, Permission.MANAGE_USERS}
        repo.demote(user)

    async with session_scope() as s:
        user = await UserRepository(s).get(2)
        assert user is not None
        assert not user.is_admin
        assert user.permission_set == set()


async def test_active_ids_filters_banned_and_admins() -> None:
    await _add(10)
    await _add(11, is_admin=True)
    await _add(12)
    async with session_scope() as s:
        user = await UserRepository(s).get(12)
        assert user is not None
        user.is_banned = True

    async with session_scope() as s:
        repo = UserRepository(s)
        assert sorted(await repo.active_ids()) == [10, 11]
        assert await repo.active_ids(admins=True) == [11]
        assert await repo.active_ids(admins=False) == [10]
        assert [a.user_id for a in await repo.admins(exclude=11)] == []


async def test_force_join_chat_upsert_and_delete() -> None:
    async with session_scope() as s:
        repo = ForceJoinChatRepository(s)
        chat = await repo.upsert(-100, link="https://t.me/a", title="A")
        await repo.upsert(-100, link="https://t.me/b", title="B")
        chat_id = chat.id

    async with session_scope() as s:
        repo = ForceJoinChatRepository(s)
        chats = await repo.all()
        assert [(c.chat_link, c.chat_title) for c in chats] == [("https://t.me/b", "B")]
        assert await repo.delete(chat_id) is True
        assert await repo.delete(chat_id) is False

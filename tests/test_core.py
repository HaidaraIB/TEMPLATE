import re

import pytest
from telegram.ext import ApplicationHandlerStop

from bot.core.callbacks import arg_pattern, get_arg, pattern, with_arg
from bot.core.context import BotContext
from bot.core.db import session_scope
from bot.core.guards import guard
from bot.core.keyboards import grid, menu
from bot.core.middleware import load_user
from bot.models import Language, Permission
from bot.repositories import UserRepository
from tests.conftest import OWNER_ID, make_update


def test_callback_helpers() -> None:
    assert re.match(pattern("a.b", "c"), "a.b")
    assert not re.match(pattern("a.b"), "a.bc")
    assert not re.match(pattern("a.b"), "axb")  # dots are escaped
    data = with_arg("admins.remove", 42)
    assert re.match(arg_pattern("admins.remove"), data)
    assert not re.match(arg_pattern("admins.remove"), "admins.remove_one:42")
    assert get_arg(data) == "42"
    with pytest.raises(ValueError):
        get_arg("admins.remove")


def test_grid() -> None:
    assert [len(r) for r in grid(list(range(5)), columns=2)] == [2, 2, 1]  # type: ignore[arg-type]


def test_menu_adds_back_and_home_rows(context: BotContext) -> None:
    markup = menu(context, [], back="x.menu")
    assert [row[0].callback_data for row in markup.inline_keyboard] == ["x.menu", "home.admin"]


def _as(context: BotContext, *, user_id: int, admin: bool = False, perms: set[Permission] = set()):  # noqa: B006
    from bot.models import AdminPermission, User

    context.db_user = User(
        user_id=user_id, name="n", lang=Language.ENGLISH, is_admin=admin, is_banned=False
    )
    context.db_user.permissions = [AdminPermission(permission=p) for p in perms]
    return context


async def _call(handler, context: BotContext, **update_kwargs: object) -> object:  # type: ignore[no-untyped-def]
    update = make_update(**update_kwargs)
    return await handler(update, context), update


async def test_guard_matrix(context: BotContext) -> None:
    @guard(permission=Permission.BROADCAST)
    async def handler(update: object, ctx: BotContext) -> str:
        return "ran"

    _as(context, user_id=42)
    assert (await _call(handler, context))[0] is None  # plain user

    _as(context, user_id=42, admin=True)
    assert (await _call(handler, context))[0] is None  # admin without permission

    _as(context, user_id=42, admin=True, perms={Permission.BROADCAST})
    assert (await _call(handler, context))[0] == "ran"
    assert (await _call(handler, context, chat_type="group"))[0] is None  # private only

    _as(context, user_id=OWNER_ID)
    assert (await _call(handler, context))[0] == "ran"  # owner bypasses permissions


async def test_guard_answers_denied_callbacks(context: BotContext) -> None:
    @guard(owner=True)
    async def handler(update: object, ctx: BotContext) -> str:
        return "ran"

    _as(context, user_id=42, admin=True)
    result, update = await _call(handler, context, callback_data="x")
    assert result is None
    update.callback_query.answer.assert_awaited_once()


@pytest.mark.usefixtures("database")
async def test_middleware_registers_user_and_blocks_banned(context: BotContext) -> None:
    await load_user(make_update(user_id=42), context)
    assert context.db_user is not None
    assert context.db_user.lang == Language.ENGLISH  # DEFAULT_LANGUAGE from the test env
    assert not context.is_admin

    async with session_scope() as s:
        user = await UserRepository(s).get(42)
        assert user is not None
        user.is_banned = True
    with pytest.raises(ApplicationHandlerStop):
        await load_user(make_update(user_id=42), context)


@pytest.mark.usefixtures("database")
async def test_middleware_marks_owner_admin_and_skips_groups(context: BotContext) -> None:
    await load_user(make_update(user_id=OWNER_ID), context)
    assert context.is_owner and context.is_admin and context.db_user.is_admin  # type: ignore[union-attr]

    await load_user(make_update(user_id=77, chat_type="group"), context)
    assert context.db_user is None  # group members are not registered

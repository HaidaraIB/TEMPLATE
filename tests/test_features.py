import asyncio
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openpyxl import load_workbook
from telegram.constants import ChatMemberStatus
from telegram.error import BadRequest, Forbidden

from bot.app import build_application
from bot.config import get_settings
from bot.core.db import session_scope
from bot.core.menu import ADMIN_MENU, USER_MENU
from bot.core.throttle import RateLimiter
from bot.features.broadcast.service import deliver
from bot.features.force_join import service as force_join
from bot.features.users.service import build_users_workbook
from bot.models import Broadcast, DeliveryStatus, Language, User
from bot.repositories import ForceJoinChatRepository


def test_application_builds_and_wires_features() -> None:
    app = build_application(get_settings())
    assert min(app.handlers) == -101  # flood protection, then the user loader
    assert "settings.menu" in [m.callback_data for m in USER_MENU]
    assert len(ADMIN_MENU) >= 9  # the template's sections, plus any you add
    callbacks = [m.callback_data for m in ADMIN_MENU]
    assert len(callbacks) == len(set(callbacks))


def test_check_command(capsys: pytest.CaptureFixture[str]) -> None:
    from bot.__main__ import main

    main(["check"])
    out = capsys.readouterr().out
    assert out.startswith("OK: settings valid, sqlite database migrated")
    assert "Telegram was not contacted" in out


def test_run_migrations_leaves_a_usable_event_loop(tmp_path: Path) -> None:
    from bot.__main__ import run_migrations

    run_migrations(f"sqlite+aiosqlite:///{(tmp_path / 'm.db').as_posix()}")
    loop = asyncio.get_event_loop()  # what Application.run_polling() calls
    assert not loop.is_closed()


async def test_deliver_maps_errors_to_statuses() -> None:
    bot = SimpleNamespace(
        copy_message=AsyncMock(side_effect=[None, Forbidden("blocked"), BadRequest("gone")])
    )
    broadcast = Broadcast(id=1, from_chat_id=1, message_id=99)
    statuses = [await deliver(bot, broadcast, chat_id) for chat_id in (10, 11, 12)]  # type: ignore[arg-type]
    assert statuses == [DeliveryStatus.SENT, DeliveryStatus.BLOCKED, DeliveryStatus.FAILED]
    bot.copy_message.assert_awaited_with(12, 1, 99)


def test_rate_limiter() -> None:
    limiter = RateLimiter(rate=1.0, burst=3)
    assert [limiter.allow(7, now=0.0) for _ in range(4)] == [True, True, True, False]
    assert limiter.allow(8, now=0.0)  # per user
    assert not limiter.allow(7, now=0.5)  # half a token refilled: still empty
    assert limiter.allow(7, now=1.5)  # refilled at 1/s
    assert [limiter.allow(7, now=100.0) for _ in range(4)] == [True, True, True, False]  # capped


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("@chan", "https://t.me/chan"),
        ("  https://t.me/+abc ", "https://t.me/+abc"),
        ("http://t.me/x", "http://t.me/x"),
        ("@", None),
        ("t.me/x", None),
        ("https://evil.com", None),
    ],
)
def test_normalize_link(text: str, expected: str | None) -> None:
    assert force_join.normalize_link(text) == expected


@pytest.mark.usefixtures("database")
async def test_missing_chats() -> None:
    async with session_scope() as s:
        repo = ForceJoinChatRepository(s)
        await repo.upsert(-1, link="https://t.me/a", title="joined")
        await repo.upsert(-2, link="https://t.me/b", title="left")
        await repo.upsert(-3, link="https://t.me/c", title="bot not admin")

    statuses = {-1: ChatMemberStatus.MEMBER, -2: ChatMemberStatus.LEFT}

    async def get_chat_member(chat_id: int, user_id: int) -> SimpleNamespace:
        if chat_id not in statuses:
            raise BadRequest("not enough rights")
        return SimpleNamespace(status=statuses[chat_id])

    bot = SimpleNamespace(get_chat_member=get_chat_member)
    missing = await force_join.missing_chats(bot, 42)  # type: ignore[arg-type]
    assert [c.chat_title for c in missing] == ["left"]


def test_users_workbook() -> None:
    users = [
        User(
            user_id=7,
            name="Ann",
            username=None,
            lang=Language.ARABIC,
            is_admin=True,
            is_banned=False,
            created_at=datetime(2026, 1, 2, tzinfo=UTC),
        )
    ]
    ws = load_workbook(BytesIO(build_users_workbook(users, Language.ENGLISH))).active
    assert ws is not None
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][0] == "User ID"
    assert rows[1] == (
        7,
        "N/A",
        "Ann",
        "العربية 🇸🇦",
        "Yes",
        "No",
        "2026-01-02 00:00:00",
        "No",
        "N/A",
    )

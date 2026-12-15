"""End-to-end: real Update JSON through the full Application, fake Telegram transport."""

import asyncio
import itertools
import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from telegram import Update

from bot.app import App, build_application
from bot.config import get_settings
from bot.core.db import session_scope
from bot.features.force_join import service as force_join_service
from bot.models import Permission
from bot.repositories import ForceJoinChatRepository, UserRepository
from tests.conftest import OWNER_ID
from tests.fake_telegram import BOT_USER, FakeTelegram

pytestmark = pytest.mark.usefixtures("database")
_update_ids = itertools.count(1)


@pytest.fixture
async def bot() -> AsyncIterator[tuple[App, FakeTelegram]]:
    fake = FakeTelegram()
    app = build_application(get_settings(), request=fake)
    errors: list[BaseException] = []

    async def record(_: object, context: Any) -> None:
        errors.append(context.error)

    app.error_handlers.clear()
    app.add_error_handler(record)
    await app.initialize()
    force_join_service.verified.clear()
    yield app, fake
    await app.shutdown()
    assert errors == [], "a handler raised"


def _user(uid: int) -> dict[str, Any]:
    return {"id": uid, "is_bot": False, "first_name": f"User{uid}"}


def _chat(uid: int) -> dict[str, Any]:
    return {"id": uid, "type": "private"}


async def send(app: App, uid: int, text: str) -> None:
    message: dict[str, Any] = {
        "message_id": next(_update_ids),
        "date": 0,
        "chat": _chat(uid),
        "from": _user(uid),
        "text": text,
    }
    if text.startswith("/"):
        message["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text)}]
    await _process(app, {"update_id": next(_update_ids), "message": message})


async def click(app: App, uid: int, data: str) -> None:
    query = {
        "id": str(next(_update_ids)),
        "from": _user(uid),
        "chat_instance": "ci",
        "data": data,
        "message": {
            "message_id": 1,
            "date": 0,
            "chat": _chat(uid),
            "from": BOT_USER,
            "text": "menu",
        },
    }
    await _process(app, {"update_id": next(_update_ids), "callback_query": query})


async def _process(app: App, data: dict[str, Any]) -> None:
    await app.process_update(Update.de_json(data, app.bot))


def buttons(params: dict[str, Any]) -> list[str]:
    markup = params["reply_markup"]
    markup = json.loads(markup) if isinstance(markup, str) else markup
    return [b["callback_data"] for row in markup["inline_keyboard"] for b in row]


async def test_start_registers_user_and_shows_menu(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, 42, "/start")
    (welcome,) = tg.sent("sendMessage")
    assert welcome["text"] == "Welcome..."
    assert buttons(welcome) == ["settings.menu"]
    async with session_scope() as s:
        assert await UserRepository(s).get(42) is not None


async def test_owner_admin_panel_has_every_section(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, OWNER_ID, "/admin")
    menu = tg.sent("sendMessage")[-1]
    assert buttons(menu) == [
        "admins.menu",
        "users.menu",
        "force_join.menu",
        "ban.menu",
        "broadcast.menu",
        "ids.toggle",
    ]


async def test_non_admin_cannot_open_admin_sections(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, 42, "/admin")
    assert tg.sent("sendMessage") == []
    await click(app, 42, "admins.menu")
    (answer,) = tg.sent("answerCallbackQuery")
    assert "permission" in answer["text"]


async def test_add_admin_with_permissions_then_limited_menu(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, OWNER_ID, "/start")
    await click(app, OWNER_ID, "admins.add")
    await send(app, OWNER_ID, "42")
    await click(app, OWNER_ID, "admins.add_toggle:broadcast")
    await click(app, OWNER_ID, "admins.add_save")

    async with session_scope() as s:
        admin = await UserRepository(s).get(42)
        assert admin is not None and admin.is_admin
        assert admin.permission_set == {Permission.BROADCAST}

    tg.reset()
    await send(app, 42, "/admin")
    assert buttons(tg.sent("sendMessage")[-1]) == ["broadcast.menu"]


async def test_ban_silences_user(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, 42, "/start")
    await click(app, OWNER_ID, "ban.menu")
    await send(app, OWNER_ID, "42")
    await click(app, OWNER_ID, "ban.confirm")

    tg.reset()
    await send(app, 42, "/start")
    assert tg.calls == []


async def test_broadcast_to_everyone_reports_result(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    for uid in (42, 43):
        await send(app, uid, "/start")
    await click(app, OWNER_ID, "broadcast.menu")
    await send(app, OWNER_ID, "hello all")
    await click(app, OWNER_ID, "broadcast.everyone")
    for _ in range(20):  # sending runs as a background task
        if any("Broadcast finished" in t for t in tg.texts()):
            break
        await asyncio.sleep(0.01)

    targets = sorted(int(p["chat_id"]) for p in tg.sent("copyMessage"))
    assert targets == [OWNER_ID, 42, 43]
    assert any("Delivered: <b>3</b>" in t for t in tg.texts())


async def test_force_join_gate_blocks_until_joined(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    async with session_scope() as s:
        await ForceJoinChatRepository(s).upsert(-100, link="https://t.me/c", title="C")
    tg.member_status[-100] = "left"

    await send(app, 42, "/start")
    (prompt,) = tg.sent("sendMessage")
    assert "join" in prompt["text"]

    await click(app, 42, "force_join.verify")
    assert "first" in tg.sent("answerCallbackQuery")[-1]["text"]

    tg.member_status[-100] = "member"
    tg.reset()
    await click(app, 42, "force_join.verify")
    assert tg.sent("editMessageText")[-1]["text"] == "Welcome..."

    await send(app, OWNER_ID, "/start")  # admins are never gated
    assert tg.sent("sendMessage")[-1]["text"] == "Welcome..."


@pytest.mark.filterwarnings("ignore:A persistent `ConversationHandler`")  # added post-init
async def test_example_scaffold_works_when_registered(bot: tuple[App, FakeTelegram]) -> None:
    from bot.features import _example

    app, tg = bot
    app.add_handlers(list(_example.feature.handlers))
    await send(app, 42, "/start")
    await click(app, 42, "example.menu")
    await click(app, 42, "example.ask")
    await send(app, 42, "hi <there>")
    assert tg.sent("sendMessage")[-1]["text"] == "You sent: <b>hi &lt;there&gt;</b> ✅"


async def test_change_language(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, 42, "/start")
    await click(app, 42, "settings.set_lang:ar")
    assert tg.sent("answerCallbackQuery")[-1]["text"] == "تم تغيير اللغة بنجاح ✅"
    tg.reset()
    await send(app, 42, "/start")
    assert tg.sent("sendMessage")[-1]["text"] == "أهلاً بك..."

"""End-to-end: real Update JSON through the full Application, fake Telegram transport."""

import gzip
import itertools
import json
import sqlite3
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from telegram import Update

from bot.app import App, build_application
from bot.config import get_settings
from bot.core.db import session_scope
from bot.core.menu import ADMIN_MENU
from bot.features.broadcast.service import process_queue
from bot.features.force_join import service as force_join_service
from bot.models import Permission
from bot.repositories import ForceJoinChatRepository, UserRepository
from tests.conftest import OWNER_ID
from tests.fake_telegram import BOT_USER, FakeTelegram

pytestmark = pytest.mark.usefixtures("database")
_update_ids = itertools.count(1)


@pytest.fixture
async def bot(tmp_path: Path) -> AsyncIterator[tuple[App, FakeTelegram]]:
    fake = FakeTelegram()
    app = build_app(fake, tmp_path)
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


def build_app(fake: FakeTelegram, data_dir: Path) -> App:
    # Own data dir per test: persisted conversations / bot_data must not leak between tests.
    settings = get_settings().model_copy(update={"data_dir": data_dir})
    return build_application(settings, request=fake)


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
    assert "settings.menu" in buttons(welcome)
    async with session_scope() as s:
        assert await UserRepository(s).get(42) is not None


async def test_owner_admin_panel_has_every_section(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, OWNER_ID, "/admin")
    menu = buttons(tg.sent("sendMessage")[-1])
    assert menu == [m.callback_data for m in ADMIN_MENU]  # the owner sees everything
    template_sections = [
        "stats.menu",
        "admins.menu",
        "users.menu",
        "force_join.menu",
        "ban.menu",
        "broadcast.menu",
        "backup.now",
        "maintenance.menu",
        "ids.toggle",
    ]
    assert [c for c in menu if c in template_sections] == template_sections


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
    menu = buttons(tg.sent("sendMessage")[-1])
    assert "broadcast.menu" in menu
    assert not {"stats.menu", "admins.menu", "ban.menu", "backup.now"} & set(menu)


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
    assert "Broadcast #1</b> in progress" in tg.sent("sendMessage")[-1]["text"]
    await process_queue(app.bot)  # what the repeating queue job does

    targets = sorted(int(p["chat_id"]) for p in tg.sent("copyMessage"))
    assert targets == [OWNER_ID, 42, 43]
    report = tg.sent("sendMessage")[-1]["text"]
    assert "Broadcast #1 finished" in report
    assert "Delivered: <b>3</b> / <b>3</b>" in report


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


async def member_status(app: App, uid: int, old: str, new: str) -> None:
    def member(status: str) -> dict[str, Any]:
        return {"status": status, "user": BOT_USER} | (
            {"until_date": 0} if status == "kicked" else {}
        )

    update = {
        "chat": _chat(uid),
        "from": _user(uid),
        "date": 0,
        "old_chat_member": member(old),
        "new_chat_member": member(new),
    }
    await _process(app, {"update_id": next(_update_ids), "my_chat_member": update})


async def _user_row(uid: int) -> Any:
    async with session_scope() as s:
        return await UserRepository(s).get(uid)


async def test_blocking_and_unblocking_is_tracked(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await send(app, 42, "/start")
    assert (await _user_row(42)).last_seen_at is not None
    tg.reset()

    await member_status(app, 42, "member", "kicked")
    assert (await _user_row(42)).has_blocked_bot
    assert tg.calls == []  # nothing is sent to someone who just blocked the bot

    await member_status(app, 42, "kicked", "member")
    assert not (await _user_row(42)).has_blocked_bot


async def test_broadcast_marks_users_who_blocked_the_bot(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    for uid in (42, 43):
        await send(app, uid, "/start")
    tg.blocked_by.add(43)
    await click(app, OWNER_ID, "broadcast.menu")
    await send(app, OWNER_ID, "news")
    await click(app, OWNER_ID, "broadcast.all_users")
    await process_queue(app.bot)

    assert "blocked the bot: <b>1</b>" in tg.sent("sendMessage")[-1]["text"]
    assert (await _user_row(43)).has_blocked_bot
    assert not (await _user_row(42)).has_blocked_bot


async def _queue_broadcast(app: App, recipients: tuple[int, ...]) -> None:
    for uid in recipients:
        await send(app, uid, "/start")
    await click(app, OWNER_ID, "broadcast.menu")
    await send(app, OWNER_ID, "news")
    await click(app, OWNER_ID, "broadcast.all_users")


async def test_broadcast_resumes_after_restart_without_duplicates(
    bot: tuple[App, FakeTelegram], tmp_path: Path
) -> None:
    app, tg = bot
    await _queue_broadcast(app, (41, 42, 43, 44, 45))
    await process_queue(app.bot, max_messages=2)  # "crash" after two deliveries
    first_run = [int(p["chat_id"]) for p in tg.sent("copyMessage")]
    assert len(first_run) == 2

    tg2 = FakeTelegram()  # a fresh process: new Application, same database
    app2 = build_app(tg2, tmp_path / "restarted")
    await app2.initialize()
    try:
        await process_queue(app2.bot)
    finally:
        await app2.shutdown()
    second_run = [int(p["chat_id"]) for p in tg2.sent("copyMessage")]
    assert sorted(first_run + second_run) == [41, 42, 43, 44, 45]  # each exactly once
    assert "Delivered: <b>5</b> / <b>5</b>" in tg2.sent("sendMessage")[-1]["text"]


async def test_broadcast_can_be_cancelled(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await _queue_broadcast(app, (41, 42, 43))
    await process_queue(app.bot, max_messages=1)
    await click(app, OWNER_ID, "broadcast.cancel:1")
    assert tg.sent("answerCallbackQuery")[-1]["text"] == "Broadcast cancelled ✖️"
    assert "Broadcast #1 cancelled" in tg.sent("editMessageText")[-1]["text"]

    await process_queue(app.bot)
    assert len(tg.sent("copyMessage")) == 1  # nothing sent after cancelling
    await click(app, OWNER_ID, "broadcast.cancel:1")
    assert "already finished" in tg.sent("answerCallbackQuery")[-1]["text"]


async def test_broadcast_queue_job_runs_on_start(bot: tuple[App, FakeTelegram]) -> None:
    app, _ = bot
    assert app.job_queue is not None
    await app.start()
    try:
        assert len(app.job_queue.get_jobs_by_name("broadcast.queue")) == 1
    finally:
        await app.stop()


async def test_flood_protection(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    burst = get_settings().throttle_burst
    for _ in range(burst + 5):
        await send(app, 42, "/start")
    texts = [p["text"] for p in tg.sent("sendMessage")]
    assert texts.count("Welcome...") == burst
    assert sum("too fast" in text for text in texts) == 1  # warned once, then silence

    tg.reset()
    for _ in range(burst + 5):  # the owner is never throttled
        await send(app, OWNER_ID, "/start")
    assert len(tg.sent("sendMessage")) == burst + 5


async def test_maintenance_mode(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    await click(app, OWNER_ID, "maintenance.toggle")
    assert "Status: <b>ON 🔴</b>" in tg.sent("editMessageText")[-1]["text"]

    tg.reset()
    await send(app, 42, "/start")
    await send(app, 42, "/start")
    assert [p["text"] for p in tg.sent("sendMessage")] == [
        "🛠 The bot is under maintenance. Please try again later."  # once per minute
    ]
    await click(app, 42, "settings.menu")
    assert "maintenance" in tg.sent("answerCallbackQuery")[-1]["text"]

    tg.reset()
    await send(app, OWNER_ID, "/start")  # admins keep working
    assert tg.sent("sendMessage")[-1]["text"] == "Welcome..."

    await click(app, 42, "maintenance.toggle")  # users can't switch it off
    await click(app, OWNER_ID, "maintenance.toggle")
    tg.reset()
    await send(app, 42, "/start")
    assert tg.sent("sendMessage")[-1]["text"] == "Welcome..."


async def test_stats_screen(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    for uid in (42, 43):
        await send(app, uid, "/start")
    await click(app, OWNER_ID, "stats.menu")
    text = tg.sent("editMessageText")[-1]["text"]
    assert "Users: <b>3</b>" in text  # owner + 2 users (the click registered the owner)
    assert "Active (24h / 7d): <b>3</b> / <b>3</b>" in text

    await click(app, 42, "stats.menu")  # plain user: denied
    assert "permission" in tg.sent("answerCallbackQuery")[-1]["text"]


async def test_backup_now_sends_a_restorable_sqlite_copy(
    bot: tuple[App, FakeTelegram], tmp_path: Path
) -> None:
    app, tg = bot
    await send(app, 42, "/start")
    await click(app, OWNER_ID, "backup.now")

    (document,) = tg.sent("sendDocument")
    assert "Database backup" in document["caption"]
    restored = tmp_path / "restored.db"
    restored.write_bytes(gzip.decompress(tg.files[-1]))
    with sqlite3.connect(restored) as conn:
        assert conn.execute("select count(*) from users").fetchone()[0] == 2

    tg.reset()
    await click(app, 42, "backup.now")  # only the owner may download all user data
    assert tg.sent("sendDocument") == []


async def test_daily_backup_job_is_scheduled(bot: tuple[App, FakeTelegram]) -> None:
    app, _ = bot
    assert app.job_queue is not None
    await app.start()
    try:
        (job,) = app.job_queue.get_jobs_by_name("backup.daily")
        assert job.next_t is not None and (job.next_t.hour, job.next_t.minute) == (3, 0)
    finally:
        await app.stop()


async def test_idle_conversation_expires(bot: tuple[App, FakeTelegram]) -> None:
    app, tg = bot
    assert app.job_queue is not None
    await app.start()  # real job queue: timeouts are scheduled jobs
    try:
        await send(app, 42, "/start")
        await click(app, OWNER_ID, "ban.menu")
        (timeout_job,) = app.job_queue.get_jobs_by_name("_trigger_timeout")
        await timeout_job.run(app)  # fire now instead of waiting 10 minutes
        assert "Session expired" in tg.sent("sendMessage")[-1]["text"]

        tg.reset()
        await send(app, OWNER_ID, "42")  # would have been the ban target
        assert tg.calls == []
        assert not (await _user_row(42)).is_banned
    finally:
        await app.stop()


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

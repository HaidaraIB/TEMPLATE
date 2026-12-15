import os
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

# Settings are read once (lru_cache) — set a test environment before any bot import.
_TMP = Path(tempfile.mkdtemp(prefix="bot-tests-"))
os.environ.update(
    BOT_TOKEN="123456:TEST-TOKEN",
    OWNER_ID="1",
    DATA_DIR=str(_TMP),
    DATABASE_URL=f"sqlite+aiosqlite:///{(_TMP / 'test.db').as_posix()}",
    JOBS_DATABASE_URL=f"sqlite:///{(_TMP / 'jobs.db').as_posix()}",
    DEFAULT_LANGUAGE="en",
)

from telegram.ext import ApplicationBuilder, ContextTypes  # noqa: E402

from bot.core import db  # noqa: E402
from bot.core.context import BotContext  # noqa: E402
from bot.models import Base  # noqa: E402

OWNER_ID = 1


@pytest.fixture
async def database(tmp_path: Path) -> AsyncIterator[None]:
    """Fresh SQLite DB per test, bound to `session_scope()`."""
    engine = db.init_engine(f"sqlite+aiosqlite:///{(tmp_path / 'db.sqlite').as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest.fixture
def context() -> BotContext:
    """A real BotContext (no network) for user id 42 in a private chat."""
    app = (
        ApplicationBuilder()
        .token("123456:TEST")
        .context_types(ContextTypes(context=BotContext))
        .build()
    )
    return BotContext(app, chat_id=42, user_id=42)


def make_update(
    *, user_id: int = 42, chat_type: str = "private", callback_data: str | None = None
) -> Any:
    """Duck-typed Update with just the attributes our code reads."""
    query = (
        SimpleNamespace(data=callback_data, answer=AsyncMock(), edit_message_text=AsyncMock())
        if callback_data is not None
        else None
    )
    return SimpleNamespace(
        effective_user=SimpleNamespace(
            id=user_id, is_bot=False, full_name=f"User {user_id}", username=f"u{user_id}"
        ),
        effective_chat=SimpleNamespace(id=user_id, type=chat_type),
        effective_message=SimpleNamespace(reply_text=AsyncMock()),
        callback_query=query,
        message=None,
        my_chat_member=None,
    )

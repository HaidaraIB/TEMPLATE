# Telegram Bot Template

A production-ready starting point for Telegram bots, built on
[python-telegram-bot](https://python-telegram-bot.org) 22 and async SQLAlchemy 2.0.

Out of the box you get:

- **Admin panel** with an owner and admins who hold **granular permissions**
- **Broadcast** of any message type (text, media, polls, stickers…) to everyone, users,
  admins, a list of IDs, or a channel/group, with a delivery report and flood control
- **Force-join**: users must join your channels/groups before they can use the bot
- **Ban / unban**, **Excel export of users**, an **ID finder** for users, bots, groups and channels
- **Multi-language UI** (Arabic and English included), with each user's choice saved
- Persistent conversations (they survive restarts), a job queue, error reports to a Telegram channel
- SQLite out of the box, PostgreSQL with one env var, migrations applied automatically
- Docker, CI, type-checked (`mypy`), linted (`ruff`), and tested end-to-end without network

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env                                 # set BOT_TOKEN and OWNER_ID
python -m bot
```

Open your bot, send `/start` (user view) and `/admin` (admin panel).

### Docker

```bash
cp .env.example .env
docker compose up -d --build                       # SQLite, stored in a named volume
# PostgreSQL: set DATABASE_URL=postgresql+asyncpg://bot:bot@db:5432/bot in .env, then
docker compose --profile postgres up -d --build
```

## Configuration

All settings are environment variables (or `.env`), validated at startup by `bot/config.py`.

| Variable            | Required | Default                              | Purpose                                            |
|---------------------|----------|--------------------------------------|----------------------------------------------------|
| `BOT_TOKEN`         | yes      |                                      | Token from @BotFather                              |
| `OWNER_ID`          | yes      |                                      | Your Telegram user ID: full access, always admin   |
| `ERRORS_CHANNEL`    |          | —                                    | Chat ID that receives error tracebacks             |
| `DATABASE_URL`      |          | `sqlite+aiosqlite:///data/bot.db`    | Any async SQLAlchemy URL                           |
| `JOBS_DATABASE_URL` |          | `sqlite:///data/jobs.sqlite3`        | Persistent job-queue store (sync URL)              |
| `DEFAULT_LANGUAGE`  |          | `ar`                                 | Language of new users (`ar`, `en`)                 |
| `DATA_DIR`          |          | `data`                               | Persistence, logs, sessions                        |
| `LOG_LEVEL`         |          | `INFO`                               |                                                    |
| `API_ID`/`API_HASH` |          | —                                    | Enables the optional MTProto client (see below)    |

---

## Architecture

```
bot/
├── __main__.py        entry point: migrate DB, start polling
├── app.py             composition root: builds the Application, FEATURES list
├── config.py          typed settings
├── core/              framework code, no business logic
│   ├── context.py     BotContext: context.db_user, context.lang, context.t(), context.can()
│   ├── middleware.py  loads/registers the user before every update, drops banned users
│   ├── guards.py      @guard(...) access control
│   ├── db.py          async engine + session_scope() unit of work
│   ├── i18n.py        t(lang, key, **kwargs) over bot/locales/*.json
│   ├── keyboards.py   menu(), button(), grid(), pickers, RequestId registry
│   ├── callbacks.py   pattern(), with_arg(), arg_pattern(), get_arg()
│   ├── menu.py        home menus assembled from features
│   ├── feature.py     the Feature contract
│   └── errors.py, formatting.py, input.py, mtproto.py
├── models/            SQLAlchemy models (typed Mapped[] columns)
├── repositories/      all DB queries, one class per aggregate
├── features/          one package per feature, all with the same shape
│   └── <feature>/
│       ├── __init__.py   feature = Feature(name, handlers, gates, user_menu, admin_menu)
│       ├── callbacks.py  class CB(StrEnum): every callback_data string
│       ├── keyboards.py  markup builders
│       ├── handlers.py   thin handlers + handler registration
│       └── service.py    business logic, only when there is some
└── locales/           ar.json, en.json
migrations/            Alembic (autogenerate-ready)
tests/                 unit + end-to-end tests (fake Telegram transport)
```

### Request lifecycle

```mermaid
flowchart LR
    U[Update] --> L["user loader<br/>(group -100)"]
    L -->|banned| X[dropped]
    L --> G["feature gates<br/>(e.g. force-join, group -99)"]
    G -->|not joined| P[join prompt]
    G --> H["feature handlers<br/>(group 0, FEATURES order)"]
    H --> GU["@guard<br/>private / admin / owner / permission"]
    GU --> S[service] --> R[repository] --> DB[(database)]
```

1. **User loader** (`core/middleware.py`) registers new users (private chats only), refreshes
   their name and username, and puts the DB row on `context.db_user` with permissions eager-loaded.
   It drops banned users silently.
2. **Gates** are checks that features contribute and that run before any handler. Force-join
   is one.
3. **Handlers** are guarded by `@guard`, which reads the already-loaded context (no DB call),
   so the owner always passes and admins need the specific `Permission`.
4. Handlers stay thin: they parse the update, call a **service** or **repository** inside
   `session_scope()`, and render a reply with `context.t()` and a keyboard builder.

### Conventions

| Thing              | Rule                                                                                   |
|--------------------|----------------------------------------------------------------------------------------|
| Callback data      | `"<feature>.<action>"` in the feature's `CB` enum; arguments via `with_arg(CB.X, id)`  |
| Text               | Never hard-coded: `context.t("area.key")`, buttons are `area.btn_name`                 |
| User input in HTML | Always `html.escape()` (parse mode is HTML)                                            |
| Menus              | `menu(context, rows, back=CB.MENU, home=Home.ADMIN)` adds Back/Home rows consistently  |
| Access             | `@guard(...)` on every handler; never `if user_id == ...` checks                        |
| DB                 | `async with session_scope() as s:` + a repository; commits on success, rolls back + re-raises on error |
| Conversations      | States are an `IntEnum`; `fallbacks=[..., *fallbacks()]`; `name=` + `persistent=True` |
| `user_data` keys   | `"<feature>.<name>"`, store only plain values (they're pickled)                         |

---

## How to…

### Add a feature

1. Copy `bot/features/_example` to `bot/features/<name>` and rename the `example.` prefixes
   in `callbacks.py`.
2. Add your texts to **every** file in `bot/locales/` (the tests fail if one is missing).
3. Write handlers: decorate with `@guard(...)`, use `context.t()`, use `menu()` for keyboards.
4. Declare the feature in `__init__.py`: `handlers`, and `user_menu` / `admin_menu` items
   for a home-screen button.
5. Add it to `FEATURES` in `bot/app.py` (before `home`, conversations before plain handlers).

### Add an admin permission

Add a member to `Permission` in `bot/models/enums.py` and a `perm.<value>` key to each
locale. No migration is needed. It shows up in the permission editor right away; use it with
`@guard(permission=Permission.NEW)` and `MenuItem(..., Permission.NEW)`.

### Add a language

Add a member to `Language` (`FRENCH = "fr"`) and create `bot/locales/fr.json` with every key.
It appears in the language picker automatically.

### Change the database schema

```bash
# edit bot/models/...
alembic revision --autogenerate -m "add orders table"
# review migrations/versions/<new file>; it's applied on the next start
```

Import new model modules in `bot/models/__init__.py` so autogenerate sees them.

### Use MTProto (Telethon)

`pip install -e ".[mtproto]"`, set `API_ID`/`API_HASH`, then in a handler:
`from bot.core import mtproto; client = mtproto.get_client()`.

---

## Development

```bash
pip install -e ".[postgres]" pytest pytest-asyncio ruff mypy pre-commit
pre-commit install
ruff check . && ruff format --check . && mypy && pytest
```

`tests/test_flows.py` runs real `Update` JSON through the full application with a fake
Telegram transport (`tests/fake_telegram.py`). Use it as the pattern for testing new features.

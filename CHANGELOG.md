# Changelog

All notable changes to this template. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Upgrading a bot built on an older version: pull the changes, then start the bot as usual.
Database migrations run automatically on startup.

## [2.3.1] - 2026-12-15

### Added
- `python -m bot check`: deploy preflight that validates settings, applies migrations and
  builds the app without contacting Telegram.
- CI builds the Docker image and runs the preflight inside it on SQLite and PostgreSQL, so
  base-image updates are tested for real.

### Changed
- Dependabot no longer proposes new Python versions or major PostgreSQL versions; both need a
  planned upgrade (a major Postgres version can't read the previous data volume).

## [2.3.0] - 2026-12-15

### Added
- `python -m bot new-feature <name> [--admin]` generates a feature from `features/_example`:
  package, callbacks, keyboards, handlers, locale keys in every language, and registration in
  `FEATURES`. Everything is validated before anything is written.
- Security scanning: `pip-audit` runs in CI on every push and weekly; Dependabot opens weekly
  update PRs for Python packages, GitHub Actions and Docker images.
- `LICENSE` (proprietary) and this changelog.

### Changed
- `python -m bot` is now a small CLI; without arguments it still starts the bot.

## [2.2.0] - 2026-12-15

### Added
- Durable broadcasts: queued in the database, live progress message with a Cancel button,
  resume after a restart without sending twice. Migration `0003`.
- Flood protection: per-user rate limit before any database work (`THROTTLE_RATE`,
  `THROTTLE_BURST`); the owner is exempt.
- Maintenance mode (owner only): users get a short notice, admins keep working.

## [2.1.0] - 2026-12-15

### Added
- Statistics screen (`View Statistics` permission): users, new and active users (24h / 7d),
  reachable, blocked, banned, admins.
- Tracking of users who block the bot; broadcasts skip them. Migration `0002`.
- Daily SQLite backups sent to Telegram (`BACKUP_*` settings) and an owner-only "Backup now".
- Conversations expire after 10 minutes of inactivity.
- Excel export: "Blocked Bot" and "Last Seen" columns.

### Fixed
- The persistent job store was the default and silently prevented conversation timeouts; it's
  now opt-in (`PERSISTENT_JOBSTORE`).
- The force-join gate no longer messages users who just blocked the bot.
- Datetimes are always timezone-aware UTC (SQLite dropped the timezone).

## [2.0.0] - 2026-12-15

Complete rewrite into a layered, typed, tested framework. Not backwards compatible with 1.x.

### Added
- `bot/` package: typed settings, async SQLAlchemy 2.0 with repositories, Alembic migrations
  applied on startup, user-loader middleware, `@guard` access control, JSON translations,
  one shape for every feature.
- Broadcast of any message type via `copy_message`, with rate limiting and a delivery report.
- Docker and docker-compose (SQLite or PostgreSQL), GitHub Actions CI, pre-commit, README.
- Unit and end-to-end tests with a fake Telegram transport.

### Changed
- Dependencies updated to current releases (python-telegram-bot 22.8, SQLAlchemy 2.1, …).

### Fixed
- Database errors were silently swallowed, so failed writes looked successful.
- Crashes in the force-join "verify" button and when adding a force-join chat by link.
- Re-adding an existing admin silently failed.
- User names were not escaped in HTML messages.

## [1.0.0] - 2024

The original template: python-telegram-bot with admins, permissions, broadcast, force-join,
ban, users export and an ID finder.

[2.3.1]: https://github.com/HaidaraIB/TEMPLATE/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/HaidaraIB/TEMPLATE/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/HaidaraIB/TEMPLATE/compare/v2.1.0...v2.2.0
[2.1.0]: https://github.com/HaidaraIB/TEMPLATE/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/HaidaraIB/TEMPLATE/compare/v1.0.0...v2.0.0

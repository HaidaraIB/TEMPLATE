from enum import StrEnum


class Language(StrEnum):
    """Value = locale file name in `bot/locales/`. DB stores the member name."""

    ARABIC = "ar"
    ENGLISH = "en"


class Permission(StrEnum):
    """Granular admin permissions. The owner implicitly has all of them.

    Adding a member needs no migration (stored as a plain string column);
    add a `perm.<value>` key to every locale file.
    """

    VIEW_STATS = "view_stats"
    BAN_USERS = "ban_users"
    BROADCAST = "broadcast"
    MANAGE_FORCE_JOIN = "manage_force_join"
    VIEW_IDS = "view_ids"
    MANAGE_USERS = "manage_users"

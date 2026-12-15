from collections.abc import Sequence
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from bot.core.formatting import format_datetime
from bot.core.i18n import t
from bot.models import Language, User

COLUMNS = (  # (header key, width)
    ("users.xlsx_user_id", 15),
    ("users.xlsx_username", 20),
    ("users.xlsx_name", 25),
    ("users.xlsx_language", 15),
    ("users.xlsx_is_admin", 12),
    ("users.xlsx_is_banned", 12),
    ("users.xlsx_created_at", 20),
    ("users.xlsx_blocked", 12),
    ("users.xlsx_last_seen", 20),
)


def build_users_workbook(users: Sequence[User], lang: Language) -> bytes:
    """CPU-bound: call through `asyncio.to_thread`."""
    yes, no = t(lang, "common.yes"), t(lang, "common.no")
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Users"
    ws.append([t(lang, key) for key, _ in COLUMNS])

    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for index, (_, width) in enumerate(COLUMNS):
        ws.column_dimensions[chr(ord("A") + index)].width = width

    for user in users:
        ws.append(
            [
                user.user_id,
                f"@{user.username}" if user.username else t(lang, "common.na"),
                user.name,
                t(lang, f"lang.{user.lang.value}"),
                yes if user.is_admin else no,
                yes if user.is_banned else no,
                format_datetime(user.created_at),
                yes if user.has_blocked_bot else no,
                format_datetime(user.last_seen_at) if user.last_seen_at else t(lang, "common.na"),
            ]
        )

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()

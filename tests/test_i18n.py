import re
from pathlib import Path

import pytest

from bot.core.i18n import catalog, t
from bot.models import Language, Permission

PLACEHOLDER = re.compile(r"{(\w+)}")
BOT_DIR = Path(__file__).resolve().parent.parent / "bot"


def test_all_locales_have_the_same_keys() -> None:
    reference = set(catalog(Language.ENGLISH))
    for lang in Language:
        assert set(catalog(lang)) == reference, lang


def test_placeholders_match_across_locales() -> None:
    for key, text in catalog(Language.ENGLISH).items():
        expected = set(PLACEHOLDER.findall(text))
        for lang in Language:
            assert set(PLACEHOLDER.findall(catalog(lang)[key])) == expected, (lang, key)


@pytest.mark.parametrize("lang", list(Language))
def test_every_enum_member_is_translated(lang: Language) -> None:
    for permission in Permission:
        t(lang, f"perm.{permission.value}")
    for language in Language:
        t(lang, f"lang.{language.value}")


def test_every_literal_key_used_in_code_exists() -> None:
    keys = set(catalog(Language.ENGLISH))
    used = set()
    for path in BOT_DIR.rglob("*.py"):
        used |= set(re.findall(r'\bt\(\s*"([a-z_]+\.[a-z_]+)"', path.read_text("utf-8")))
        used |= set(re.findall(r'MenuItem\(\s*"([a-z_]+\.[a-z_]+)"', path.read_text("utf-8")))
    assert used, "regex found nothing; did the call style change?"
    assert used - keys == set()


def test_formatting() -> None:
    assert "Delivered: <b>3</b>" in t(
        Language.ENGLISH, "broadcast.finished", id=1, total=4, sent=3, failed=1, blocked=1
    )

"""Translations: one flat JSON file per `Language` in `bot/locales/`.

Keys are dotted: `<area>.<name>`, buttons are `<area>.btn_<name>`.
`tests/test_i18n.py` guarantees every locale has the same keys.
"""

import json
from functools import cache
from pathlib import Path

from bot.models.enums import Language

LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"


@cache
def catalog(lang: Language) -> dict[str, str]:
    data: dict[str, str] = json.loads((LOCALES_DIR / f"{lang.value}.json").read_text("utf-8"))
    return data


def t(lang: Language, key: str, /, **kwargs: object) -> str:
    """Translate `key`. Missing keys raise KeyError on purpose (caught by tests)."""
    text = catalog(lang)[key]
    return text.format(**kwargs) if kwargs else text

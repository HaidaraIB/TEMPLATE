from enum import StrEnum


class CB(StrEnum):
    MENU = "settings.menu"
    LANGUAGE = "settings.lang"
    SET_LANGUAGE = "settings.set_lang"  # + ":<language code>"

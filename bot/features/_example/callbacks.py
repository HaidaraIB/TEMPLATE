from enum import StrEnum


class CB(StrEnum):
    """Every callback_data string of this feature. Prefix = feature name, so no clashes."""

    MENU = "example.menu"
    ASK = "example.ask"

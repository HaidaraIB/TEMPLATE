from enum import StrEnum


class CB(StrEnum):
    VERIFY = "force_join.verify"
    MENU = "force_join.menu"
    ADD = "force_join.add"
    SHOW = "force_join.show"
    REMOVE = "force_join.remove"
    REMOVE_ONE = "force_join.remove_one"  # + ":<row id>"

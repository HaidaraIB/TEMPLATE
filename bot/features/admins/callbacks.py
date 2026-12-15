from enum import StrEnum


class CB(StrEnum):
    MENU = "admins.menu"
    SHOW = "admins.show"
    ADD = "admins.add"
    ADD_TOGGLE = "admins.add_toggle"  # + ":<permission>"
    ADD_SAVE = "admins.add_save"
    REMOVE = "admins.remove"
    REMOVE_ONE = "admins.remove_one"  # + ":<user_id>"
    EDIT = "admins.edit"
    EDIT_ONE = "admins.edit_one"  # + ":<user_id>"
    EDIT_TOGGLE = "admins.edit_toggle"  # + ":<user_id>:<permission>"

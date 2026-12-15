from enum import StrEnum


class CB(StrEnum):
    MENU = "broadcast.menu"
    AUDIENCE = "broadcast.audience"  # back to the audience picker
    EVERYONE = "broadcast.everyone"
    ALL_USERS = "broadcast.all_users"
    ALL_ADMINS = "broadcast.all_admins"
    SPECIFIC_USERS = "broadcast.specific_users"
    CHANNEL_OR_GROUP = "broadcast.channel_or_group"
    CANCEL = "broadcast.cancel"  # + ":<broadcast id>"

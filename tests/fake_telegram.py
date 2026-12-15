"""A fake Bot API transport: records every call and returns minimal valid results."""

import itertools
import json
from typing import Any

from telegram.request import BaseRequest, RequestData

BOT_USER = {"id": 999, "is_bot": True, "first_name": "Bot", "username": "test_bot"}


class FakeTelegram(BaseRequest):
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.member_status: dict[int, str] = {}  # chat_id -> status for getChatMember
        self.blocked_by: set[int] = set()  # chats that answer 403 "bot was blocked"
        self.files: list[bytes] = []  # uploaded file contents (sendDocument, ...)
        self._ids = itertools.count(1000)

    # -- BaseRequest ----------------------------------------------------------

    async def initialize(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass

    @property
    def read_timeout(self) -> float:
        return 1.0

    async def do_request(
        self, url: str, method: str, request_data: RequestData | None = None, **_: Any
    ) -> tuple[int, bytes]:
        endpoint = url.rsplit("/", 1)[-1]
        params = request_data.parameters if request_data else {}
        self.calls.append((endpoint, params))
        if request_data and request_data.contains_files:
            self.files += [part[1] for part in request_data.multipart_data.values()]
        if int(params.get("chat_id", 0)) in self.blocked_by:
            error = {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked"}
            return 403, json.dumps(error).encode()
        return 200, json.dumps({"ok": True, "result": self._result(endpoint, params)}).encode()

    # -- helpers --------------------------------------------------------------

    def _message(self, chat_id: int) -> dict[str, Any]:
        return {
            "message_id": next(self._ids),
            "date": 0,
            "chat": {"id": chat_id, "type": "private"},
            "from": BOT_USER,
            "text": "x",
        }

    def _result(self, endpoint: str, p: dict[str, Any]) -> Any:
        chat_id = int(p.get("chat_id", 0))
        match endpoint:
            case "getMe":
                return BOT_USER | {
                    "can_join_groups": True,
                    "can_read_all_group_messages": False,
                    "supports_inline_queries": False,
                }
            case "sendMessage" | "editMessageText" | "editMessageReplyMarkup" | "sendDocument":
                return self._message(chat_id)
            case "copyMessage":
                return {"message_id": next(self._ids)}
            case "getChat":
                return {
                    "id": chat_id,
                    "type": "private",
                    "first_name": f"User{chat_id}",
                    "accent_color_id": 0,
                    "max_reaction_count": 0,
                    "accepted_gift_types": {
                        "unlimited_gifts": False,
                        "limited_gifts": False,
                        "unique_gifts": False,
                        "premium_subscription": False,
                        "gifts_from_channels": False,
                    },
                }
            case "getChatMember":
                return {
                    "status": self.member_status.get(chat_id, "member"),
                    "user": {"id": int(p["user_id"]), "is_bot": False, "first_name": "U"},
                }
            case _:
                return True  # answerCallbackQuery, setMyCommands, deleteMessage, ...

    def sent(self, endpoint: str) -> list[dict[str, Any]]:
        return [p for e, p in self.calls if e == endpoint]

    def texts(self) -> list[str]:
        return [str(p.get("text")) for e, p in self.calls if "text" in p]

    def reset(self) -> None:
        self.calls.clear()

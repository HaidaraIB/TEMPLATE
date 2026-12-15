from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import ForceJoinChat


class ForceJoinChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def all(self) -> Sequence[ForceJoinChat]:
        return (await self.session.scalars(select(ForceJoinChat).order_by(ForceJoinChat.id))).all()

    async def get(self, id_: int) -> ForceJoinChat | None:
        return await self.session.get(ForceJoinChat, id_)

    async def upsert(self, chat_id: int, *, link: str, title: str | None) -> ForceJoinChat:
        chat = await self.session.scalar(
            select(ForceJoinChat).where(ForceJoinChat.chat_id == chat_id)
        )
        if chat is None:
            chat = ForceJoinChat(chat_id=chat_id, chat_link=link, chat_title=title)
            self.session.add(chat)
        else:
            chat.chat_link, chat.chat_title = link, title
        await self.session.flush()
        return chat

    async def delete(self, id_: int) -> bool:
        chat = await self.get(id_)
        if chat is None:
            return False
        await self.session.delete(chat)
        await self.session.flush()
        return True

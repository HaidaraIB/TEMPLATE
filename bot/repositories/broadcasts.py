from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import Broadcast, BroadcastRecipient, BroadcastStatus, DeliveryStatus

INSERT_CHUNK = 5_000


@dataclass(frozen=True, slots=True)
class BroadcastProgress:
    total: int
    sent: int
    failed: int
    blocked: int

    @property
    def done(self) -> int:
        return self.sent + self.failed + self.blocked


class BroadcastRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        created_by: int,
        from_chat_id: int,
        message_id: int,
        report_chat_id: int,
        recipients: Iterable[int],
    ) -> Broadcast:
        broadcast = Broadcast(
            created_by=created_by,
            from_chat_id=from_chat_id,
            message_id=message_id,
            report_chat_id=report_chat_id,
            status=BroadcastStatus.RUNNING,
        )
        self.session.add(broadcast)
        await self.session.flush()
        rows = [{"broadcast_id": broadcast.id, "chat_id": c} for c in dict.fromkeys(recipients)]
        for i in range(0, len(rows), INSERT_CHUNK):
            await self.session.execute(insert(BroadcastRecipient), rows[i : i + INSERT_CHUNK])
        return broadcast

    async def get(self, broadcast_id: int) -> Broadcast | None:
        return await self.session.get(Broadcast, broadcast_id)

    async def running(self) -> Sequence[Broadcast]:
        stmt = select(Broadcast).where(Broadcast.status == BroadcastStatus.RUNNING)
        return (await self.session.scalars(stmt.order_by(Broadcast.id))).all()

    async def next_pending(self, broadcast_id: int, limit: int) -> list[int]:
        stmt = (
            select(BroadcastRecipient.chat_id)
            .where(
                BroadcastRecipient.broadcast_id == broadcast_id,
                BroadcastRecipient.status == DeliveryStatus.PENDING,
            )
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def set_delivery(self, broadcast_id: int, chat_id: int, status: DeliveryStatus) -> None:
        await self.session.execute(
            update(BroadcastRecipient)
            .where(
                BroadcastRecipient.broadcast_id == broadcast_id,
                BroadcastRecipient.chat_id == chat_id,
            )
            .values(status=status)
        )

    async def progress(self, broadcast_id: int) -> BroadcastProgress:
        rows = await self.session.execute(
            select(BroadcastRecipient.status, func.count())
            .where(BroadcastRecipient.broadcast_id == broadcast_id)
            .group_by(BroadcastRecipient.status)
        )
        counts: dict[DeliveryStatus, int] = {status: n for status, n in rows}
        return BroadcastProgress(
            total=sum(counts.values()),
            sent=counts.get(DeliveryStatus.SENT, 0),
            failed=counts.get(DeliveryStatus.FAILED, 0),
            blocked=counts.get(DeliveryStatus.BLOCKED, 0),
        )

    @staticmethod
    def finish(broadcast: Broadcast, status: BroadcastStatus, now: datetime) -> None:
        broadcast.status = status
        broadcast.finished_at = now

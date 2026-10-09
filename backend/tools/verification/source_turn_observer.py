"""Bounded-fixture permission reads that do not block the ASGI event loop."""

from __future__ import annotations

import asyncio
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine


async def read_running_turn(
    engine: Engine, turn: UUID, owner: UUID, provider: str
) -> str:
    def read() -> tuple[object, object, object, object]:
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT owner_user_id,purpose,provider,state "
                    "FROM gmi.source_turns WHERE request_id=:id"
                ),
                {"id": turn},
            ).one()
        return row[0], row[1], row[2], row[3]

    # Keep the real permission assertion before synthetic IO. The verifier's
    # own database latency must not stall the ASGI loop being measured.
    persisted_owner, purpose, persisted_provider, state = await asyncio.to_thread(read)
    assert persisted_owner == owner and state == "running"
    assert persisted_provider == provider
    assert isinstance(purpose, str)
    return purpose

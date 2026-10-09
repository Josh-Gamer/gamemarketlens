"""The native verifier must observe source IO without blocking the ASGI loop."""

from __future__ import annotations

import asyncio
import threading
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from tools.verification.source_turn_observer import read_running_turn


@pytest.mark.parametrize("fault", [None, "owner", "state", "provider", "database"])
def test_source_observer_yields_without_bypassing_permission(fault: str | None) -> None:
    owner, turn = uuid4(), uuid4()
    started, release = threading.Event(), threading.Event()
    loop_thread = threading.get_ident()
    connection, engine = MagicMock(), MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    row = (
        uuid4() if fault == "owner" else owner,
        "report",
        "itad" if fault == "provider" else "igdb",
        "waiting" if fault == "state" else "running",
    )

    def query(*args: object, **kwargs: object) -> MagicMock:
        assert threading.get_ident() != loop_thread
        started.set()
        assert release.wait(2), "The async test must release its blocked observer."
        if fault == "database":
            raise RuntimeError("synthetic observer failure")
        result = MagicMock()
        result.one.return_value = row
        return result

    connection.execute.side_effect = query

    async def run() -> None:
        pending = asyncio.create_task(read_running_turn(engine, turn, owner, "igdb"))
        try:
            # This task must resume while the worker remains inside query().
            assert await asyncio.wait_for(asyncio.to_thread(started.wait, 1), 1.5)
            assert not pending.done()
            release.set()
            if fault is None:
                assert await pending == "report"
            else:
                error = RuntimeError if fault == "database" else AssertionError
                with pytest.raises(error):
                    await pending
            engine.connect.return_value.__exit__.assert_called_once()
            connection.execute.assert_called_once()
            assert connection.execute.call_args.args[1] == {"id": turn}
        finally:
            release.set()
            await asyncio.gather(pending, return_exceptions=True)

    asyncio.run(run())

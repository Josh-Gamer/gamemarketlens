"""Non-invasive transaction assertion for concurrent synthetic model boundaries.

The original global lock-acquisition probe remains in serial pipeline checks.
This observer follows one operation through copied worker contexts, so a separate
owner or heartbeat transaction cannot be mistaken for its model caller.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import Pool

_FLOW: ContextVar["TransactionFlow | None"] = ContextVar(
    "synthetic_model_transaction_flow", default=None
)
_MARKER = "gml_synthetic_model_transaction_flow"


class TransactionFlow:
    def __init__(self) -> None:
        self.lock = Lock()
        self.active: dict[int, Connection] = {}
        self.checks = 0

    def require_idle(self) -> None:
        with self.lock:
            assert not any(
                connection.in_transaction() for connection in self.active.values()
            ), "Model caller retained a database transaction."
            self.checks += 1


@contextmanager
def product_transaction_flow() -> Iterator[TransactionFlow]:
    assert _FLOW.get() is None, "Nested synthetic operation observer."
    flow = TransactionFlow()
    token = _FLOW.set(flow)
    try:
        yield flow
    finally:
        _FLOW.reset(token)


def require_no_model_transaction() -> None:
    flow = _FLOW.get()
    assert flow is not None, "Model boundary has no operation observer."
    flow.require_idle()


@contextmanager
def observe_model_transactions() -> Iterator[None]:
    def begun(connection: Connection) -> None:
        flow = _FLOW.get()
        if flow is not None:
            marker = connection.info.get(_MARKER)
            assert marker is None or marker == (flow, id(connection))
            connection.info[_MARKER] = (flow, id(connection))
            with flow.lock:
                flow.active[id(connection)] = connection

    def returned(dbapi_connection: object, record: Any) -> None:
        marker = record.info.pop(_MARKER, None)
        if marker is not None:
            flow, identity = marker
            with flow.lock:
                del flow.active[identity]

    # Commit/rollback events precede the driver operation. Keep tracking until
    # actual transaction completion or pool return, never clear at those events.
    listeners = ((Engine, "begin", begun), (Pool, "checkin", returned))
    for target, name, callback in listeners:
        event.listen(target, name, callback)
    try:
        yield
    finally:
        for target, name, callback in listeners:
            event.remove(target, name, callback)

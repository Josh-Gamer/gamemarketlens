"""Private worker endpoint. No sockets, live service or configuration."""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from test_standing_choice_parent import Host
from test_standing_choice_parent import host as host

from game_market_intel.storage.postgresql.standing_history import Unsettled
from tools.standing_choice_link import Custody, Worker
from tools.standing_schedule import Cycle


class End:
    def __init__(self) -> None:
        self.data = b""
        self.done = False
        self.put: Callable[[bytes], None]

    def send_bytes(self, value: bytes) -> None:
        assert not self.done
        self.put(value)

    def recv_bytes(self, maximum: int) -> bytes:
        assert not self.done and 0 < len(self.data) <= maximum
        value, self.data = self.data, b""
        return value

    def poll(self, timeout: float) -> bool:
        return not self.done and bool(self.data)

    def close(self) -> None:
        self.done = True
        self.data = b""


class Link:
    def __init__(self, h: Host, prior: UUID | None = None) -> None:
        self.server = End()
        self.client = End()
        batch = h.pair.batch
        self.error = ""
        self.count = 0
        self.left = 5.0
        self.bridge = Custody(
            h.parent,
            h.cycle,
            h.holder,
            self.server,
            audit=lambda t: batch.owner.get(t.ordinal),
            eligibility=batch.grants.get,
            previous=prior,
            retired=(lambda who: who == prior) if prior else None,
        )
        self.server.put = self.reply
        self.client.put = self.exchange
        worker = Worker(self.client, h.holder, h.cycle, remaining=lambda: self.left)
        self.bound: Cycle = worker.bind(
            lambda t: batch.owner.get(t.ordinal), batch.grants.get
        )

    def exchange(self, data: bytes) -> None:
        self.count += 1
        message = json.loads(data)
        if self.error == "holder":
            message[1] = uuid4().hex
        if self.error == "sequence":
            message[2] += 1
        if self.error == "ledger":
            message[4] = "a" * 64
        if self.error == "task":
            message[6] = str(uuid4())
        if self.error == "profile" and message[5]:
            message[7] = "c" * 64
        self.server.data = json.dumps(message, separators=(",", ":")).encode("ascii")
        self.bridge.once()

    def reply(self, data: bytes) -> None:
        if self.error == "expired":
            self.left = 0
        if self.error == "lost":
            return
        self.client.data = data if self.error != "malformed" else b"[]"


def test_holder_restarts_with_one_custody_parent(host: Host) -> None:
    current = Link(host)
    for n in (1, 2, 3):
        assert host.active(current.bound, n)
        assert host.active(current.bound, n, "after")
    assert host.pair.calls == [2]
    old, host.holder = host.holder, uuid4()
    last = Link(host, old)
    with pytest.raises(Unsettled):
        Link(host, old)
    assert not host.parent._current(old)
    assert host.active(last.bound, 4)
    assert host.active(last.bound, 4, "after")
    assert host.pair.calls == [2, 4]
    assert current.count > 6 and last.count >= 6
    assert host.parent.check(supervisor_alive=True)


@pytest.mark.parametrize(
    "reason",
    ["holder", "sequence", "ledger", "task", "expired", "lost", "malformed", "profile"],
)
def test_bad_transfer_stops_original_without_resending(host: Host, reason: str) -> None:
    start = Link(host)
    assert host.active(start.bound, 1)
    assert host.active(start.bound, 1, "after")
    start.error = reason
    with pytest.raises(Unsettled):
        host.active(start.bound, 2)
    assert start.client.done
    if reason in ("holder", "sequence", "ledger", "task", "profile"):
        assert host.parent.closed
    sent = start.count
    start.error = ""
    with pytest.raises(Unsettled):
        host.active(start.bound, 2)
    assert start.count == sent and not host.pair.calls

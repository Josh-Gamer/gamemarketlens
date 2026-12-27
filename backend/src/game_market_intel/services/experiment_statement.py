"""Compare a worker snapshot with an independent authenticated ledger read.

The first transaction is closed before this reader starts. PostgreSQL hashes
the bodies again in the second transaction. No repeated provider request,
billing reconciliation outside the application, grant or mutation is implied.
"""

from __future__ import annotations

from hashlib import sha256

from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_sequence import Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.storage.postgresql.evaluation_store import Frame, ReceiptFrame


class PanelMarkAppeared(ValueError):
    """Reject a stale snapshot even when the first panel entry appears valid."""


def confirm(
    bridge: Bridge, prior: Snapshot, rows: tuple[ReceiptFrame, ...]
) -> Statement:
    # This statement never authorizes a transition on a different journal.
    auth = bridge.approval
    reg = bridge.registration
    bodies = {(-1, "packet", 0): reg.pack()}
    for part in prior.slices:
        for e in part.entries:
            key = (part.ticket.lane, "entry", e.seq)
            if key in bodies:
                raise ValueError("Duplicate journal position.")
            bodies[key] = e.content

    frames: list[Frame] = []
    for tag, lane, index, metadata, proof in rows:
        body = bodies.pop((lane, tag, index), None)
        if body is None and proof is not None and (lane, tag, index) == (0, "entry", 1):
            last = prior.slices[-1] if prior.slices else None
            if (
                last is not None
                and last.ticket.lane == 0
                and not (last.entries or last.records)
                and metadata.get("ticket") == str(last.ticket.ticket)
                and metadata.get("kind") == "panel"
                and metadata.get("evidence") == last.ticket.binding
                and metadata.get("checksum") == proof
            ):
                raise PanelMarkAppeared("Panel checkpoint changed between reads.")
        if body is None and proof is not None:
            raise ValueError("Unexpected receipt or custody material.")
        if body is not None and sha256(body).hexdigest() != proof:
            raise ValueError("Changed receipt or custody material.")
        frames.append((tag, lane, index, metadata, body))
    if bodies:
        raise ValueError("Missing expected custody material.")

    observed = Snapshot.read(
        reg,
        tuple(frames),
        bridge.policy,
        seal=auth.scope.seal,
        budget=auth.budget,
        day=auth.day,
    )
    if observed != prior:
        raise ValueError("Study changed between transactions.")
    return Statement(
        auth.scope.seal,
        auth.budget,
        auth.day,
        observed.ordinary,
        tuple(row.binding() for part in observed.slices for row in part.records),
    )


def independent(bridge: Bridge, prior: Snapshot) -> Statement:
    bridge.current()
    scope = bridge.approval.scope
    with bridge.factory(scope.owner) as tx:
        rows = tx.evaluation.receipts(scope)
    bridge.current()
    return confirm(bridge, prior, rows)

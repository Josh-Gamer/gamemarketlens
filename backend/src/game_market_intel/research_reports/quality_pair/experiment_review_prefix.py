"""Bound replay of the first four candidate slots. No new source or model call."""

from __future__ import annotations

from dataclasses import dataclass

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .core import encoded
from .experiment_admission import ReviewTransfer
from .experiment_field_review import PROTOCOL
from .experiment_journal import Entry, Journal
from .experiment_protocol import Operation, Receipt
from .experiment_replay import FixedMaterial, Result
from .experiment_stream import Inputs


class Pins(Frozen):
    """Non-text transfer proof in the private pair only. Never a model input."""

    ledger: Hash
    controls: tuple[Hash, Hash, Hash, Hash]
    observations: tuple[Hash, Hash]
    outputs: tuple[Hash, Hash]
    review: Hash


@dataclass(frozen=True, repr=False)
class Prefix:
    pins: Pins
    bodies: tuple[str, str]

    def pack(self, material: bytes) -> bytes:
        return self.pins.model_dump_json().encode() + b"\n" + material

    @classmethod
    def closed(cls, marker: Entry, inputs: Inputs, transfer: ReviewTransfer) -> Prefix:
        """Recover approved normalized observations from the first delivery itself."""
        marker.check()
        header, sep, wire = marker.content.partition(b"\n")
        if marker.kind != "pair" or not sep or len(header) > 1024:
            raise ValueError("Missing private review references.")
        pins = Pins.model_validate_json(header)
        if pins.ledger != transfer.ledger or header != pins.model_dump_json().encode():
            raise ValueError("Foreign or changed review references.")
        from hashlib import sha256

        material = FixedMaterial.restore(wire, sha256(wire).hexdigest(), inputs.spec)
        audit = material.result.audit
        if not audit or not audit.finals or audit.revised:
            raise ValueError("Missing transferred first delivery.")
        wording = encoded(
            {
                r.unit_id: r.draft
                for r in audit.finals[0].readings
                if not r.deterministic
            }
        )
        return cls(pins, (audit.first.ballot.model_dump_json(), wording))

    def project(self, journal: Journal, op: Operation, result: Result) -> Receipt:
        """Bind inherited outcomes at the inputs checkpoint, with no new debit."""
        entry = journal.checkpoints[3]
        n = op.slot.ordinal
        skipped = n in (2, 3)
        idx = 0 if n == 1 else 1
        if (
            entry.worker is None
            or entry.generation is None
            or journal.review_protocol != PROTOCOL
            or len(journal.carried) != 8
            or n not in range(1, 5)
            or skipped != (result.decision == "skipped")
            or not skipped
            and self.pins.outputs[idx] != result.output_sha256
        ):
            raise ValueError("Unverified inherited candidate decision.")
        return Receipt(
            operation=op,
            worker=entry.worker,
            fence=entry.generation,
            at=entry.recorded,
            day=entry.recorded.date(),
            state="settled",
            held=0,
            actual=0,
            observation_sha256=None if skipped else self.pins.observations[idx],
            output_sha256=result.output_sha256,
            decision=result.decision,
            inherited=digest(
                [
                    "closed-review-reference-v1",
                    self.pins.model_dump(mode="json"),
                    str(journal.carried[n + 3]),
                    entry.head,
                ]
            ),
        )

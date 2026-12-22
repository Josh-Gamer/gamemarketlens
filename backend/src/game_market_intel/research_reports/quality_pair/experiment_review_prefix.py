"""Replay approved candidate references without dispatch or a new settlement."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from pydantic import Field

from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .claim_review import Review
from .core import encoded
from .experiment_admission import ReviewTransfer
from .experiment_field_review import KEY_ORDER, PROTOCOL
from .experiment_journal import Entry, Journal
from .experiment_key_order import Recovery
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
    recovery: Hash | None = Field(default=None, exclude_if=lambda v: v is None)


@dataclass(frozen=True, repr=False)
class Prefix:
    pins: Pins
    bodies: tuple[str, str]
    recovery: Recovery | None = None
    recovered: bytes | None = None

    def __post_init__(self) -> None:
        link, body = self.recovery, self.recovered
        if not link:
            if self.pins.recovery is not None or body is not None:
                raise ValueError("Unbound recovered review.")
            return
        if (
            self.pins.recovery != link.key
            or link.protocol != KEY_ORDER
            or type(body) is not bytes
            or not 0 < len(body) <= 1048576
            or sha256(body).hexdigest() != link.product
        ):
            raise ValueError("Different recovered review.")
        try:
            if Review.model_validate_json(body).model_dump_json().encode() == body:
                return
        except ValueError:
            pass
        raise ValueError("Invalid normalized review.")

    def pack(self, material: bytes) -> bytes:
        header = self.pins.model_dump_json().encode()
        if len(header) > 1024:
            raise ValueError("Oversized private review references.")
        return header + b"\n" + material

    @classmethod
    def closed(
        cls,
        marker: Entry,
        inputs: Inputs,
        transfer: ReviewTransfer,
        recovery: Recovery | None = None,
    ) -> Prefix:
        """Recover approved normalized observations from the first delivery itself."""
        marker.check()
        header, sep, wire = marker.content.partition(b"\n")
        if marker.kind != "pair" or not sep or len(header) > 1024:
            raise ValueError("Missing private review references.")
        pins = Pins.model_validate_json(header)
        if pins.ledger != transfer.ledger or header != pins.model_dump_json().encode():
            raise ValueError("Foreign or changed review references.")
        material = FixedMaterial.restore(wire, sha256(wire).hexdigest(), inputs.spec)
        audit = material.result.audit
        if not audit or not audit.finals or audit.revised:
            raise ValueError("Missing transferred first delivery.")
        first = audit.finals[0]
        wording = encoded(
            {r.unit_id: r.draft for r in first.readings if not r.deterministic}
        )
        return cls(
            pins,
            (audit.first.ballot.model_dump_json(), wording),
            recovery,
            first.review.model_dump_json().encode() if recovery else None,
        )

    def project(self, journal: Journal, op: Operation, result: Result) -> Receipt:
        """Bind inherited outcomes at the inputs checkpoint, with no new debit."""
        entry = journal.checkpoints[3]
        n = op.slot.ordinal
        skipped = n in (2, 3)
        recovery = self.recovery
        if (
            entry.worker is None
            or entry.generation is None
            or journal.review_protocol != (KEY_ORDER if recovery else PROTOCOL)
            or journal.recovery_key != self.pins.recovery
            or len(journal.carried) != (9 if recovery else 8)
            or result.input_sha256 != op.input_sha256
            or skipped != (result.decision == "skipped")
        ):
            raise ValueError("Unverified inherited candidate decision.")
        observation = None
        if n == 5 and recovery:
            if (
                journal.carried[-1] != recovery.operation
                or recovery.decision != result.decision
                or recovery.output != result.output_sha256
            ):
                raise ValueError("Recovered review does not match the ruling.")
            observation = recovery.observation
        elif n in (1, 4):
            idx = 0 if n == 1 else 1
            if self.pins.outputs[idx] != result.output_sha256:
                raise ValueError("Unverified inherited candidate decision.")
            observation = self.pins.observations[idx]
        elif not skipped:
            raise ValueError("Unapproved candidate reference.")
        return Receipt(
            operation=op,
            worker=entry.worker,
            fence=entry.generation,
            at=entry.recorded,
            day=entry.recorded.date(),
            state="settled",
            held=0,
            actual=0,
            observation_sha256=observation,
            recovery=self.pins.recovery if n == 5 else None,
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

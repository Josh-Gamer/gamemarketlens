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
from .experiment_admission import RecheckTransfer, ReviewTransfer
from .experiment_field_review import KEY_ORDER, PROTOCOL, SCOPED_REVIEW
from .experiment_journal import Entry, Journal
from .experiment_key_order import Recovery
from .experiment_protocol import Operation, Receipt
from .experiment_replay import FixedMaterial, Result
from .experiment_stream import Inputs


class Extension(Frozen):
    """Five settled answers and one verified skip, no duplicate answer payload."""

    ledger: Hash
    observations: tuple[Hash, Hash, Hash, Hash, Hash]
    outputs: tuple[Hash, Hash, Hash, Hash, Hash]


class Pins(Frozen):
    """Non-text transfer proof in the private pair only. Never a model input."""

    ledger: Hash
    controls: tuple[Hash, Hash, Hash, Hash]
    observations: tuple[Hash, Hash]
    outputs: tuple[Hash, Hash]
    review: Hash
    recovery: Hash | None = Field(default=None, exclude_if=lambda v: v is None)
    extension: Extension | None = Field(default=None, exclude_if=lambda v: v is None)


@dataclass(frozen=True, repr=False)
class Prefix:
    pins: Pins
    bodies: tuple[str, str]
    recovery: Recovery | None = None
    recovered: bytes | None = None
    additional: tuple[str | None, ...] = ()

    def __post_init__(self) -> None:
        link, body = self.recovery, self.recovered
        if self.pins.extension:
            if (
                not link
                or len(self.additional) != 6
                or any(
                    (i == 4) != (body is None) for i, body in enumerate(self.additional)
                )
            ):
                raise ValueError("Incomplete transferred reviews.")
        elif self.additional:
            raise ValueError("Unbound transferred reviews.")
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
        if len(header) > (2048 if self.pins.extension else 1024):
            raise ValueError("Oversized private review references.")
        return header + b"\n" + material

    @classmethod
    def closed(
        cls,
        marker: Entry,
        inputs: Inputs,
        transfer: ReviewTransfer,
        recovery: Recovery | None = None,
        recheck: RecheckTransfer | None = None,
    ) -> Prefix:
        """Recover approved normalized observations from the first delivery itself."""
        marker.check()
        header, sep, wire = marker.content.partition(b"\n")
        if (
            marker.kind != "pair"
            or not sep
            or len(header) > (2048 if recheck else 1024)
        ):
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
        additional: list[str | None] = []
        if recheck:
            if (
                not pins.extension
                or pins.extension.ledger != recheck.ledger
                or len(audit.finals) != 3
                or not audit.corrections
                or audit.corrections[0].language != first.language
                or audit.ruling is not None
            ):
                raise ValueError("Incomplete recheck audit.")
            for final in audit.finals[1:]:
                additional.append(
                    encoded(
                        {
                            r.unit_id: r.draft
                            for r in final.readings
                            if not r.deterministic
                        }
                    )
                )
                additional.append(final.review.model_dump_json())
            additional.append(None)
            additional.append(
                encoded(
                    {
                        r.unit_id: r.draft
                        for r in audit.corrections[0].readings
                        if not r.deterministic
                    }
                )
            )
        return cls(
            pins,
            (audit.first.ballot.model_dump_json(), wording),
            recovery,
            first.review.model_dump_json().encode() if recovery else None,
            tuple(additional),
        )

    def project(self, journal: Journal, op: Operation, result: Result) -> Receipt:
        """Bind inherited outcomes at the inputs checkpoint, with no new debit."""
        entry = journal.checkpoints[3]
        n = op.slot.ordinal
        skipped = n in (2, 3, 10)
        recovery = self.recovery
        extra = self.pins.extension
        protocol = SCOPED_REVIEW if extra else KEY_ORDER if recovery else PROTOCOL
        if (
            entry.worker is None
            or entry.generation is None
            or journal.review_protocol != protocol
            or journal.recheck_key != (extra.ledger if extra else None)
            or journal.recovery_key != self.pins.recovery
            or len(journal.carried) != (15 if extra else 9 if recovery else 8)
            or result.input_sha256 != op.input_sha256
            or skipped != (result.decision == "skipped")
        ):
            raise ValueError("Unverified inherited candidate decision.")
        observation = None
        if n == 5 and recovery:
            if (
                journal.carried[8] != recovery.operation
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
        elif extra and n in (6, 7, 8, 9, 11):
            idx = n - 6 if n < 10 else 4
            if extra.outputs[idx] != result.output_sha256:
                raise ValueError("Different inherited language output.")
            observation = extra.observations[idx]
        elif not skipped or (n == 10 and not extra):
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
            recheck=extra.ledger if extra and n >= 6 else None,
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

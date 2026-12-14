"""Read-only admission checks for an archived control and a new candidate.

Only independently trusted custody/plan digests can be compared here. No
declaration, digest or scoring sheet grants permission to invoke a model.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc

from ..cost_policy import (
    LUNA_LONG_CONTEXT_THRESHOLD,
    LUNA_LONG_RATES,
    LUNA_MODEL,
    LUNA_SHORT_RATES,
)
from ..model_recovery import canonical_sha256 as digest
from ..quality_review_manifest import POSTREVIEW_POLICY
from ..strategy_contract import Hash, Key
from .claim_graph import Frozen, Graph
from .experiment_candidate import PROMPT_SHA256
from .experiment_intake import Declaration
from .experiment_protocol import MAXIMUM, PLAN, SLOTS, Grant
from .experiment_stream import Inputs

type Commit = Annotated[str, Field(pattern="^[a-f0-9]{40}$")]
type Dimension = Literal[
    "fact", "feedback", "judgment", "recommendation", "language", "delivery"
]
type Triple = tuple[Hash, Hash, Hash]


def pricing() -> str:
    return digest(
        [
            POSTREVIEW_POLICY,
            LUNA_MODEL,
            "default",
            "medium",
            "standard",
            LUNA_SHORT_RATES,
            LUNA_LONG_RATES,
            LUNA_LONG_CONTEXT_THRESHOLD,
            PLAN,
            PROMPT_SHA256,
        ]
    )


class Rules(Frozen):
    version: Literal["paired-assessment-v1"]
    study: UUID
    control: Commit
    candidate: Commit
    control_config: Hash
    candidate_config: Hash
    review_protocol: Hash
    quote: Hash
    max_seconds: int = Field(gt=0, le=10800)
    max_per_sample: int
    # Preserve the canonical bytes of existing five-profile mandates.
    maximum_comparisons: int = Field(
        default=5,
        strict=True,
        ge=1,
        le=5,
        exclude_if=lambda value: type(value) is int and value == 5,
    )

    @model_validator(mode="after")
    def pins(self) -> Self:
        if (
            not self.study.int
            or self.quote != pricing()
            or self.max_per_sample != MAXIMUM
            or sum(slot.node.reserve for slot in SLOTS) != MAXIMUM
        ):
            raise ValueError("Unrecognized candidate quote or plan.")
        return self

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


class Unit(Frozen):
    key: Key
    dimension: Dimension
    # Independently authored rubric, meaning, alternatives and limits, held in custody.
    criterion: Hash
    supporting: tuple[Key, ...] = Field(min_length=1, max_length=192)
    contrary: tuple[Key, ...] = Field(max_length=192)
    important: bool


class EvidenceUse(Frozen):
    key: Key
    record: Hash
    # Independent source receipts covering both arms and all four uses.
    license_sha256: Hash
    control: frozenset[Literal["review", "display", "export", "retain"]]
    candidate: frozenset[Literal["review", "display", "export", "retain"]]
    valid_until: datetime
    revoked: bool

    def check(self, deadline: datetime) -> None:
        require_utc(self.valid_until)
        if (
            self.revoked
            or self.valid_until <= deadline
            or len(self.control & self.candidate) != 4
        ):
            raise ValueError("Evidence is outside the joint use window.")


def evidence_key(record: Frozen) -> str:
    """Stable cross-process order for the two arms' set-valued rights."""
    data = record.model_dump(mode="json")
    for row in data["evidence"]:
        for arm in ("control", "candidate"):
            row[arm].sort()
    return digest(data)


def check_inventory(
    graph: Graph,
    evidence: tuple[EvidenceUse, ...],
    inventory: tuple[Unit, ...],
    deadline: datetime,
) -> None:
    """Use the same evidence and rubric checks before and after control delivery."""
    rights = {x.key: x.record for x in evidence}
    if len(rights) != len(evidence) or rights != {
        f.evidence: f.record_sha256 for f in graph.facts
    }:
        raise ValueError("Joint evidence inventory differs.")
    for item in evidence:
        item.check(deadline)
    if len({x.key for x in inventory}) != len(inventory):
        raise ValueError("Repeated scoring unit.")
    for unit in inventory:
        refs = unit.supporting + unit.contrary
        if len(set(refs)) != len(refs) or not set(refs) <= rights.keys():
            raise ValueError("Rubric refers to unapproved evidence.")


class Custody(Frozen):
    owner: UUID
    subject: Hash
    original: Hash
    report_id: str
    upstream: Triple
    first_control: Triple
    control_commit: Commit
    control_config: Hash
    control_receipts: tuple[Hash, Hash, Hash, Hash]
    original_status: Literal["partial", "completed"]
    original_scope: Hash
    excluded_inventory: Hash
    evidence: tuple[EvidenceUse, ...] = Field(min_length=1, max_length=192)
    reserved_for_evaluation: bool
    candidate_seen: bool

    @property
    def key(self) -> str:
        # Stable cross-process order for set-valued rights.
        return evidence_key(self)


class Freeze(Frozen):
    rules: Rules
    declaration: Declaration
    custody: Hash
    at: datetime
    deadline: datetime
    inventory: tuple[Unit, ...] = Field(min_length=1, max_length=1024)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def verify(
        self, inputs: Inputs, receipt: Custody, *, expected: str, at: datetime
    ) -> None:
        """Compare the sealed evaluation to current independent custody before use."""
        for stamp in (self.at, at, self.deadline):
            require_utc(stamp)
        spec = self.declaration.spec
        if (
            self.key != expected
            or receipt.key != self.custody
            or not self.at <= at < self.deadline
            or self.declaration != Declaration.for_execution(inputs)
            or self.rules.study != spec.study
            or not receipt.owner.int
            or receipt.subject != self.declaration.subject_sha256
            or receipt.original != spec.original_sha256
            or receipt.report_id != spec.report_id
            or receipt.upstream != spec.upstream
            or receipt.first_control != spec.baseline
            or self.rules.control != receipt.control_commit
            or self.rules.control_config != receipt.control_config
            or len(set((*receipt.control_receipts, *receipt.upstream))) != 7
            or not receipt.reserved_for_evaluation
            or receipt.candidate_seen
        ):
            raise ValueError("Unpaired, stale or already consumed material.")
        check_inventory(inputs.graph(), receipt.evidence, self.inventory, self.deadline)

    def check_grant(self, receipt: Custody, grant: Grant, at: datetime) -> None:
        grant.require_active(at)
        if (
            receipt.key != self.custody
            or grant.owner != receipt.owner
            or self.declaration.spec.root != grant.spec_sha256
            or grant.budget != self.rules.max_per_sample
            or grant.opened <= self.at
            or grant.deadline > self.deadline
            or (grant.deadline - grant.opened).total_seconds() > self.rules.max_seconds
        ):
            raise ValueError("Incompatible grant.")


def batch_risk(
    batch: tuple[Freeze, ...], *, approved_nano: int, prior_unresolved_nano: int
) -> int:
    """One candidate per distinct subject. Archived controls incur no new charge."""
    if (
        not batch
        or len({x.rules.key for x in batch}) != 1
        or len({x.declaration.subject_sha256 for x in batch}) != len(batch)
        or len({x.declaration.spec.sample for x in batch}) != len(batch)
        or len({x.declaration.spec.original_sha256 for x in batch}) != len(batch)
        or type(prior_unresolved_nano) is not int
        or prior_unresolved_nano < 0
        or type(approved_nano) is not int
    ):
        raise ValueError("Mixed versions, repeated sample or unknown exposure.")
    risk = len(batch) * MAXIMUM + prior_unresolved_nano
    if risk > approved_nano:
        raise ValueError("Insufficient batch coverage.")
    return risk

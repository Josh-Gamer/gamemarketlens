"""Compare a sealed archive with restricted provider readbacks in memory.

The two pins must come from independent custody, never from a submission.
No lookup, disclosure, new settlement, registration or dispatch takes place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.automatic_model_recovery import (
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.core import MODEL, Packet
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Commit,
    Custody,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.services.paired_report_study import answer_text

# Two stages of the report, strategy draft, independent review, then editions.
_ORDER = (
    ("research", "extraction"),
    ("research", "synthesis"),
    ("strategy", "extraction"),
    ("strategy", "synthesis"),
    ("en", "translation"),
    ("zh-CN", "translation"),
    ("zh-TW", "translation"),
)


class Settled(Frozen):
    source: Literal["research", "strategy", "en", "zh-CN", "zh-TW"]
    remote: ModelExecutionObservation = Field(repr=False)
    policy: ResearchCostPolicy
    nano: int = Field(strict=True, ge=0)


class Archive(Frozen):
    """Server-owned projection of an independently verified historical run."""

    owner: UUID
    original: Hash
    report_id: str
    commit: Commit
    configuration: Hash
    rows: tuple[Settled, ...] = Field(min_length=7, max_length=7, repr=False)

    @property
    def key(self) -> str:
        return digest(["archived-control-v1", self.model_dump(mode="json")])


@dataclass(frozen=True)
class History:
    """Reported once, in USD nanos. Does not change any account or hold."""

    shared: int
    control: int


def _matches(
    row: Settled, request: Packet, raw: object, ordinal: int, pin: str
) -> bool:
    saved = row.remote
    binding = saved.binding
    if (
        saved.status != "completed"
        or binding.model != MODEL
        or row.policy.synthetic
        or row.policy.model != binding.model
        or request.fingerprint != binding.request_sha256
        or bound_observation(binding, raw, response_id=saved.response_id) != saved
    ):
        return False
    row.policy.check_request(binding.stage, request.wire)
    if row.policy.usage_cost(binding.stage, raw) != row.nano:
        return False
    value = answer_text(raw)
    request.validate(value)
    return pin == digest(
        [ordinal, binding.request_sha256, saved.response_id, fingerprint(value)]
    )


def verify_archive(
    archive: Archive,
    custody: Custody,
    requests: tuple[Packet, ...],
    responses: tuple[object, ...],
    *,
    expected_archive: str,
    expected_custody: str,
) -> History:
    """Verify all seven originals or reject the pair without a partial result.

    Call only after independent account, use-rights and retention checks. Supply
    server-reconstructed packets in source order with the original schemas.
    This check cannot establish those rights or prove a deployment by itself.
    """
    rows = archive.rows
    if (
        archive.key != expected_archive
        or custody.key != expected_custody
        or not archive.owner.int
        or archive.owner != custody.owner
        or archive.original != custody.original
        or archive.report_id != custody.report_id
        or archive.commit != custody.control_commit
        or archive.configuration != custody.control_config
        or tuple((r.source, r.remote.binding.stage) for r in rows) != _ORDER
        or len(requests) != 7
        or len(responses) != 7
    ):
        raise ValueError("Unbound archive or incomplete material.")
    operations = [r.remote.binding.operation_id for r in rows]
    if (
        any(not op.int for op in operations)
        or operations[0] != operations[1]
        or operations[2] != operations[3]
        or len(set(operations)) != 5
        or len({r.remote.response_id for r in rows}) != 7
        or len({r.remote.binding.request_sha256 for r in rows}) != 7
        or len({r.remote.response_sha256 for r in rows}) != 7
    ):
        raise ValueError("Conflicting historical identities.")
    pins = (*custody.upstream, *custody.control_receipts)
    for i, row in enumerate(rows):
        try:
            if _matches(row, requests[i], responses[i], i + 1, pins[i]):
                continue
        except (
            ResearchCostUnavailable,
            ResponseLookupInvalid,
            ValueError,
            TypeError,
            OverflowError,
            RecursionError,
        ):
            # Never propagate parser diagnostics or retain them as context.
            pass
        raise ValueError("Original request, reply or settlement not verified.")
    return History(sum(r.nano for r in rows[:3]), sum(r.nano for r in rows[3:]))

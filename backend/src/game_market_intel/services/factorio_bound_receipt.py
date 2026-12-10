"""Reconcile a bound Factorio final after client interruption, without dispatch."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import cast
from uuid import UUID

from openai import OpenAI

from game_market_intel.research_reports.automatic_model_lookup import (
    OpenAIResponseLookup,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import bound_observation
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    factorio_comparison as comparison,
)
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as original,
)
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.storage.postgresql.paired_report_ledger import History

from . import cohort_study
from .paired_followup_study import PairedFollowupStudy
from .paired_report_study import Flow, ReportData, advance, answer_text, binding

# Independent operator and provider readbacks. No response IDs or text in code.
_REQUEST = "be75f730d54e403516303c8f239314cbf651f6a7b9867cbf9d38782678daf50c"
_OBSERVATION = "7c7bff54025af11f5dc64b6462c1523489a381bd4b565fbce0525178fd803f58"
_END = datetime(2026, 12, 10, 18, 29, 39, tzinfo=UTC)
_FINAL = comparison.FINALS[186]


def eligible(owner: UUID, history: History, now: datetime) -> bool:
    return (
        sha256(str(owner).encode()).hexdigest() == OWNER_SHA256
        and history.owner == owner
        and history.report_id == original.REPORT
        and not history.stopped
        and history.response_bound
        and history.deadline <= now < _END
        and not history.parents
        and history.lineage == canonical_sha256([])
    )


def _ballot(
    study: PairedFollowupStudy,
    owner: UUID,
    lookup: OpenAIResponseLookup,
    deadline: datetime,
    check: Callable[[], None],
    rationale: str,
) -> Flow:
    # The two inputs are the first review and its revision. No need to reopen
    # the old publication window or to regenerate any later language stage.
    sample = original.SAMPLE
    with study.factory(owner) as tx:
        old = tx.paired_followup.history(sample.nodes[-1])
    if (
        old.owner != owner
        or old.report_id != original.REPORT
        or not old.stopped
        or not old.response_bound
        or len(old.parents) < 2
    ):
        raise ValueError("Closed Factorio inputs unavailable.")
    flow = cohort_study.resume(
        study,
        sample,
        owner,
        deadline,
        lookup,
        check,
        cohort_study.ValleyWork(),
        sample.nodes[-1].ordinal,
        preview=True,
    )
    try:
        step = next(flow)
        for node, row in zip(sample.nodes[:2], old.parents[:2], strict=True):
            if (
                node.ordinal != step.ordinal
                or row.ordinal != node.ordinal
                or row.request != step.packet.fingerprint
                or row.verdict != "usable"
                or (row.request, row.observation, row.parsed)
                != original.RECEIPTS[node.ordinal]
            ):
                raise ValueError("Factorio predecessor changed.")
            answer = study.receipt_answer(node, row, deadline, lookup, check)
            if node.ordinal == 158:
                selected, evidence = comparison.select(
                    _FINAL, step.packet, answer, rationale
                )
                return comparison.ballot(_FINAL, selected, evidence)
            step = flow.send(answer)
        raise ValueError("Missing Factorio revision.")
    finally:
        flow.close()


def reconcile(
    study: PairedFollowupStudy,
    owner: UUID,
    guard: Callable[[], None],
    rationale: str,
) -> ReportData | None:
    if datetime.now(UTC) >= _END:
        return None
    node = _FINAL.node
    deadline = min(datetime.now(UTC) + timedelta(minutes=3), _END)

    def check() -> None:
        guard()
        if datetime.now(UTC) >= deadline:
            raise ValueError("Receipt recovery expired.")

    check()
    with study.factory(owner) as tx:
        ledger = tx.paired_followup
        h = ledger.history(node)
        if not eligible(owner, h, datetime.now(UTC)):
            return None
        # A bound row is immutable. With no ticket, SC112 returns its existing
        # identifier in the closed state. This transaction is never committed.
        prior = ledger.reserve(node, _REQUEST, h.lineage, None)
        if (
            prior.state != "closed"
            or prior.deadline != h.deadline
            or not prior.response_id
        ):
            raise ValueError("Not an expired, previously dispatched operation.")
        policy = ledger.policy_for_node(node)
    cost = ResearchCostPolicy.model_validate(
        {**policy.model_dump(), "synthesis_output": node.output_cap}
    )
    with cast(OpenAI, study.client_factory()) as client:
        lookup = OpenAIResponseLookup(client)
        raw = study._retrieve(lookup, node, prior.response_id, deadline, check)
        obs = bound_observation(
            binding(node, _REQUEST), raw, response_id=prior.response_id
        )
        if (
            not isinstance(raw, dict)
            or obs is None
            or obs.status != "completed"
            or obs.response_sha256 != _OBSERVATION
            or cost.reserve("synthesis") != node.reserve
        ):
            raise ValueError("Original provider receipt differs.")
        amount = cost.usage_cost("synthesis", raw)
        if amount is None or not 0 <= amount <= node.reserve:
            raise ValueError("Unverified usage.")
        flow = _ballot(study, owner, lookup, deadline, check, rationale)
        try:
            pending = next(flow)
            if (
                pending.ordinal != node.ordinal
                or pending.packet.fingerprint != _REQUEST
            ):
                raise ValueError("Original comparison request differs.")
            answer = Answer(_REQUEST, obs.response_id, answer_text(raw))
            verdict, following, result = advance(flow, pending, answer, followup=True)
            if following is not None or verdict != "usable":
                raise ValueError("Expected exactly one validated decision.")
            parsed = canonical_sha256(answer.value)
        finally:
            flow.close()
    check()
    with study.factory(owner) as tx:
        latest = tx.paired_followup.history(node)
        if latest != h or not eligible(owner, latest, datetime.now(UTC)):
            raise ValueError("Receipt eligibility changed.")
        tx.paired_followup.finish(
            obs,
            {k: raw[k] for k in ("model", "service_tier", "usage")},
            verdict,
            parsed,
        )
        tx.commit()
    return dict(
        state="settled",
        ordinal=node.ordinal,
        operation=str(node.operation),
        request_sha256=_REQUEST,
        response_sha256=obs.response_sha256,
        parsed_sha256=parsed,
        provider_status=obs.status,
        actual_nano_usd=amount,
        next_ordinal=None,
        verdict=verdict,
        accepted=sorted(result["review"]["retained"]),
    )

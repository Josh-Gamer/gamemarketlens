"""Atomic candidate append and phase read; callers own transaction commit."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command

APPEND = text(
    "SELECT gmi.append_automatic_candidates(:owner,:run,:target,:binding,"
    "CAST(:prior AS jsonb),CAST(:rows AS jsonb),:discovery,:source,"
    "CAST(:requests AS bytea[]))"
)
READ = text("SELECT gmi.read_automatic_collection_phase(:owner,:run,:target)")


@dataclass(frozen=True)
class AutomaticCollectionPhase:
    binding: AutomaticCollectionBinding
    receipt: AutomaticCollectionRun


def _bytes(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _acknowledgement(
    value: object,
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    run_id: UUID,
) -> AutomaticCollectionPhase:
    if not isinstance(value, dict) or set(value) != {"binding", "receipt"}:
        raise ResearchCostUnavailable()
    try:
        binding = AutomaticCollectionBinding.model_validate_json(
            _bytes(value["binding"])
        )
        receipt = AutomaticCollectionRun.model_validate_json(_bytes(value["receipt"]))
    except (ValueError, TypeError):
        raise ResearchCostUnavailable() from None
    if (
        target.phase != "target"
        or target.execution_sha256 != execution.sha256
        or binding.execution_sha256 != execution.sha256
        or binding.original_report_id != target.original_report_id
        or binding.original_sha256 != target.original_sha256
        or (
            binding != target
            and (
                binding.phase != "candidates" or binding.parent_sha256 != target.sha256
            )
        )
        or receipt.owner_user_id != execution.owner_user_id
        or receipt.run_id != run_id
        or receipt.report_id != target.original_report_id
        or receipt.binding_sha256 != binding.sha256
        or receipt.plan != binding.plan
        or receipt.automatic_budget != execution.budget
        or receipt.created_at < execution.created_at
        or receipt.deadline_at > execution.deadline_at
    ):
        raise ResearchCostUnavailable()
    return AutomaticCollectionPhase(binding, receipt)


def _timeouts(session: Session) -> None:
    session.execute(text("SET LOCAL statement_timeout='5s'"))
    session.execute(text("SET LOCAL lock_timeout='1s'"))


def read_phase(
    session: Session,
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    run_id: UUID,
) -> AutomaticCollectionPhase:
    """Reconcile lost acknowledgements without reacquisition or deadline renewal."""
    _timeouts(session)
    value = risk_command(
        session,
        READ,
        dict(owner=execution.owner_user_id, run=run_id, target=target.sha256),
    )
    return _acknowledgement(value, execution, target, run_id)


def append_candidates(
    session: Session,
    execution: AutomaticResearchPlan,
    target: AutomaticCollectionBinding,
    prior: AutomaticCollectionRun,
    discovery: RetainedCompetitiveProfile | None,
    *,
    now: datetime,
) -> AutomaticCollectionPhase:
    """Freeze once; returned data is not a commit acknowledgement or dispatch permit.

    The caller must commit successfully, or reconcile via read_phase before
    switching its active binding. A failed transaction never expands inventory.
    """
    _acknowledgement(
        dict(
            binding=target.model_dump(mode="json"),
            receipt=prior.model_dump(mode="json"),
        ),
        execution,
        target,
        prior.run_id,
    )
    binding, rows = append_candidate_receipts(
        execution,
        ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        ),
        execution.policy,
        target,
        prior.collection_receipts,
        discovery,
        now=now,
    )
    assert binding.plan is not None  # A registered run always has source calls.
    source = None
    if discovery is not None:
        content = discovery.content.model_dump(mode="json")
        # The retained adapter hash uses explicit UTC offsets, not JSON's Z.
        content["retrieved_at"] = discovery.content.retrieved_at.isoformat()
        content["provider_updated_at"] = (
            discovery.content.provider_updated_at.isoformat()
            if discovery.content.provider_updated_at
            else None
        )
        source = _bytes(content)
    _timeouts(session)
    value = risk_command(
        session,
        APPEND,
        dict(
            owner=execution.owner_user_id,
            run=prior.run_id,
            target=target.sha256,
            binding=canonical(binding),
            prior=json.dumps(
                [row.model_dump(mode="json") for row in prior.collection_receipts]
            ),
            rows=json.dumps([row.model_dump(mode="json") for row in rows]),
            discovery=canonical(discovery) if discovery else None,
            source=source,
            requests=[
                _bytes(
                    {
                        "use": use.model_dump(mode="json"),
                        "query": IgdbCompetitiveProfileAdapter().build_query(
                            use.igdb_id
                        ),
                    }
                )
                for use in binding.plan.profiles
            ],
        ),
    )
    phase = _acknowledgement(value, execution, target, prior.run_id)
    if (
        phase.binding != binding
        or phase.receipt.created_at != prior.created_at
        or phase.receipt.deadline_at != prior.deadline_at
    ):
        raise ResearchCostUnavailable()
    return phase

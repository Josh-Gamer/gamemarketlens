"""Web phase admission uses original clocks; no supplier or runtime activation."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import official_web_phase_access as web
from game_market_intel.storage.postgresql import (
    product_job_commercial_handoff as handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_reference as reference,
)
from game_market_intel.storage.postgresql import product_job_phase_model as model
from game_market_intel.storage.postgresql import (
    product_job_phase_source as phase_source,
)
from game_market_intel.storage.postgresql import product_job_source as source
from tools.verification.official_web_admission_postgresql import current_policy, sample

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product
    from test_commercial_product_phases import checkpoint
    from test_phase_execution_budget import authorization
else:
    from tests.unit.test_automatic_official_web_planning import product
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_phase_execution_budget import authorization

PREDECESSORS = (
    (model.SIGNATURE, web.model, commercial.TRANSFORMS[model.SIGNATURE](model.REQUIRE)),
    (
        phase_source.BIND_SIGNATURE,
        web.collection_binding,
        commercial.TRANSFORMS[phase_source.BIND_SIGNATURE](phase_source.BIND),
    ),
    (
        source.SOURCE_SIGNATURE,
        web.source_operation,
        commercial.TRANSFORMS[source.SOURCE_SIGNATURE](
            news.TRANSFORMS[source.SOURCE_SIGNATURE](source.SOURCE)
        ),
    ),
    (reference.SIGNATURE, web.commercial_reference, reference.REFERENCE),
    (handoff.SIGNATURE, web.commercial_handoff, handoff.HANDOFF),
)


@pytest.mark.parametrize("comparisons", [0, 3])
@pytest.mark.parametrize("accounting_wait", [False, True])
@pytest.mark.parametrize("kind", ["research", "news", "strategy", "translation"])
def test_model_phase_conserves_web_holds_and_all_future_time(
    comparisons: int, kind: ExecutionKind, accounting_wait: bool
) -> None:
    policy = current_policy(comparisons=comparisons, ongoing=True, included=False)
    if accounting_wait:
        assert policy.official_web is not None
        policy = policy.model_copy(
            update=dict(
                official_web=policy.official_web.model_copy(
                    update=dict(accounting_wait="official-web-accounting-wait-v1")
                )
            )
        )
    plan, _, _ = sample(policy, translated=True)
    attempt = product(plan)
    initial = checkpoint(plan)
    index = [row.phase for row in initial.inventory.phases].index(kind)
    saved = checkpoint(plan, prefix=index)
    assert saved.current is not None
    proof = authorization(saved)
    before = (attempt.model_dump_json(), saved.model_dump_json())
    boundary = saved.current.deadline_at - timedelta(seconds=300)
    for stamp in (saved.current.started_at, boundary):
        require_product_execution_budget(attempt, kind, stamp, proof, checkpoint=saved)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            kind,
            boundary + timedelta(microseconds=1),
            proof,
            checkpoint=saved,
        )
    assert before == (attempt.model_dump_json(), saved.model_dump_json())
    assert len(attempt.source_charges) == 2
    assert all(row.receipt is None for row in attempt.source_charges)


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "downgrade",
        "foreign",
        "hash",
        "expired",
        "future",
        "paused",
        "wrong_phase",
        "session",
        "headroom",
    ],
)
def test_web_cannot_use_legacy_fallback_or_restart_phase(fault: str) -> None:
    plan, _, _ = sample(
        current_policy(comparisons=3, ongoing=True, included=True), translated=True
    )
    attempt = product(plan)
    saved = checkpoint(plan, prefix=1)
    assert saved.current is not None
    stamp = saved.current.started_at
    proof = authorization(saved)
    candidate: ProductJobCheckpoint | None = saved
    if fault == "missing":
        candidate = None
    elif fault == "downgrade":
        candidate = saved.model_copy(update=dict(version="product-job-checkpoint-v2"))
    elif fault == "foreign":
        candidate = saved.model_copy(update=dict(owner_user_id=UUID(int=2)))
    elif fault == "hash":
        candidate = saved.model_copy(update=dict(plan_sha256="f" * 64))
    elif fault == "expired":
        stamp = saved.current.deadline_at
    elif fault == "future":
        stamp -= timedelta(microseconds=1)
    elif fault == "paused":
        candidate = checkpoint(plan, prefix=1, entered=False)
    elif fault == "wrong_phase":
        candidate = checkpoint(plan, prefix=0)
    elif fault == "session":
        proof = replace(
            proof, idle_deadline=saved.current.deadline_at - timedelta(microseconds=1)
        )
    else:
        # Bypass construction only to isolate the consumer's independent check.
        candidate = saved.model_copy(
            update=dict(
                execution_deadline=saved.current.deadline_at,
            )
        )
    with pytest.raises((ModelQueueUnavailable, SessionAuthorizationRequired)):
        require_product_execution_budget(
            attempt, "research", stamp, proof, checkpoint=candidate
        )


@pytest.mark.parametrize(
    "signature,transform,previous",
    PREDECESSORS,
    ids=["model", "collection", "source", "reference", "handoff"],
)
def test_exact_successor_refuses_reapplication_and_unrecognized_sql(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    assert signature
    updated = transform(previous)
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_handoff_keeps_custody_replay_and_execution_protection() -> None:
    result = web.commercial_handoff(handoff.HANDOFF)
    for guard in (
        "gmi.require_product_job_execution",
        "gmi.validate_product_job_checkpoint",
        "gmi.product_job_commercial_reference",
        "Remaining phases no longer fit the product deadline.",
        "RETURN job.execution_checkpoint_content;",
    ):
        assert guard in result
    # A checkpoint handoff does not settle or clear the parent fee journal.
    assert "UPDATE gmi.daily_product_attempts" not in result

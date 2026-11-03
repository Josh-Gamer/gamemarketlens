"""Product C completion uses actual stage rules; these are offline owner doubles."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    ProductExecutionBinding,
    VerifiedOriginalLanguage,
    VerifiedProductResult,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt
    from test_news_agents import outputs
    from test_news_candidate_isolation import partly_invalid
    from test_news_date_isolation import incorrectly_dated
    from test_news_review_wording import review_wording
    from test_news_self_relation_isolation import self_linked
    from test_news_strategy_snapshot import saved_case
else:
    from tests.unit.test_automatic_news_planning import attempt
    from tests.unit.test_news_agents import outputs
    from tests.unit.test_news_candidate_isolation import partly_invalid
    from tests.unit.test_news_date_isolation import incorrectly_dated
    from tests.unit.test_news_review_wording import review_wording
    from tests.unit.test_news_self_relation_isolation import self_linked
    from tests.unit.test_news_strategy_snapshot import saved_case


def bound_original(plan: AutomaticResearchPlan, raw: bytes) -> ProductAttempt:
    current = attempt(plan)
    for row in plan.stages[:2]:
        assert row.stage == "extraction" or row.stage == "synthesis"
        assert row.cost_policy is not None
        execution = ProductExecutionBinding(
            kind="research",
            request=ModelRequestBinding(
                operation_id=UUID(int=850),
                stage=row.stage,
                model=row.cost_policy.model,
                request_sha256=("6" if row.stage == "extraction" else "7") * 64,
            ),
        )
        current = current.claim_bound(execution, plan.created_at).settle_bound(
            "research", execution.request.operation_id, row.stage, 1, plan.created_at
        )
    report = JointReportExport.model_validate_json(raw)
    return current.bind_original(
        report.report.report_id, hashlib.sha256(raw).hexdigest(), plan.created_at
    )


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize(
    "invalid_news", [False, True, "quote", "self", "date", "review"]
)
@pytest.mark.parametrize("source_failure", [False, True])
def test_only_complete_valid_content_advances_success(
    kind: Literal["reviewed", "empty", "identity"],
    invalid_news: bool | Literal["quote", "self", "date", "review"],
    source_failure: bool,
) -> None:
    with (
        patch("tests.unit.test_saved_news.saved", side_effect=bound_original),
        patch(
            "tests.unit.test_saved_news.outputs",
            side_effect=(
                review_wording
                if invalid_news == "review"
                else incorrectly_dated
                if invalid_news == "date"
                else self_linked
                if invalid_news == "self"
                else partly_invalid
                if invalid_news == "quote"
                else outputs
            ),
        ),
    ):
        case, snapshot, receipt, _ = saved_case(
            kind, invalid_news=invalid_news is True, source_failure=source_failure
        )
    current = snapshot.news.attempt
    before = DailyUsage.from_attempts(current.owner_user_id, current.window, (current,))
    owner = case.value.owner_user_id
    context = case.value.context
    now = case.value.completed_at
    language = JointReportExport.model_validate_json(
        case.canonical
    ).descriptor.report_language
    uow = MagicMock()
    uow.owner_user_id = owner
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    original = StoredAutomaticReportSnapshot({}, (), owner)
    detail = SimpleNamespace(
        report=SimpleNamespace(
            owner_user_id=owner, report_family="joint_game_evidence"
        ),
        json_sha256=case.value.original.content_sha256,
        report_json_bytes=case.canonical,
    )
    uow.automatic_reports.read_active_snapshot.return_value = original
    uow.daily_products.read.side_effect = lambda _: current
    uow.strategy.read_product_snapshot.return_value = (snapshot, receipt)
    uow.daily_products.saved_verification_time.return_value = now

    def accept(_context: object, evidence: VerifiedOriginalLanguage) -> None:
        nonlocal current
        assert _context == context
        current = current.accept_original_language(evidence)

    def complete(evidence: VerifiedProductResult) -> ProductAttempt:
        nonlocal current
        current = current.complete(evidence, now)
        return current

    uow.daily_products.accept_original_language.side_effect = accept
    uow.daily_products.complete.side_effect = complete
    factory = MagicMock(return_value=uow)
    partial = kind == "reviewed" and bool(invalid_news)
    with patch.object(StoredAutomaticReportSnapshot, "validate", return_value=detail):
        service = OwnedProductCompletionService(factory)
        if partial:
            with pytest.raises(PersistenceConflictError):
                service.finish(context, language)
            uow.commit.assert_not_called()
            uow.daily_products.complete.assert_not_called()
        else:
            assert service.finish(context, language) == current
            uow.commit.assert_called_once()
            uow.daily_products.complete.assert_called_once()
    usage = DailyUsage.from_attempts(owner, current.window, (current,))
    assert usage.successful_reports == (0 if partial else 1)
    assert usage.paid_attempts == before.paid_attempts == 1
    assert usage.spent_units == before.spent_units
    assert snapshot.news.attempt.result is None


def test_recaptured_news_fee_change_invalidates_unchanged_snapshot() -> None:
    case, snapshot, receipt, _ = saved_case()
    # The authoritative snapshot equality includes the independent C ledger,
    # not only the unchanged analysis bytes.
    from game_market_intel.services.owned_product_completion import _SavedProduct

    original = StoredAutomaticReportSnapshot({}, (), case.value.owner_user_id)
    first = _SavedProduct(
        snapshot.news.attempt,
        {receipt.report_id: original},
        None,
        (snapshot, receipt),
    )
    rows = list(snapshot.news.attempt.stages)
    rows[2] = rows[2].model_copy(update={"actual_units": 0})
    changed_news = replace(
        snapshot.news,
        attempt=snapshot.news.attempt.model_copy(update={"stages": tuple(rows)}),
    )
    second = replace(first, strategy=(replace(snapshot, news=changed_news), receipt))
    assert not first.unchanged(second)

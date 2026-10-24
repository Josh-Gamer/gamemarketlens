"""Original-language receipts are independent of whole-product success."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    VerifiedOriginalLanguage,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    original_has_language,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
    _SavedProduct,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceValidationError,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_news_planning import attempt, news_policy
    from test_automatic_research_planning import compile, context
    from test_joint_source_matrix import run_fixture
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_planning import attempt, news_policy
    from tests.unit.test_automatic_research_planning import compile, context
    from tests.unit.test_joint_source_matrix import run_fixture
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    "fault", ["", "recapture", "commit", "wrong_language", "saved_hash", "provenance"]
)
def test_native_receipt_keeps_fees_and_never_counts_complete(
    language: ReportLanguage, fault: str
) -> None:
    plan = compile(news_policy(version="uniform-research-policy-v7"), translate=True)
    report, _, _ = run_fixture(JointFixtures(), ("itad",))
    assert isinstance(report, JointReportExport)
    document = json.loads(
        originals(NOW)[0] if fault == "provenance" else report.model_dump_json()
    )
    document["descriptor"]["report_language"] = language
    exported = JointReportExport.model_validate_json(json.dumps(document))
    assert original_has_language(exported, language) is (fault != "provenance")
    canonical = exported.model_dump_json().encode()
    current = attempt(plan)
    for row in current.stages:
        if row.stage != "language":
            current = current.dispatch(row.stage, NOW).settle(row.stage, 1, NOW)
    current = current.bind_original(
        exported.report.report_id, hashlib.sha256(canonical).hexdigest(), NOW
    )
    initial = current
    assert current.original is not None
    proof = context()
    assert proof.owner_user_id == current.owner_user_id
    uow = MagicMock()
    uow.owner_user_id = proof.owner_user_id
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.daily_products.saved_verification_time.return_value = NOW
    original = StoredAutomaticReportSnapshot({}, (), proof.owner_user_id)
    detail = SimpleNamespace(
        report=SimpleNamespace(
            owner_user_id=proof.owner_user_id, report_family="joint_game_evidence"
        ),
        json_sha256="f" * 64
        if fault == "saved_hash"
        else current.original.content_sha256,
        report_json_bytes=canonical,
    )
    snapshots = 0

    def capture(*_: object) -> _SavedProduct:
        nonlocal snapshots
        snapshots += 1
        assert current.original is not None
        captured = _SavedProduct(
            current, {current.original.report_id: original}, None, None
        )
        if fault == "recapture" and snapshots == 2:
            return replace(
                captured,
                attempt=current.model_copy(update={"request_sha256": "f" * 64}),
            )
        return captured

    def accept(_context: object, evidence: VerifiedOriginalLanguage) -> ProductAttempt:
        nonlocal current
        assert _context == proof
        current = current.accept_original_language(evidence)
        return current

    uow.daily_products.accept_original_language.side_effect = accept
    if fault == "commit":
        uow.commit.side_effect = RuntimeError("synthetic acknowledgement lost")
    service = OwnedProductCompletionService(MagicMock(return_value=uow))
    with (
        patch.object(service, "_capture", side_effect=capture),
        patch.object(StoredAutomaticReportSnapshot, "validate", return_value=detail),
    ):
        selected: ReportLanguage = (
            ("zh-CN" if language != "zh-CN" else "en")
            if fault == "wrong_language"
            else language
        )
        if fault == "provenance":
            assert service.prepare_original_language(proof, language) is None
            uow.daily_products.accept_original_language.assert_not_called()
            uow.commit.assert_not_called()
        elif fault:
            expected = (
                ResearchCostUncertain
                if fault == "commit"
                else PersistenceConflictError
                if fault == "recapture"
                else PersistenceValidationError
            )
            with pytest.raises(expected):
                service.prepare_original_language(proof, selected)
            if fault != "commit":
                uow.daily_products.accept_original_language.assert_not_called()
                uow.commit.assert_not_called()
        else:
            sealed = service.prepare_original_language(proof, language)
            assert sealed == current and current.result is None
            stage = next(s for s in current.stages if s.stage == "language")
            assert stage.state == "native_language"
            assert stage.execution is None and stage.actual_units is None
            assert service.prepare_original_language(proof, language) == sealed
            assert current == sealed
            uow.daily_products.lock_execution.assert_called_with(required=True)
        uow.daily_products.complete.assert_not_called()
    before = DailyUsage.from_attempts(proof.owner_user_id, initial.window, (initial,))
    after = DailyUsage.from_attempts(proof.owner_user_id, current.window, (current,))
    assert after.paid_attempts == before.paid_attempts == 1
    assert after.successful_reports == before.successful_reports == 0
    assert after.spent_units == before.spent_units
    assert current.original == initial.original

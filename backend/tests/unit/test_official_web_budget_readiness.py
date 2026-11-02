"""Assessed web fees can feed readable results without inventing actual USD.

HTTP, logs, model outputs and durable stores are isolated test substitutes.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.event_absence import (
    EventAbsenceEvidence,
    SavedEventAbsence,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    verify_official_web_credit_log,
)
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.sources.official_web_source import (
    OfficialWebSourceError,
    WebResponseObservation,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_event_model_input import acquire, prepared, steam
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
    from test_saved_events import fixture
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_event_model_input import acquire, prepared, steam
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe
    from tests.unit.test_saved_events import fixture


class BudgetProbe(Probe):
    def __init__(self) -> None:
        super().__init__(
            case(
                page_permission=permission(retention_until=None),
                assessed_budget=True,
            )
        )

    async def handle(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle(request)
        body = response.json()
        body["request_id"] = "synthetic-" + request.url.path.strip("/")
        return httpx.Response(response.status_code, json=body)

    def assess(
        self, row: OfficialWebCollectionRecord | None
    ) -> OfficialWebCollectionRecord | None:
        if row is None or row.state == "released":
            return row
        assert isinstance(row.observation, WebResponseObservation)
        assert row.observation.receipt is not None
        assert row.dispatched_at is not None
        raw = json.dumps(
            {
                "request_id": "separate-synthetic-log-request",
                "count": 1,
                "logs": [
                    {
                        "request_id": row.observation.receipt.request_id,
                        "endpoint": row.binding.request.version.split("-")[2],
                        "depth": "basic",
                        "timestamp": row.dispatched_at.isoformat(),
                        "credits": 1,
                    }
                ],
            }
        ).encode()
        proof = verify_official_web_credit_log(
            row,
            raw,
            authenticated_account_sha256=row.binding.supplier_quote.account_sha256,
            retrieved_at=self.now(),
        )
        row = row.verify_credits(proof.evidence, self.now())
        self.attempt = apply_official_web_journal(
            self.attempt,
            row,
            policy_sha256=self.execution.policy.sha256,
            now=self.now(),
        )
        row = row.assess_budget(
            prepare_web_budget_assessment(row, proof, now=self.now()), self.now()
        )
        self.attempt = apply_official_web_journal(
            self.attempt,
            row,
            policy_sha256=self.execution.policy.sha256,
            now=self.now(),
        )
        return row


@pytest.mark.parametrize("excluded", [False, True])
def test_assessed_result_creation_and_disk_reopen(
    excluded: bool, tmp_path: Path
) -> None:
    p = BudgetProbe()
    f = fixture(probe=p, settle=p.assess, rejected=excluded)
    saved = f.value
    seal = saved.validate_creation(f.evidence)
    path = tmp_path / "assessed-event.json"
    path.write_bytes(saved.to_bytes())
    reread = SavedEventOutcome.model_validate_json(path.read_bytes())
    assert reread == saved == f.read()
    assert all(row.money is None for row in saved.web)
    assert all(row.budget_assessment is not None for row in saved.web)
    assert all(
        row.version == "official-web-collection-record-v2" for row in f.evidence.web
    )
    assert saved.sha256 == seal.outcome_sha256
    assert f.evidence.completion.attempt.result is None
    assert not f.evidence.completion.attempt.successful_report
    assert len(p.calls) == 2
    assert (
        any(row.status == "reject" for row in saved.artifact.review.decisions)
        is excluded
    )


def test_late_actual_receipt_preserves_saved_bytes_and_assessment_audit() -> None:
    p = BudgetProbe()
    f = fixture(probe=p, settle=p.assess)
    old_bytes = f.value.to_bytes()
    seal = f.value.validate_creation(f.evidence)
    attempt = f.evidence.completion.attempt
    now = f.value.completed_at + timedelta(seconds=10)
    for row in f.evidence.web:
        actual = row.verify_money(
            WebMoneyEvidence(
                binding_sha256=row.binding.sha256,
                evidence_sha256="d" * 64,
                actual_usd_nano=1,
                verified_at=now,
            ),
            now,
        )
        attempt = apply_official_web_journal(
            attempt, actual, policy_sha256=p.execution.policy.sha256, now=now
        )
    assert all(
        c.receipt is not None and c.receipt.money is not None
        for c in attempt.source_charges
    )
    assert all(c.assessed_units == 0 for c in attempt.source_charges)
    reread = f.value.validate_read(
        f.evidence.before.original_bytes,
        context=f.value.context,
        seal=seal,
        attempt=attempt,
        model_completion=f.evidence.completion.complete(f.value.artifact),
        now=now,
    )
    assert reread.to_bytes() == old_bytes
    assert all(row.money is None for row in reread.web)
    assert all(row.budget_assessment is not None for row in reread.web)


@pytest.mark.parametrize("change", ["missing", "other_binding", "other_assessment"])
def test_reopen_refuses_missing_or_conflicting_assessment_receipt(change: str) -> None:
    p = BudgetProbe()
    f = fixture(probe=p, settle=p.assess)
    attempt = f.evidence.completion.attempt
    charge = attempt.source_charges[0]
    assert charge.receipt is not None and charge.receipt.budget_assessment is not None
    receipt = charge.receipt
    assert receipt.budget_assessment is not None
    if change == "missing":
        receipt = receipt.model_copy(update={"budget_assessment": None})
    elif change == "other_binding":
        receipt = receipt.model_copy(update={"binding_sha256": "e" * 64})
    else:
        assert receipt.budget_assessment is not None
        receipt = receipt.model_copy(
            update={
                "budget_assessment": receipt.budget_assessment.model_copy(
                    update={"log_response_sha256": "f" * 64}
                )
            }
        )
    changed = attempt.model_copy(
        update={
            "source_charges": (
                charge.model_copy(update={"receipt": receipt}),
                attempt.source_charges[1],
            )
        }
    )
    with pytest.raises(ValueError):
        f.read(attempt=changed)


@pytest.mark.parametrize("resolved", [False, True])
def test_unknown_or_assessed_call_has_distinct_model_admission(resolved: bool) -> None:
    p = BudgetProbe()
    collected = acquire(p)
    if resolved:
        collected = replace(
            collected,
            search=p.assess(collected.search),
            extraction=p.assess(collected.extraction),
        )
    value = prepared(p, collected)
    if resolved:
        model = value.model_binding(UUID(int=701), now=p.now())
        assert model.scope == value.scope
        assert all(row.money is None and row.held_usd_nano == 0 for row in value.web)
    else:
        with pytest.raises(ValueError, match="fee recovery"):
            value.model_binding(UUID(int=701), now=p.now())


@pytest.mark.parametrize("status", [401, 403, 422])
def test_new_policy_preserves_permission_and_request_refusal(status: int) -> None:
    p = BudgetProbe()
    p.http_status["search"] = status
    with pytest.raises(OfficialWebSourceError):
        acquire(p)
    assert len(p.calls) == 1 and len(p.journals) == 1
    row = next(iter(p.journals.values()))
    assert row.failure in {"web_permission", "web_request_rejected"}
    assert row.money is None and row.budget_assessment is None
    assert row.held_usd_nano == row.binding.supplier_quote.reserve_usd_nano
    assert p.attempt.result is None


def test_assessed_empty_sources_save_absence_without_a_model_or_success() -> None:
    p = BudgetProbe()
    p.empty_search = True
    collected = acquire(p)
    row = p.assess(collected.search)
    assert row is not None and collected.extraction is None
    journal, projections = steam(p)
    attempt = apply_official_web_journal(
        p.attempt, row, policy_sha256=p.execution.policy.sha256, now=p.now()
    )
    evidence = EventAbsenceEvidence(
        p.captured,
        p.execution.policy,
        p.quote,
        p.checkpoint,
        p.worker,
        journal,
        projections,
        (row,),
        attempt,
    )
    saved = SavedEventAbsence.capture(evidence, now=p.now())
    seal = saved.validate_creation(evidence)
    after = attempt.accept_news_absence(saved.proof)
    assert not after.successful_report and after.result is None
    assert len(p.calls) == 1
    assert saved.web[0].money is None
    assert saved.web[0].budget_assessment == row.budget_assessment
    assert (
        SavedEventAbsence.model_validate_json(saved.to_bytes()).validate_read(
            p.captured.original_bytes,
            context=saved.context,
            seal=seal,
            attempt=after,
            now=p.now(),
        )
        == saved
    )


def test_legacy_saved_result_does_not_gain_assessment_fields() -> None:
    f = fixture()
    assert b'"budget_assessment"' not in f.value.to_bytes()
    assert f.read() == f.value

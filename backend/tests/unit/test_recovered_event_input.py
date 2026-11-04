"""Sealed source reuse with a new worker/session; no live I/O or model calls."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_official_web_search import (
    prepare_official_web_search,
)
from game_market_intel.research_reports.event_accounting_wait import (
    prepare_event_accounting_wait,
)
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    prepare_event_model_input,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
    WebAccountingLookup,
)
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.recovered_event_input import (
    prepare_retained_event_input,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.owned_official_web_phase import CollectedOfficialWeb

if TYPE_CHECKING:
    from test_event_accounting_wait import ReceiptProbe, probe
    from test_event_model_input import acquire, prepared
else:
    from tests.unit.test_event_accounting_wait import ReceiptProbe, probe
    from tests.unit.test_event_model_input import acquire, prepared


class InvalidContentProbe(ReceiptProbe):
    async def handle(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle(request)
        body = response.json()
        if request.url.path == "/search":
            body["results"] = "invalid synthetic projection"
        return httpx.Response(response.status_code, json=body)


def assess(
    row: OfficialWebCollectionRecord, now: datetime
) -> OfficialWebCollectionRecord:
    evidence = WebCreditEvidence(
        binding_sha256=row.binding.sha256,
        evidence_sha256="c" * 64,
        charged_credits=Decimal(1),
        verified_at=now,
    )
    credited = row.verify_credits(evidence, now)
    quote = row.binding.supplier_quote
    assessment = WebBudgetAssessment(
        binding_sha256=row.binding.sha256,
        quote_sha256=fingerprint(quote.model_dump(mode="json")),
        request_log_sha256=evidence.evidence_sha256,
        log_response_sha256="d" * 64,
        assessed_usd_nano=quote.reserve_usd_nano,
        assessed_at=now,
    )
    return credited.assess_budget(assessment, now)


@dataclass(frozen=True)
class Recovery:
    source: ReceiptProbe
    initial: PreparedEventInput
    captured: AutomaticNewsInput
    worker: ProductJobExecution
    waiting: OfficialWebAccountingWait
    collected: CollectedOfficialWeb

    def rebuild(self) -> PreparedEventInput:
        p = self.source
        return prepare_retained_event_input(
            self.captured,
            p.worker.product,
            p.execution.policy,
            p.quote,
            p.checkpoint,
            self.worker,
            self.initial.journal,
            self.initial.projections,
            self.collected.search,
            self.collected.extraction,
            accounting_wait=self.waiting,
            now=p.now(),
        )


def fixture(
    *, single_pending: bool = False, source_failed: bool = False, usable: bool = True
) -> Recovery:
    p = probe(assessed_budget=True)
    if source_failed:
        p = InvalidContentProbe((p.captured, p.quote, p.checkpoint, p.worker))
    collected = acquire(p)
    if single_pending:
        assert collected.search is not None
        collected = replace(collected, search=assess(collected.search, p.now()))
    initial = prepared(p, collected, usable=usable)
    waiting = prepare_event_accounting_wait(
        p.captured, p.quote, p.checkpoint, initial, now=p.now()
    )
    assert waiting is not None
    p.seconds = 950
    settled = replace(
        collected,
        search=assess(collected.search, p.now())
        if collected.search and collected.search.budget_assessment is None
        else collected.search,
        extraction=assess(collected.extraction, p.now())
        if collected.extraction
        else None,
    )
    after = p.attempt
    for row in (settled.search, settled.extraction):
        if row is not None:
            assert row.credits is not None
            credited = p.journals[row.binding.operation_id].verify_credits(
                row.credits, row.credits.verified_at
            )
            # The fixture must post each real journal transition in order;
            # a two-revision jump is correctly refused by the product ledger.
            after = apply_official_web_journal(
                after, credited, policy_sha256=p.execution.policy.sha256, now=p.now()
            )
            after = apply_official_web_journal(
                after, row, policy_sha256=p.execution.policy.sha256, now=p.now()
            )
    lookup = WebAccountingLookup(
        ordinal=1,
        lookup_id=UUID(int=9010),
        worker_id=UUID(int=9011),
        claimed_at=p.now() - timedelta(seconds=1),
        lease_expires_at=p.now() + timedelta(seconds=119),
        finished_at=p.now(),
        outcome="matched",
        log_response_sha256="d" * 64,
        matched_operations=tuple(row.operation_id for row in waiting.sources),
    )
    ready = OfficialWebAccountingWait.model_validate(
        {
            **waiting.model_dump(),
            "lookups": (lookup,),
            "closed_at": p.now(),
            "close_reason": "ready",
        }
    )
    authorization = replace(
        p.worker.authorization, session=UUID(int=9012), credential_digest=b"r" * 32
    )
    worker = replace(
        p.worker,
        worker_id=UUID(int=9013),
        fence=p.worker.fence + 2,
        authorization=authorization,
    )
    return Recovery(
        p, initial, replace(p.captured, attempt=after), worker, ready, settled
    )


@pytest.mark.parametrize(
    "single_pending,source_failed", [(False, False), (True, False), (False, True)]
)
def test_recovery_reuses_sources_with_new_session_and_posted_budget(
    single_pending: bool,
    source_failed: bool,
) -> None:
    f = fixture(single_pending=single_pending, source_failed=source_failed)
    # Failed search retains independent Steam evidence and has no extraction.
    before = (
        f.captured.attempt.model_dump_json(),
        f.source.checkpoint.model_dump_json(),
        tuple(row.model_dump_json() for row in f.initial.web),
        len(f.source.calls),
    )
    value = f.rebuild()
    assert value.records == f.initial.records and value.scope == f.initial.scope
    assert value.model_binding(UUID(int=9014), now=f.source.now()).scope == value.scope
    assert all(
        row.actual_usd_nano is None and row.held_usd_nano == 0 for row in value.web
    )
    assert sum(row.assessed_usd_nano for row in value.web) == sum(
        row.binding.supplier_quote.reserve_usd_nano for row in value.web
    )
    assert all(row.binding.worker_id == f.source.worker.worker_id for row in value.web)
    assert all(
        row.binding.session_id != f.worker.authorization.session for row in value.web
    )
    assert all(row.binding.deadline_at < f.source.now() for row in value.web)
    assert before == (
        f.captured.attempt.model_dump_json(),
        f.source.checkpoint.model_dump_json(),
        tuple(row.model_dump_json() for row in f.initial.web),
        len(f.source.calls),
    )
    # Neither the settled snapshot nor the newer worker may redispatch old calls.
    with pytest.raises(ValueError, match="requires recovery"):
        prepare_official_web_search(
            f.captured,
            f.worker.product,
            f.source.execution.policy,
            f.source.quote,
            f.source.checkpoint,
            f.worker,
            now=f.source.started,
        )
    with pytest.raises(ValueError, match="requires recovery"):
        prepare_event_model_input(
            f.captured,
            f.worker.product,
            f.source.execution.policy,
            f.source.quote,
            f.source.checkpoint,
            f.worker,
            f.initial.journal,
            f.initial.projections,
            f.collected.search,
            f.collected.extraction,
            now=f.source.now(),
        )


@pytest.mark.parametrize(
    "fault",
    [
        "unposted",
        "unknown",
        "wait_open",
        "cancelled",
        "expired",
        "same_fence",
        "wrong_request",
        "wrong_checkpoint",
        "source_origin",
        "missing_source",
        "changed_seal",
        "current_policy",
    ],
)
def test_recovery_refuses_missing_authority_custody_or_fees(fault: str) -> None:
    f = fixture(single_pending=True)
    if fault == "unposted":
        f = replace(f, captured=f.source.captured)
    elif fault == "unknown":
        f = replace(f, collected=replace(f.collected, extraction=f.initial.web[-1]))
    elif fault == "wait_open":
        f = replace(
            f,
            waiting=f.waiting.model_copy(
                update={"closed_at": None, "close_reason": None}
            ),
        )
    elif fault in {"cancelled", "expired"}:
        closed = f.waiting.deadline_at if fault == "expired" else f.waiting.closed_at
        f = replace(
            f,
            waiting=f.waiting.model_copy(
                update={"close_reason": fault, "closed_at": closed}
            ),
        )
    elif fault == "same_fence":
        f = replace(f, worker=replace(f.worker, fence=f.source.worker.fence))
    elif fault in {"wrong_request", "wrong_checkpoint"}:
        key = "request_sha256" if fault == "wrong_request" else "checkpoint_sha256"
        f = replace(f, waiting=f.waiting.model_copy(update={key: "f" * 64}))
    elif fault == "source_origin":
        assert f.collected.search is not None
        # Search settled before the wait; pending extraction is the seal anchor.
        row = f.collected.search
        changed = row.model_copy(
            update={
                "binding": row.binding.model_copy(update={"worker_id": UUID(int=9900)})
            }
        )
        f = replace(f, collected=replace(f.collected, search=changed))
    elif fault == "missing_source":
        f = replace(f, collected=replace(f.collected, search=None))
    elif fault == "changed_seal":
        ref = f.waiting.sources[0].model_copy(update={"content_sha256": "f" * 64})
        f = replace(f, waiting=f.waiting.model_copy(update={"sources": (ref,)}))
    else:
        f.source.execution = f.source.execution.model_copy(
            update={
                "policy": f.source.execution.policy.model_copy(
                    update={"authorization_reference": "changed"}
                )
            }
        )
    before = f.captured.attempt.model_dump_json(), len(f.source.calls)
    with pytest.raises(ValueError):
        f.rebuild()
    assert before == (f.captured.attempt.model_dump_json(), len(f.source.calls))


def test_expired_current_session_and_phase_are_not_extended() -> None:
    f = fixture()
    expired = replace(
        f.worker.authorization, deadline=f.source.now(), idle_deadline=f.source.now()
    )
    with pytest.raises(SessionAuthorizationRequired):
        replace(f, worker=replace(f.worker, authorization=expired)).rebuild()
    assert f.source.checkpoint.current is not None
    f.source.seconds = int(
        (f.source.checkpoint.current.deadline_at - f.source.started).total_seconds()
    )
    with pytest.raises(ValueError):
        f.rebuild()

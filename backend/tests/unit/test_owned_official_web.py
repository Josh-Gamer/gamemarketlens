"""Owned discovery/extraction with real projections and mocked durable SQL.

This exercises worker scopes, transactions and HTTP ordering. It does not prove
database admission or reviewed C publication; native SQL has separate evidence.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.product_job_execution import (
    ProductJobExecution,
    product_job_execution_scope,
)
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.services.owned_official_web_phase import (
    CollectedOfficialWeb,
    OwnedOfficialWebPhase,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.official_web_projection import WebExtractSnapshot
from game_market_intel.sources.official_web_source import OfficialWebSourceError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import Case, case
    from test_official_web_page_permission import permission
    from test_official_web_source_turns import RecordingScheduler
else:
    from tests.unit.test_automatic_official_web_search import Case, case
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_official_web_source_turns import RecordingScheduler


class Probe:
    def __init__(self, value: Case | None = None) -> None:
        self.captured, self.quote, self.checkpoint, self.worker = value or case(
            page_permission=permission()
        )
        self.execution = self.captured.execution
        assert self.checkpoint.current is not None
        self.started = self.checkpoint.current.started_at
        self.seconds = 1
        self.attempt = self.captured.attempt
        self.revision = 4
        self.journals: dict[UUID, OfficialWebCollectionRecord] = {}
        self.pending: WebProductCommit | None = None
        self.active = False
        self.cancelled = False
        self.revoked = False
        self.fail_commit = ""
        self.commit_applies = False
        self.action = ""
        self.before_commit: Callable[[], None] = lambda: None
        self.trace: list[str] = []
        self.captures: list[int] = []
        self.calls: list[dict[str, Any]] = []
        self.http_status = {"search": 200, "extract": 200}
        self.http_timeout: str | None = None
        self.empty_search = False
        self.search_result_host = "studio.example.com"
        self.executor: ResearchReportSyncExecutor = InlineResearchReportExecutor()
        self.scheduler = RecordingScheduler()
        self.unit = MagicMock()
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.strategy.capture_automatic_news_phase.side_effect = self.capture
        self.unit.official_web_registration.revision_for.side_effect = self.current
        self.unit.official_web_registration.write.side_effect = self.write
        self.unit.official_web_collection.write.side_effect = self.write
        self.unit.commit.side_effect = self.commit
        self.factory = Mock(return_value=self.unit)

    def now(self) -> datetime:
        return self.started + timedelta(seconds=self.seconds)

    def scope(self) -> AbstractContextManager[ProductJobExecution]:
        lease = ProductJobLease(
            owner_user_id=self.worker.product.owner_user_id,
            request_id=self.worker.product.attempt_id,
            request_sha256=self.worker.product.request_sha256,
            worker_id=self.worker.worker_id,
            fence=self.worker.fence,
            claimed_at=self.started,
            expires_at=self.worker.authorization.deadline,
        )
        return product_job_execution_scope(
            lease, self.worker.authorization, now=self.now()
        )

    def check(self) -> None:
        if self.revoked:
            raise SessionAuthorizationRequired()

    def enter(self) -> Any:
        assert not self.active
        self.active = True
        self.pending = None
        return self.unit

    def leave(self, *_args: object) -> bool:
        self.active = False
        self.pending = None
        return False

    def capture(self, execution: Any) -> tuple[object, bytes, bytes, datetime]:
        assert self.active and execution == self.execution
        self.captures.append(self.revision)
        self.trace.append("capture")
        origin = {}
        if self.captured.site_receipt is not None:
            raw = canonical(self.captured.site_receipt)
            origin["site_receipt"] = {
                "content": raw.hex(),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        return (
            dict(
                execution=canonical(self.execution).hex(),
                attempt=self.attempt.model_dump(mode="json"),
                original=self.captured.original_bytes.hex(),
                target=canonical(self.captured.target).hex(),
                run_id=str(self.captured.run_id),
                candidate=None,
                prior_receipts=None,
                discovery=None,
                collection=None,
                bundle=None,
                **origin,
            ),
            canonical(self.execution.policy),
            canonical(self.checkpoint),
            self.now(),
        )

    def current(self, attempt: Any) -> int:
        assert self.active
        if attempt != self.attempt:
            raise ResearchCostUnavailable()
        return self.revision

    def write(self, attempt: Any, revision: int, journal: Any, **options: Any) -> Any:
        assert self.active and attempt == self.attempt and revision == self.revision
        self.action = options["action"] or "register"
        if self.action in {"register", "dispatch", "project"}:
            assert not completing_only()
        self.trace.append("write:" + self.action)
        after = apply_official_web_journal(
            attempt, journal, policy_sha256=options["policy_sha256"], now=self.now()
        )
        self.pending = WebProductCommit(journal, after, revision + 1)
        return self.pending

    def commit(self) -> None:
        assert self.active and self.pending is not None
        self.before_commit()
        fails = self.fail_commit == self.action
        if not fails or self.commit_applies:
            saved = self.pending
            self.journals[saved.journal.binding.operation_id] = saved.journal
            self.attempt, self.revision = saved.attempt, saved.product_revision
            self.trace.append("commit:" + self.action)
        if fails:
            raise RuntimeError("Synthetic acknowledgement loss")

    def key(self) -> SecretStr:
        assert not self.active
        self.trace.append("key")
        return SecretStr("synthetic-not-a-provider-key")

    async def handle(self, request: httpx.Request) -> httpx.Response:
        assert not self.active
        call = json.loads(request.content)
        self.calls.append(call)
        action = request.url.path.strip("/")
        self.trace.append("http:" + action)
        sent = [row for row in self.journals.values() if row.state == "dispatched"]
        assert len(sent) == 1
        assert sent[0].binding.context == self.worker.product
        assert sent[0].binding.worker_id == self.worker.worker_id
        assert self.trace[-2] == "commit:dispatch"
        self.seconds += 3
        if self.http_timeout == action:
            raise httpx.ReadTimeout("Synthetic transport timeout", request=request)
        if action == "search":
            results = (
                []
                if self.empty_search
                else [
                    dict(
                        url=f"https://{self.search_result_host}/news/{i}",
                        title=f"Event {i}",
                    )
                    for i in range(5)
                ]
            )
            body = dict(query=call["query"], results=results, usage={"credits": 1})
        else:
            assert action == "extract"
            body = dict(
                results=[
                    dict(url=call["urls"][0], raw_content="Useful saved page excerpt.")
                ],
                failed_results=[
                    dict(url=call["urls"][1], error="Synthetic unavailable page")
                ],
                usage={"credits": 1},
            )
        return httpx.Response(self.http_status[action], json=body)

    async def run(self) -> CollectedOfficialWeb:
        phase = OwnedOfficialWebPhase(
            self.factory,
            self.executor,
            SourceAcquisitionGate(scheduler=self.scheduler),
            api_key=self.key,
            transport=httpx.MockTransport(self.handle),
            clock=self.now,
        )
        return await phase.execute(
            self.execution,
            self.quote,
            cancelled=lambda: self.cancelled,
            check=self.check,
        )


def test_owned_search_then_extraction_recaptures_and_commits_before_http() -> None:
    probe = Probe()
    original, before = probe.captured.original_bytes, probe.attempt
    with probe.scope():
        result = asyncio.run(probe.run())
    assert result.omission is None and result.search is not None
    assert result.extraction is not None
    assert isinstance(result.extraction.snapshot, WebExtractSnapshot)
    pages = result.extraction.snapshot.pages
    assert [page.status for page in pages] == [
        "extracted",
        "provider_failed",
        "not_returned",
    ]
    assert pages[0].excerpt == "Useful saved page excerpt."
    assert all(page.subject_relevance == "unreviewed" for page in pages)
    assert probe.calls[1]["urls"] == [
        f"https://studio.example.com/news/{i}" for i in range(3)
    ]
    assert probe.captures == [4, 8] and probe.revision == 12
    assert [work.step for work in probe.scheduler.work] == [
        "official-web-search",
        "official-web-extract",
    ]
    assert all(
        row.binding.created_at == probe.started
        for row in (result.search, result.extraction)
    )
    assert result.search.binding.deadline_at == probe.started + timedelta(seconds=120)
    assert result.extraction.binding.deadline_at == (
        probe.started + timedelta(seconds=240)
    )
    assert all(row.actual_usd_nano is None for row in probe.journals.values())
    assert sum(row.held_usd_nano for row in probe.journals.values()) == 300
    assert probe.attempt.attempt_id == before.attempt_id
    assert probe.attempt.original == before.original and probe.attempt.result is None
    assert probe.attempt.spent_units == before.spent_units
    assert probe.captured.original_bytes == original
    assert not probe.active and probe.scheduler.state.active == 0


@pytest.mark.parametrize("action", ["search", "extract"])
@pytest.mark.parametrize("failure", ["upstream", "timeout"])
def test_ordinary_source_failure_keeps_original_and_acknowledged_outcomes(
    action: str, failure: str
) -> None:
    probe = Probe()
    if failure == "upstream":
        probe.http_status[action] = 503
    else:
        probe.http_timeout = action
    before = probe.attempt.original
    with probe.scope():
        result = asyncio.run(probe.run())
    assert result.omission == (
        "search_unavailable" if action == "search" else "extraction_unavailable"
    )
    failed = result.search if action == "search" else result.extraction
    assert failed is not None and failed.state == "finished"
    assert failed.snapshot is None
    assert failed.failure == (
        "web_upstream" if failure == "upstream" else "web_timeout"
    )
    assert failed.actual_usd_nano is None and failed.held_usd_nano > 0
    assert probe.attempt.original == before and probe.attempt.result is None
    assert len(probe.calls) == (1 if action == "search" else 2)
    if action == "extract":
        assert result.search is not None and result.search.snapshot is not None
    assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0


@pytest.mark.parametrize("reason", ["host", "pages", "empty"])
def test_local_omission_never_invents_http_or_a_new_permission(reason: str) -> None:
    value = case(
        urls=() if reason == "host" else ("https://studio.example.com/game",),
        page_permission=None if reason == "pages" else permission(),
    )
    probe = Probe(value)
    probe.empty_search = reason == "empty"
    with probe.scope():
        result = asyncio.run(probe.run())
    assert (
        result.omission
        == {
            "host": "no_eligible_official_host",
            "pages": "page_permission_unavailable",
            "empty": "no_candidates",
        }[reason]
    )
    assert result.extraction is None
    assert len(probe.calls) == (0 if reason == "host" else 1)
    assert probe.trace.count("key") == len(probe.calls)
    assert probe.attempt.original == value[0].attempt.original
    # Omission is not settlement or permission to release other source holds.
    assert probe.attempt.result is None


@pytest.mark.parametrize("action", ["register", "dispatch", "observe"])
@pytest.mark.parametrize("committed", [False, True])
def test_ambiguous_commit_stops_without_retry_or_false_source_gap(
    action: str, committed: bool
) -> None:
    probe = Probe()
    probe.fail_commit, probe.commit_applies = action, committed
    with probe.scope(), pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.run())
    assert probe.trace.count("write:" + action) == 1
    assert len(probe.calls) == (1 if action == "observe" else 0)
    assert probe.attempt.result is None and not probe.active
    assert all(row.actual_usd_nano is None for row in probe.journals.values())


@pytest.mark.parametrize("fault", ["cancelled", "revoked", "no_worker", "permission"])
def test_execution_and_permission_failures_are_hard_stops(fault: str) -> None:
    probe = Probe()
    if fault == "no_worker":
        with pytest.raises(SessionAuthorizationRequired):
            asyncio.run(probe.run())
    else:
        probe.cancelled = fault == "cancelled"
        probe.revoked = fault == "revoked"
        if fault == "permission":
            probe.http_status["search"] = 403
        with (
            probe.scope(),
            pytest.raises(
                (
                    SessionAuthorizationRequired,
                    ResearchCostUnavailable,
                    OfficialWebSourceError,
                )
            ),
        ):
            asyncio.run(probe.run())
    assert len(probe.calls) == (1 if fault == "permission" else 0)
    assert probe.attempt.result is None and not probe.active


def test_cancelled_registration_drains_commit_but_does_not_send_or_restart() -> None:
    probe = Probe()
    before = probe.attempt
    probe.executor = BffWorkerExecutor()
    entered, release = Event(), Event()

    def pause() -> None:
        if probe.action == "register":
            entered.set()
            assert release.wait(5)

    probe.before_commit = pause

    async def run() -> None:
        with probe.scope():
            task = asyncio.create_task(probe.run())
            try:
                for _ in range(100):
                    if entered.is_set():
                        break
                    await asyncio.sleep(0.01)
                assert entered.is_set()
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert len(probe.journals) == 1
            saved = next(iter(probe.journals.values()))
            assert saved.state == "released" and saved.dispatched_at is None
            assert saved.held_usd_nano == saved.held_credits == 0
            assert probe.trace.count("write:release") == 1
            assert probe.attempt.dispatched == before.dispatched
            assert probe.attempt.original == before.original
            assert probe.attempt.spent_units == before.spent_units
            assert probe.attempt.result is None
            with pytest.raises(ValueError, match="requires recovery"):
                await probe.run()
        assert probe.calls == [] and "key" not in probe.trace and not probe.active

    asyncio.run(run())

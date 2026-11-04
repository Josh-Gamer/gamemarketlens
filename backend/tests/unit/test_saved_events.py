"""Mixed saved outcome creation/reading with synthetic source and model records."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import ProductExecutionBinding
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.news_review import (
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
    publishable_events,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.saved_events import (
    EventSaveEvidence,
    SavedEventOutcome,
    SavedEventWeb,
)
from game_market_intel.research_reports.saved_news import (
    ReviewedSavedNews,
    SavedNewsOutcome,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_event_model_input import acquire, prepared, verified
    from test_news_agents import Client
    from test_news_events import words
    from test_official_web_evidence import candidate
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_event_model_input import acquire, prepared, verified
    from tests.unit.test_news_agents import Client
    from tests.unit.test_news_events import words
    from tests.unit.test_official_web_evidence import candidate
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


@dataclass(frozen=True)
class Fixture:
    value: SavedEventOutcome
    evidence: EventSaveEvidence
    probe: Probe

    def read(self, *, now: Any = None, **changes: Any) -> SavedEventOutcome:
        evidence = self.evidence
        options = dict(
            context=self.value.context,
            seal=self.value.validate_creation(evidence),
            attempt=evidence.completion.attempt,
            model_completion=evidence.completion.complete(self.value.artifact),
            now=now or self.value.completed_at,
        )
        return self.value.validate_read(
            evidence.before.original_bytes, **{**options, **changes}
        )


def fixture(
    source: str = "mixed",
    *,
    rejected: bool = False,
    finite: bool = False,
    private: bool = False,
    web_failure: tuple[str, str] | None = None,
    probe: Probe | None = None,
    settle: Callable[
        [OfficialWebCollectionRecord | None], OfficialWebCollectionRecord | None
    ] = verified,
) -> Fixture:
    p = probe or Probe(
        case(
            urls=None if source == "steam" else ("https://studio.example.com",),
            page_permission=permission(
                retention_until=None if not finite else permission().retention_until,
                display=not private,
                export=not private,
            ),
        )
    )
    if web_failure is not None:
        action, reason = web_failure
        if reason == "upstream":
            p.http_status[action] = 503
        else:
            p.http_timeout = action
    raw = acquire(p)
    collected = replace(
        raw, search=settle(raw.search), extraction=settle(raw.extraction)
    )
    value = prepared(p, collected, usable=source != "web")
    return publication_fixture(p, value, rejected=rejected)


def publication_fixture(
    p: Probe,
    value: PreparedEventInput,
    *,
    rejected: bool = False,
    before: AutomaticNewsInput | None = None,
    worker: ProductJobExecution | None = None,
    accounting_wait: OfficialWebAccountingWait | None = None,
) -> Fixture:
    """Reuse the same synthetic model/publication proof after either input path."""
    model = value.model_binding(UUID(int=300), now=p.now())
    finished = p.now() + timedelta(seconds=2)
    events = tuple(candidate(row, f"event-{i}") for i, row in enumerate(value.records))
    draft = NewsEventDraft(events=events, limitations=words("Retained input only."))
    review = NewsEventReview(
        decisions=tuple(
            NewsEventDecision(
                event_id=row.event_id,
                status="reject"
                if rejected and row.event_id == "event-0"
                else "limited",
                reason=EventWording.model_validate(
                    words("Synthetic review; real model quality is untested.")
                ),
                checked_record_sha256=tuple(
                    quote.record_sha256 for quote in row.quotes
                ),
            )
            for row in events
        ),
        checked_record_sha256=tuple(row.sha256 for row in value.records),
        coverage="complete_for_retained_input",
        omitted_record_sha256=(),
        limitations=words("Uncollected content is not known."),
    )
    artifact = generate_news_events(
        value.records,
        owner_user_id=str(model.owner_user_id),
        product_request_id=str(model.attempt_id),
        synthetic=True,
        analysis_id=model.operation_id,
        client=Client((draft, review)),
        model=model.cost.model,
        cost=model.cost,
        clock=lambda: finished,
        check=lambda: None,
    )
    after = before.attempt if before is not None else p.attempt
    for row in value.web:
        after = apply_official_web_journal(
            after, row, policy_sha256=p.execution.policy.sha256, now=p.now()
        )
    observations = []
    stages: tuple[Literal["extraction", "synthesis"], ...] = ("extraction", "synthesis")
    for index, stage in enumerate(stages):
        request = ModelRequestBinding(
            operation_id=model.operation_id,
            stage=stage,
            model=model.cost.model,
            request_sha256=("c" if index == 0 else "d") * 64,
        )
        after = after.claim_bound(
            ProductExecutionBinding(kind="news", request=request),
            p.now() if index == 0 else finished,
        ).settle_bound("news", model.operation_id, stage, index + 1, finished)
        observations.append(
            ModelExecutionObservation(
                binding=request,
                response_id="resp_synthetic_" + stage,
                status="completed",
                response_sha256=("e" if index == 0 else "f") * 64,
            )
        )
    completion = NewsCompletionInput(
        version="news-completion-input-v2",
        binding=model,
        records=value.records,
        attempt=after,
        observations=(observations[0], observations[1]),
        spent_usd_nano=(1, 2),
        closed_at=finished,
        captured_at=finished,
    )
    saved = SavedEventOutcome(
        collection=value.journal,
        web=tuple(SavedEventWeb.capture(row) for row in value.web),
        model=model,
        artifact=artifact,
        completed_at=finished,
    )
    evidence = EventSaveEvidence(
        before=before or p.captured,
        policy=p.execution.policy,
        quote=p.quote,
        checkpoint=p.checkpoint,
        worker=worker or p.worker,
        journal=value.journal,
        projections=value.projections,
        web=value.web,
        completion=completion,
        accounting_wait=accounting_wait,
    )
    return Fixture(saved, evidence, p)


@pytest.mark.parametrize("source", ["mixed", "web", "steam"])
def test_versioned_creation_disk_reopen_keeps_original_and_one_product(
    source: str, tmp_path: Path
) -> None:
    f = fixture(source)
    before = f.evidence.completion.attempt.model_dump_json()
    seal = f.value.validate_creation(f.evidence)
    path = tmp_path / "saved-event.json"
    path.write_bytes(f.value.to_bytes())
    reread = SavedEventOutcome.model_validate_json(path.read_bytes())
    assert reread == f.value
    assert (
        reread.validate_read(
            f.evidence.before.original_bytes,
            context=f.value.context,
            seal=seal,
            attempt=f.evidence.completion.attempt,
            model_completion=f.evidence.completion.complete(f.value.artifact),
            now=f.value.completed_at + timedelta(days=1)
            if source == "web"
            else f.value.completed_at,
        )
        == f.value
    )
    assert before == f.evidence.completion.attempt.model_dump_json()
    assert f.evidence.before.attempt.original == f.evidence.completion.attempt.original
    assert not f.evidence.completion.attempt.successful_report
    assert f.evidence.completion.attempt.result is None
    assert f.value.model.scope is not None
    assert f.value.collection.closed_at is not None
    assert f.value.collection.closed_at < f.value.model.deadline_at
    if source != "steam":
        assert [page.status for page in f.value.web[-1].pages] == [
            "extracted",
            "provider_failed",
            "not_returned",
        ]
        assert "excerpt" not in type(f.value.web[-1].pages[0]).model_fields
        assert all(row.credits is None for row in f.evidence.web)
        assert all(row.money is not None for row in f.evidence.web)


@pytest.mark.parametrize(
    "field", ["web", "collection", "completion", "checkpoint", "projections", "policy"]
)
def test_creation_requires_independently_recaptured_exact_custody(field: str) -> None:
    f = fixture()
    if field == "web":
        changed = replace(f.evidence, web=f.evidence.web[:1])
    elif field == "collection":
        changed = replace(
            f.evidence, journal=f.evidence.journal.model_copy(update={"revision": 99})
        )
    elif field == "completion":
        changed = replace(
            f.evidence,
            completion=f.evidence.completion.model_copy(
                update={"spent_usd_nano": (0, 0)}
            ),
        )
    elif field == "checkpoint":
        changed = replace(
            f.evidence,
            checkpoint=f.evidence.checkpoint.model_copy(
                update={"quote_sha256": "0" * 64}
            ),
        )
    elif field == "policy":
        changed = replace(
            f.evidence,
            policy=f.evidence.policy.model_copy(
                update={"authorization_reference": "other"}
            ),
        )
    else:
        changed = replace(f.evidence, projections=())
    with pytest.raises(ValueError):
        f.value.validate_creation(changed)


@pytest.mark.parametrize(
    "field", ["context", "seal", "attempt", "model_completion", "time"]
)
def test_read_cannot_cross_owner_or_hide_missing_fees(field: str) -> None:
    f = fixture()
    changes: dict[str, Any] = {}
    if field == "context":
        changes[field] = replace(f.value.context, owner_user_id=UUID(int=999))
    elif field == "seal":
        changes[field] = f.value.validate_creation(f.evidence).model_copy(
            update={"outcome_sha256": "0" * 64}
        )
    elif field == "attempt":
        after = f.evidence.completion.attempt
        charges = (
            after.source_charges[0].model_copy(update={"receipt": None}),
            *after.source_charges[1:],
        )
        changes[field] = after.model_copy(update={"source_charges": charges})
    elif field == "model_completion":
        changes[field] = f.evidence.completion.complete(f.value.artifact).model_copy(
            update={"spent_usd_nano": (0, 0)}
        )
    else:
        changes["now"] = f.value.completed_at - timedelta(seconds=1)
    with pytest.raises(ValueError):
        f.read(**changes)


@pytest.mark.parametrize(
    "field", ["kind", "binding_sha256", "candidate_count", "pages"]
)
def test_tampered_page_gap_or_source_identity_cannot_be_saved(field: str) -> None:
    f = fixture()
    raw = f.value.model_dump(mode="json")
    source = raw["web"][1]
    source[field] = {
        "kind": "search",
        "binding_sha256": "0" * 64,
        "candidate_count": 4,
        "pages": [],
    }[field]
    with pytest.raises(ValueError):
        SavedEventOutcome.model_validate_json(json.dumps(raw)).validate_creation(
            f.evidence
        )


def test_explicit_external_retention_remains_independent_of_execution_expiry() -> None:
    f = fixture("web", finite=True)
    until = f.value.artifact.records[0].use.retention_until
    assert until is not None
    assert f.read() == f.value
    with pytest.raises(ValueError, match="retention"):
        f.read(now=until)
    permanent = fixture("web")
    assert (
        permanent.read(now=permanent.value.model.deadline_at + timedelta(days=30))
        == permanent.value
    )


def test_unknown_cost_is_not_zero_and_cannot_be_published() -> None:
    f = fixture("web")
    raw = f.value.model_dump(mode="json")
    raw["web"][0]["money"] = None
    with pytest.raises(ValueError):
        SavedEventOutcome.model_validate_json(json.dumps(raw))
    before = f.probe.attempt.model_dump_json()
    with pytest.raises(ValueError):
        f.value.validate_creation(
            replace(
                f.evidence,
                completion=f.evidence.completion.model_copy(
                    update={"attempt": f.probe.attempt}
                ),
            )
        )
    assert before == f.probe.attempt.model_dump_json()


@pytest.mark.parametrize(
    "rejected,private", [(True, False), (False, True), (True, True)]
)
def test_rejected_analysis_and_display_limits_survive_reopen_without_success(
    rejected: bool,
    private: bool,
) -> None:
    f = fixture("web", rejected=rejected, private=private)
    reread = f.read()
    assert reread.artifact.review.decisions[0].status == (
        "reject" if rejected else "limited"
    )
    for channel in ("web", "pdf"):
        assert (
            publishable_events(
                reread.artifact,
                owner_user_id=str(reread.context.owner_user_id),
                channel=channel,
                now=reread.completed_at,
                check=lambda: None,
            )
            == ()
        )
    assert f.evidence.completion.attempt.result is None
    assert not f.evidence.completion.attempt.successful_report


@pytest.mark.parametrize("action", ["search", "extract"])
@pytest.mark.parametrize("reason", ["timeout", "upstream"])
def test_failed_web_source_does_not_discard_independent_steam_evidence(
    action: str,
    reason: str,
) -> None:
    # Provider I/O is mocked. The fixture supplies a separate known USD receipt;
    # an ordinary content failure never authorizes guessing that fee.
    f = fixture(web_failure=(action, reason))
    reread = f.read()
    failed = next(row for row in reread.web if row.kind == action)
    assert failed.failure == "web_" + reason
    assert failed.money is not None
    assert failed.pages == ()
    assert len(reread.artifact.records) == 1
    assert reread.artifact.records[0].version == "retained-news-excerpt-v1"
    assert (
        len(
            publishable_events(
                reread.artifact,
                owner_user_id=str(reread.context.owner_user_id),
                channel="web",
                now=reread.completed_at,
                check=lambda: None,
            )
        )
        == 1
    )
    assert len(f.probe.calls) == (1 if action == "search" else 2)
    assert not f.evidence.completion.attempt.successful_report


def test_saved_read_rejects_altered_source_money_without_mutating_ledger() -> None:
    f = fixture()
    before = f.evidence.completion.attempt
    charge = before.source_charges[0]
    assert charge.receipt is not None and charge.receipt.money is not None
    money = charge.receipt.money.model_copy(update={"actual_units": 1})
    receipt = charge.receipt.model_copy(update={"money": money})
    changed = before.model_copy(
        update={
            "source_charges": (
                charge.model_copy(update={"receipt": receipt}),
                *before.source_charges[1:],
            )
        }
    )
    with pytest.raises(ValueError, match="durable product fee"):
        f.read(attempt=changed)
    assert before.source_charges[0] == charge
    assert charge.receipt.money.actual_units == 0


def test_legacy_envelope_and_completion_cannot_silently_accept_mixed_custody() -> None:
    f = fixture("web")
    with pytest.raises(ValueError):
        ReviewedSavedNews(model=f.value.model, artifact=f.value.artifact)
    with pytest.raises(ValueError):
        SavedNewsOutcome.model_validate_json(f.value.to_bytes())
    raw = f.evidence.completion.model_dump(mode="json")
    raw["version"] = "news-completion-input-v1"
    with pytest.raises(ValueError, match="version"):
        NewsCompletionInput.model_validate_json(json.dumps(raw))

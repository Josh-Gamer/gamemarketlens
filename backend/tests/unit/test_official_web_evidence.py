"""Exact webpage custody and mixed event review; no external collection or model."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.event_evidence import (
    EVENT_EXCERPT,
    RetainedEventExcerpt,
    event_excerpt,
    event_model_input,
    event_subject,
    require_event_inventory,
)
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    NewsEventQuote,
    build_event_input,
    validate_event_candidates,
)
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
    event_review_input,
    event_support,
    publishable_events,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_evidence import (
    RetainedOfficialWebExcerpt,
    retained_official_web_excerpts,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_projection import WebExtractSnapshot

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_news_agents import Client
    from test_news_events import words
    from test_news_evidence import NOW, OWNER, REQUEST
    from test_news_relations import record
    from test_news_review import artifact
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_news_agents import Client
    from tests.unit.test_news_events import words
    from tests.unit.test_news_evidence import NOW, OWNER, REQUEST
    from tests.unit.test_news_relations import record
    from tests.unit.test_news_review import artifact
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


def acquired(
    *, all_pages: bool = False, **uses: Any
) -> tuple[OfficialWebCollectionRecord, datetime]:
    class PagesProbe(Probe):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            response = await super().handle(request)
            if all_pages and request.url.path == "/extract":
                body = response.json()
                body["results"] = [
                    dict(url=url, raw_content=f"Saved synthetic update {index}.")
                    for index, url in enumerate(self.calls[-1]["urls"])
                ]
                body["failed_results"] = []
                return httpx.Response(200, json=body)
            return response

    probe = PagesProbe(case(page_permission=permission(retention_until=None, **uses)))
    with probe.scope():
        collected = asyncio.run(probe.run())
    assert collected.extraction is not None
    return collected.extraction, probe.now()


def web_records(**uses: Any) -> tuple[RetainedOfficialWebExcerpt, ...]:
    journal, now = acquired(**uses)
    return retained_official_web_excerpts(journal, now=now)


def candidate(
    source: RetainedEventExcerpt, name: str = "event-one"
) -> NewsEventCandidate:
    return NewsEventCandidate(
        event_id=name,
        subject_id=event_subject(source),
        title=EventWording.model_validate(words("A bounded source account")),
        summary=EventWording.model_validate(
            words("The retained excerpt reports a synthetic update.")
        ),
        state="undetermined",
        quotes=(
            NewsEventQuote(record_sha256=source.sha256, text=event_excerpt(source)),
        ),
        occurred=None,
        planned=None,
        updated=None,
        relation="none",
        related_event_id=None,
    )


def compose(
    records: tuple[RetainedEventExcerpt, ...],
    events: tuple[NewsEventCandidate, ...],
    *,
    rejected: frozenset[str] = frozenset(),
) -> tuple[NewsEventArtifact, Client]:
    draft = NewsEventDraft(events=events, limitations=words("Only retained excerpts."))
    indexed = {row.event_id: row for row in events}
    review = NewsEventReview(
        decisions=tuple(
            NewsEventDecision(
                event_id=row.event_id,
                status="reject" if row.event_id in rejected else "limited",
                reason=EventWording.model_validate(
                    words("Synthetic reviewer decision; real quality is untested.")
                ),
                checked_record_sha256=tuple(sorted(event_support(row, indexed))),
            )
            for row in events
        ),
        checked_record_sha256=tuple(
            sorted(row.sha256 for row in records if row.use.model_text)
        ),
        coverage="complete_for_retained_input",
        omitted_record_sha256=(),
        limitations=words("No inference about uncollected content."),
    )
    first = records[0]
    now = max(NOW, *(row.retrieved_at for row in records))
    client = Client((draft, review))
    result = generate_news_events(
        records,
        owner_user_id=first.use.owner_user_id,
        product_request_id=first.use.product_request_id,
        synthetic=True,
        analysis_id=UUID("00000000-0000-0000-0000-000000000003"),
        client=client,
        model="synthetic-model",
        clock=lambda: now,
        check=lambda: None,
    )
    return result, client


def test_finished_pages_keep_individual_gaps_and_unknown_costs() -> None:
    journal, now = acquired()
    before = journal.model_dump_json()
    saved = retained_official_web_excerpts(journal, now=now)
    assert len(saved) == 1
    source = saved[0]
    assert isinstance(journal.snapshot, WebExtractSnapshot)
    assert [row.status for row in journal.snapshot.pages] == [
        "extracted",
        "provider_failed",
        "not_returned",
    ]
    assert source.page == journal.snapshot.pages[0]
    assert source.use.binding_sha256 == journal.binding.sha256
    assert source.use.page_sha256 == fingerprint(source.page.model_dump(mode="json"))
    assert source.use.owner_user_id == str(journal.binding.owner_user_id)
    assert source.use.product_request_id == str(journal.binding.attempt_id)
    assert journal.actual_usd_nano is None and journal.held_usd_nano > 0
    assert journal.model_dump_json() == before
    assert EVENT_EXCERPT.validate_json(source.model_dump_json()) == source


def test_later_money_settlement_does_not_rewrite_evidence_identity() -> None:
    journal, now = acquired()
    original = retained_official_web_excerpts(journal, now=now)
    later = now + timedelta(seconds=1)
    settled = journal.verify_money(
        WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="e" * 64,
            actual_usd_nano=1,
            verified_at=later,
        ),
        later,
    )
    assert settled.actual_usd_nano == 1 and journal.actual_usd_nano is None
    assert retained_official_web_excerpts(settled, now=later) == original


def test_page_dates_authorship_and_subject_relevance_remain_unknown() -> None:
    source = web_records()[0]
    evidence = source.evidence(source.use.owner_user_id, source.retrieved_at)
    assert evidence.source_url == source.page.candidate.url
    assert evidence.attribution == "studio.example.com"
    assert evidence.original_sha256 == source.sha256
    assert evidence.statement == "Useful saved page excerpt."
    payload = event_model_input(
        (source,), owner_user_id=source.use.owner_user_id, now=source.retrieved_at
    )[0]
    meta = payload["publication"]
    assert isinstance(meta, dict)
    assert all(
        meta[key] is None
        for key in (
            "published_at",
            "occurred_at",
            "planned_for",
            "updated_at",
            "author",
        )
    )
    assert meta["title_origin"] == "unverified_discovery_metadata"
    assert meta["subject_relevance"] == "requires_content_review"
    assert meta["publisher_verified"] is False
    assert meta["reading_extent"] == "provider_extracted_excerpt"


def test_saved_custody_survives_execution_expiry_but_not_external_retention() -> None:
    journal, now = acquired()
    source = retained_official_web_excerpts(journal, now=now)[0]
    source.require_retained(
        source.use.owner_user_id, journal.binding.deadline_at + timedelta(days=1)
    )
    with pytest.raises(ValueError, match="retention"):
        source.require_retained(str(UUID(int=77)), now)
    value = source.model_dump()
    value["use"] = {
        **value["use"],
        "custody": "external_deadline",
        "retention_until": now + timedelta(seconds=1),
    }
    limited = RetainedOfficialWebExcerpt.model_validate(value)
    with pytest.raises(ValueError, match="retention"):
        limited.require_retained(limited.use.owner_user_id, now + timedelta(seconds=1))


@pytest.mark.parametrize("field", ["page_sha256", "request_sha256"])
def test_changed_custody_hash_cannot_enter_evidence(field: str) -> None:
    value = web_records()[0].model_dump()
    value["use"][field] = "f" * 64
    with pytest.raises(ValueError, match="custody"):
        RetainedOfficialWebExcerpt.model_validate(value)


def test_future_journal_and_missing_snapshot_cannot_become_retained_pages() -> None:
    journal, now = acquired()
    with pytest.raises(ValueError):
        retained_official_web_excerpts(journal, now=now - timedelta(days=1))
    with pytest.raises(ValueError):
        retained_official_web_excerpts(
            journal.model_copy(update={"snapshot": None}), now=now
        )


def test_only_web_evidence_uses_two_existing_roles_and_keeps_unknown_dates() -> None:
    source = web_records()[0]
    result, client = compose((source,), (candidate(source),))
    assert len(client.calls) == 2
    assert all(call["store"] is False for call in client.calls)
    assert result.schema_version == "news-event-artifact-v2"
    assert all(row.version == "news-agents-v2" for row in result.roles)
    assert "extracted" in str(client.calls[0]["instructions"])
    assert "domain filter" in str(client.calls[1]["instructions"])
    assert result.draft.events[0].occurred is None
    assert NewsEventArtifact.model_validate_json(result.model_dump_json()) == result
    visible = publishable_events(
        result,
        owner_user_id=source.use.owner_user_id,
        channel="web",
        now=result.generated_at,
        check=lambda: None,
    )
    assert len(visible) == 1 and not visible[0].independent_fact_confirmation


def test_mixed_review_retains_steam_when_a_web_candidate_is_rejected() -> None:
    web = web_records()[0]
    steam = record(
        owner_user_id=web.use.owner_user_id,
        product_request_id=web.use.product_request_id,
        subject=event_subject(web),
    )
    source = (steam, web)
    result, _ = compose(
        source,
        (candidate(steam), candidate(web, "event-page")),
        rejected=frozenset({"event-page"}),
    )
    visible = publishable_events(
        result,
        owner_user_id=web.use.owner_user_id,
        channel="web",
        now=result.generated_at,
        check=lambda: None,
    )
    assert [row.event.event_id for row in visible] == ["event-one"]
    assert len(result.records) == 2 and len(result.draft.events) == 2
    assert result.review.decisions[1].status == "reject"


@pytest.mark.parametrize("bad", ["subject", "quote", "discovery_title"])
def test_quotes_cannot_use_wrong_subject_unretained_text_or_search_title(
    bad: str,
) -> None:
    source = web_records()[0]
    value = candidate(source).model_dump()
    if bad == "subject":
        value["subject_id"] = "different-game"
    else:
        value["quotes"][0]["text"] = (
            "Invented content." if bad == "quote" else source.page.candidate.title
        )
    wrong = NewsEventCandidate.model_validate(value)
    with pytest.raises(ValueError, match="quote"):
        validate_event_candidates(
            (source,),
            (wrong,),
            owner_user_id=source.use.owner_user_id,
            product_request_id=source.use.product_request_id,
            synthetic=True,
            now=source.retrieved_at,
        )


@pytest.mark.parametrize("purpose", ["model_text", "display", "export"])
def test_page_purpose_is_checked_for_each_channel(purpose: str) -> None:
    source = web_records(**{purpose: False})[0]
    if purpose == "model_text":
        client = Client(())
        with pytest.raises(ValueError, match="No model-permitted"):
            generate_news_events(
                (source,),
                owner_user_id=source.use.owner_user_id,
                product_request_id=source.use.product_request_id,
                synthetic=True,
                analysis_id=UUID(int=3),
                client=client,
                model="synthetic-model",
                clock=lambda: source.retrieved_at,
                check=lambda: None,
            )
        assert not client.calls
        return
    result, _ = compose((source,), (candidate(source),))
    visible = publishable_events(
        result,
        owner_user_id=source.use.owner_user_id,
        channel="web" if purpose == "display" else "pdf",
        now=result.generated_at,
        check=lambda: None,
    )
    assert visible == ()


def test_inventory_preserves_separate_steam_and_web_bounds() -> None:
    web = web_records(all_pages=True)
    assert len(web) == 3
    steam = tuple(
        record(
            gid=str(99001 + index),
            owner_user_id=web[0].use.owner_user_id,
            product_request_id=web[0].use.product_request_id,
        )
        for index in range(20)
    )
    require_event_inventory((*steam, *web))
    visible = event_model_input(
        (*steam, *web),
        owner_user_id=web[0].use.owner_user_id,
        now=max(NOW, web[0].retrieved_at),
    )
    assert len(visible) == 23
    for over in ((*steam, steam[0]), (*web, web[0])):
        with pytest.raises(ValueError, match="inventory"):
            require_event_inventory(over)


def test_mixed_versions_and_review_manifest_mismatch_are_rejected() -> None:
    source = web_records()[0]
    saved, _ = compose((source,), (candidate(source),))
    for path in ("schema_version", "role", "review"):
        value = saved.model_dump()
        if path == "schema_version":
            value[path] = "news-event-artifact-v1"
        elif path == "role":
            value["roles"][0]["version"] = "news-agents-v1"
        else:
            value["review"]["checked_record_sha256"] = ("a" * 64,)
        with pytest.raises(ValueError):
            NewsEventArtifact.model_validate(value)


def test_legacy_steam_input_review_and_artifact_bytes_remain_exact() -> None:
    saved = artifact()
    context: dict[str, Any] = dict(
        owner_user_id=OWNER, product_request_id=REQUEST, synthetic=True, now=NOW
    )
    assert hashlib.sha256(saved.model_dump_json().encode()).hexdigest() == (
        "00cb04b6c8602c8ec00a859ae372391b004bb21047bb2604758bdc9095b6d15a"
    )
    assert fingerprint(build_event_input(saved.records, **context)) == (
        "c89b8a2e0911dd309a7b7f9b19e07e50af77a27e30fbdf2b71b8da98209b736f"
    )
    assert fingerprint(event_review_input(saved.records, saved.draft, **context)) == (
        "2ec6ae45b40cc198cbc20ae0237955227f399870b4a1efec33259484e9220f50"
    )
    assert (
        json.loads(saved.model_dump_json())["schema_version"]
        == "news-event-artifact-v1"
    )

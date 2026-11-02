"""Original-clock mixed preparation; authenticated HTTP is simulated, no model."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    prepare_event_model_input,
)
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.owned_official_web_phase import CollectedOfficialWeb
from game_market_intel.sources.steam_news import project_steam_news

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


def steam(
    probe: Probe, *, usable: bool = False
) -> tuple[NewsCollectionRun, tuple[RetainedNewsProjection, ...]]:
    captured = probe.captured
    binding = prepare_news_phase(
        captured,
        probe.worker.product,
        captured.execution.policy,
        probe.quote,
        probe.checkpoint,
        now=probe.started,
    )
    now = probe.started + timedelta(seconds=1)
    plan = binding.plan
    rows, projections = [], []
    for source in plan.sources if plan else ():
        prior = NewsCollectionReceipt(
            source_sha256=fingerprint(source.model_dump(mode="json")),
            updated_at=probe.started,
        ).advance("dispatched", now)
        if not usable:
            rows.append(prior.transport_failed("news_timeout", now))
            continue
        body = json.dumps(
            dict(
                appnews=dict(
                    appid=source.request.steam_app_id,
                    newsitems=[
                        dict(
                            appid=source.request.steam_app_id,
                            gid="123",
                            title="Synthetic news",
                            url="https://example.test/news",
                            contents="An independently retained Steam update.",
                            date=int((probe.started - timedelta(days=1)).timestamp()),
                            feedname=source.feed_names[0],
                            feedlabel="Synthetic",
                            is_external_url=True,
                        )
                    ],
                )
            )
        ).encode()
        snapshot = project_steam_news(body, source.request, now)
        row = (
            prior.advance(
                "returned",
                now,
                observation=CollectionObservation(
                    status_code=200,
                    received_bytes=len(body),
                    body_complete=True,
                    elapsed_ms=1,
                ),
            )
            .advance("settled", now)
            .project(source, snapshot, now)
        )
        rows.append(row)
        projections.append(RetainedNewsProjection.capture(source, snapshot, now=now))
    journal = NewsCollectionRun(
        run_id=UUID(int=907),
        owner_user_id=probe.worker.product.owner_user_id,
        attempt_id=probe.worker.product.attempt_id,
        request_sha256=probe.worker.product.request_sha256,
        report_id=binding.original.report_id,
        original_sha256=binding.original.content_sha256,
        execution_sha256=captured.execution.sha256,
        binding_sha256=binding.sha256,
        binding=binding,
        collection_receipts=tuple(rows),
        state="known",
        revision=10,
        created_at=probe.started,
        updated_at=now,
        closed_at=now,
        source_deadline_at=probe.started
        + timedelta(seconds=plan.collection_seconds if plan else 0),
    )
    return journal, tuple(projections)


def verified(
    row: OfficialWebCollectionRecord | None,
) -> OfficialWebCollectionRecord | None:
    if row is None or row.state == "released":
        return row
    return row.verify_money(
        WebMoneyEvidence(
            binding_sha256=row.binding.sha256,
            evidence_sha256="e" * 64,
            actual_usd_nano=0,
            verified_at=row.updated_at,
        ),
        row.updated_at,
    )


def prepared(
    probe: Probe, collected: CollectedOfficialWeb, *, usable: bool = False
) -> PreparedEventInput:
    journal, projections = steam(probe, usable=usable)
    return prepare_event_model_input(
        probe.captured,
        probe.worker.product,
        probe.execution.policy,
        probe.quote,
        probe.checkpoint,
        probe.worker,
        journal,
        projections,
        collected.search,
        collected.extraction,
        now=probe.now(),
    )


def acquire(probe: Probe) -> CollectedOfficialWeb:
    with probe.scope():
        return asyncio.run(probe.run())


def test_web_only_input_survives_empty_steam_and_keeps_unknown_fees() -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    before = (
        probe.captured.attempt.model_dump_json(),
        probe.checkpoint.model_dump_json(),
    )
    value = prepared(probe, collected)
    assert len(value.records) == 1
    assert value.records[0].version == "retained-official-web-excerpt-v1"
    assert all(row.actual_usd_nano is None for row in value.web)
    with pytest.raises(ValueError, match="fee recovery"):
        value.require_model_wait(probe.now())
    with pytest.raises(ValueError, match="fee recovery"):
        value.model_binding(UUID(int=702), now=probe.now())
    assert before == (
        probe.captured.attempt.model_dump_json(),
        probe.checkpoint.model_dump_json(),
    )


def test_known_accounting_uses_original_whole_c_clock_without_renewal() -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    value = prepared(
        probe,
        replace(
            collected,
            search=verified(collected.search),
            extraction=verified(collected.extraction),
        ),
    )
    value.require_model_wait(probe.now())
    assert probe.checkpoint.current is not None
    assert value.scope.phase_started_at == probe.checkpoint.current.started_at
    assert value.scope.phase_deadline_at == probe.checkpoint.current.deadline_at
    assert value.scope.checkpoint_sha256 == fingerprint(
        probe.checkpoint.model_dump(mode="json")
    )
    latest = value.scope.phase_deadline_at - timedelta(seconds=300)
    model = value.model_binding(UUID(int=702), now=latest)
    assert (
        model.scope == value.scope
        and model.deadline_at + timedelta(seconds=30) == value.scope.phase_deadline_at
    )
    with pytest.raises(ValueError, match="original C phase"):
        value.model_binding(UUID(int=702), now=latest + timedelta(microseconds=1))
    # No invented credit settlement.
    assert all(row.credits is None for row in value.web)


def test_existing_steam_survives_no_eligible_webpage_metadata() -> None:
    probe = Probe(case(urls=None))
    collected = acquire(probe)
    assert collected.search is None
    value = prepared(probe, collected, usable=True)
    assert value.records and all(
        row.version == "retained-news-excerpt-v1" for row in value.records
    )
    value.require_model_wait(probe.now())
    assert (
        value.model_binding(UUID(int=702), now=probe.now()).version
        == "news-model-binding-v2"
    )


@pytest.mark.parametrize("missing", ["search", "extraction"])
def test_registered_work_cannot_be_silently_dropped(missing: str) -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    with pytest.raises(ValueError, match="exact"):
        prepared(probe, replace(collected, **{missing: None}))


@pytest.mark.parametrize(
    "change", ["owner", "request", "current_policy", "future", "phase"]
)
def test_wrong_owned_custody_or_clock_is_refused(change: str) -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    journal, projections = steam(probe)
    context, policy, now = probe.worker.product, probe.execution.policy, probe.now()
    if change == "owner":
        context = replace(context, owner_user_id=UUID(int=999))
    elif change == "request":
        context = replace(context, request_sha256="f" * 64)
    elif change == "current_policy":
        policy = policy.model_copy(update={"authorization_reference": "changed"})
    elif change == "future":
        now = probe.started
    else:
        assert probe.checkpoint.current is not None
        now = probe.checkpoint.current.deadline_at
    with pytest.raises(ValueError):
        prepare_event_model_input(
            probe.captured,
            context,
            policy,
            probe.quote,
            probe.checkpoint,
            probe.worker,
            journal,
            projections,
            collected.search,
            collected.extraction,
            now=now,
        )


def test_all_sources_without_content_do_not_create_a_model_binding() -> None:
    probe = Probe(case(urls=None))
    collected = acquire(probe)
    value = prepared(probe, collected)
    assert value.records == () and value.journal.state == "known"
    assert value.journal.collection_receipts
    assert all(row.outcome is not None for row in value.journal.collection_receipts)
    with pytest.raises(ValueError, match="absent"):
        value.require_model_wait(probe.now())
    with pytest.raises(ValueError, match="absent"):
        value.model_binding(UUID(int=702), now=probe.now())


def test_late_money_receipt_does_not_renew_clock_or_change_evidence_identity() -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    before = prepared(probe, collected)
    probe.seconds = 300

    def settle(row: OfficialWebCollectionRecord | None) -> OfficialWebCollectionRecord:
        assert row is not None
        return row.verify_money(
            WebMoneyEvidence(
                binding_sha256=row.binding.sha256,
                evidence_sha256="e" * 64,
                actual_usd_nano=0,
                verified_at=probe.now(),
            ),
            probe.now(),
        )

    value = prepared(
        probe,
        replace(
            collected,
            search=settle(collected.search),
            extraction=settle(collected.extraction),
        ),
    )
    assert value.scope == before.scope and value.records == before.records
    assert all(row.money is not None and row.credits is None for row in value.web)
    model = value.model_binding(UUID(int=702), now=probe.now())
    assert model.scope == before.scope
    assert probe.now() > value.web[-1].binding.deadline_at


@pytest.mark.parametrize("field", ["news_collection_sha256", "web_collection_sha256"])
def test_changed_source_custody_seal_cannot_enter_the_model_queue(field: str) -> None:
    probe = Probe(case(page_permission=permission(retention_until=None)))
    collected = acquire(probe)
    value = prepared(
        probe,
        replace(
            collected,
            search=verified(collected.search),
            extraction=verified(collected.extraction),
        ),
    )
    changed = value.scope.model_copy(
        update={field: ("f" * 64,) if field.startswith("web") else "f" * 64}
    )
    value = replace(value, scope=changed)
    with pytest.raises(ValueError, match="changed"):
        value.require_model_wait(probe.now())
    with pytest.raises(ValueError, match="changed"):
        value.model_binding(UUID(int=702), now=probe.now())


def test_model_denied_page_is_not_sufficient_evidence() -> None:
    probe = Probe(
        case(page_permission=permission(retention_until=None, model_text=False))
    )
    collected = acquire(probe)
    value = prepared(probe, collected)
    assert value.records == ()
    with pytest.raises(ValueError, match="absent"):
        value.model_binding(UUID(int=702), now=probe.now())

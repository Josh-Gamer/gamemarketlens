"""Offline C components compose without granting runtime or durable acceptance."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING, cast

import httpx
import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.news_evidence import (
    RetainedNewsExcerpt,
    retain_news_excerpts,
)
from game_market_intel.research_reports.news_provider import NewsCostClient
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsEventDraft,
    publishable_events,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.sources.steam_news_source import SteamNewsSourceError
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_news_events import event, words
    from test_news_evidence import NOW, OTHER, OWNER, REQUEST, grant
    from test_news_provider import Ledger, Recorder, Transport, run
    from test_news_review import review_for
    from test_news_source_turns import OPERATION, Probe
else:
    from tests.unit.test_news_events import event, words
    from tests.unit.test_news_evidence import NOW, OTHER, OWNER, REQUEST, grant
    from tests.unit.test_news_provider import Ledger, Recorder, Transport, run
    from tests.unit.test_news_review import review_for
    from tests.unit.test_news_source_turns import OPERATION, Probe


class ContentProbe(Probe):
    def __init__(self, *, missing_target: bool = False, empty: bool = False) -> None:
        super().__init__()
        self.missing_target, self.empty = missing_target, empty

    def handle(self, request: httpx.Request) -> httpx.Response:
        super().handle(request)
        app = int(request.url.params["appid"])
        if self.missing_target and app == 123:
            return httpx.Response(503)
        rows = [
            dict(
                appid=app,
                gid=str(app * 100 + index),
                title=f"Synthetic publication {index}",
                url=f"https://example.com/{app}/{index}",
                author="Unverified author",
                contents=content,
                date=int((NOW - timedelta(days=2)).timestamp()),
                is_external_url=True,
                feedname="synthetic_news",
                feedlabel="Synthetic feed",
            )
            for index, content in enumerate(
                ("An update is planned next month.", "Unapproved excerpt marker.")
            )
        ]
        return httpx.Response(
            200,
            json={"appnews": {"appid": app, "newsitems": [] if self.empty else rows}},
        )


async def collect(probe: ContentProbe) -> tuple[RetainedNewsExcerpt, ...]:
    turns = probe.turns()
    records: list[RetainedNewsExcerpt] = []
    for planned in probe.plan.sources:
        try:
            saved = await turns.acquire(planned)
        except SteamNewsSourceError as failure:
            # This fixture's optional-source orchestration does not suppress
            # identity/permission/accounting failures or grant a runtime route.
            if failure.code != "news_upstream":
                raise
            continue
        if saved.items:
            uses = (grant(saved),)

            def check() -> None:
                probe.check()
                assert saved.request == planned.request
                assert uses[0].authorization_reference == (
                    planned.permission.authorization_reference
                )

            records.extend(
                retain_news_excerpts(
                    saved,
                    uses,
                    owner_user_id=OWNER,
                    product_request_id=REQUEST,
                    synthetic=True,
                    now=NOW,
                    check=lambda *_: check(),
                )
            )
    assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
    return tuple(records)


def model_components(
    probe: ContentProbe, records: tuple[RetainedNewsExcerpt, ...]
) -> tuple[NewsCostClient, Transport, Ledger]:
    probe.plan.require_model_wait(NOW)
    frozen = probe.plan.model_binding(OPERATION, records, now=NOW)
    recorder = Recorder()
    ledger = Ledger(frozen, recorder)
    transport = Transport(ledger, records)
    draft = NewsEventDraft(
        events=tuple(
            event(row, event_id=f"event-{i}") for i, row in enumerate(records)
        ),
        limitations=words("Synthetic excerpt scope only."),
    )
    transport.outputs = (draft, review_for(records, draft))
    operation = ResearchCostOperation(
        OPERATION,
        frozen.owner_user_id,
        frozen.cost,
        execution=recorder,
        product=frozen.context,
    )
    client = NewsCostClient(
        cast(OpenAIClient, transport),
        ledger,
        operation,
        frozen,
        records,
        clock=lambda: NOW,
        check=probe.check,
    )
    return client, transport, ledger


@pytest.mark.parametrize("missing_target", [False, True])
def test_sources_roles_saved_artifact_and_channel_projection_share_exact_scope(
    missing_target: bool,
) -> None:
    probe = ContentProbe(missing_target=missing_target)
    records = asyncio.run(collect(probe))
    assert len(records) == (1 if missing_target else 2)
    client, transport, ledger = model_components(probe, records)
    result = run(client, records)
    reopened = NewsEventArtifact.model_validate_json(result.model_dump_json())
    assert reopened == result
    subjects = set()
    for row in result.records:
        assert isinstance(row, RetainedNewsExcerpt)
        subjects.add(row.request.subject_id)
    assert subjects == ({"subject-1"} if missing_target else {"target", "subject-1"})
    assert client.binding.execution_sha256 == probe.plan.sha256
    assert client.binding.context == probe.plan.context
    assert len(probe.requests) == len(probe.observations) == 2
    assert len(transport.requests) == 2 and ledger.spent == 880
    assert all(row == "settled" for row in ledger.states.values())
    assert all(row == "settled" for row in probe.states.values())
    assert "Unapproved excerpt marker" not in result.model_dump_json()
    assert "Unapproved excerpt marker" not in json.dumps(transport.requests)
    # The saved projection remains readable after finite execution authority.
    # This is a JSON round trip, not PostgreSQL/Web/PDF-save acceptance.
    later = NOW + timedelta(days=400)
    pdf = publishable_events(
        reopened, owner_user_id=OWNER, channel="pdf", now=later, check=probe.check
    )
    assert len(pdf) == len(records)
    assert all(row.event.state == "undetermined" for row in pdf)
    assert all(row.event.planned is None and row.event.occurred is None for row in pdf)
    assert not publishable_events(
        reopened, owner_user_id=OWNER, channel="web", now=later, check=probe.check
    )
    with pytest.raises(ValueError, match="Owned event"):
        publishable_events(
            reopened, owner_user_id=OTHER, channel="pdf", now=later, check=probe.check
        )
    assert len(transport.requests) == 2 and len(probe.requests) == 2


def test_empty_collected_news_cannot_construct_a_model_operation() -> None:
    probe = ContentProbe(empty=True)
    records = asyncio.run(collect(probe))
    assert records == ()
    with pytest.raises(ValueError, match="model input"):
        model_components(probe, records)
    assert len(probe.requests) == 2 and set(probe.states.values()) == {"settled"}


@pytest.mark.parametrize("stage", [0, 1])
@pytest.mark.parametrize("fault", ["transport", "schema", "usage"])
def test_collected_evidence_does_not_hide_model_failure_or_renew_dispatch(
    stage: int,
    fault: str,
) -> None:
    probe = ContentProbe()
    records = asyncio.run(collect(probe))
    client, transport, ledger = model_components(probe, records)
    transport.fault, transport.fault_stage = fault, stage
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert ledger.spent == 440 * (stage + int(fault == "schema"))
    assert ledger.states["extraction" if stage == 0 else "synthesis"] == (
        "settled" if fault == "schema" else "dispatched"
    )
    with pytest.raises(ProviderExecutionError):
        run(client, records)
    assert len(transport.requests) == stage + 1 and len(probe.requests) == 2
    assert all(row == "settled" for row in probe.states.values())

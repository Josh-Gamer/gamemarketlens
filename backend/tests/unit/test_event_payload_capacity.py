"""Large mixed-record serialization, not live model/token or native SQL proof.

The parsed replies deliberately stress schema capacity; the synthetic Client
does not prove that these texts fit the paid output-token budget. Source
projections, role-input limits, creation seals and owned reading remain real.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.research_reports.event_evidence import (
    event_excerpt,
    event_subject,
)
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_events import (
    NewsEventCandidate,
    NewsEventQuote,
)
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsEventReview,
)
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.research_reports.strategy_contract import Wording
from game_market_intel.storage.event_snapshot import StoredEventSnapshot

if TYPE_CHECKING:
    import test_event_model_input as inputs
    import test_event_saved_read as reader
    import test_saved_events as saved
    from test_owned_official_web import Probe
else:
    from tests.unit import test_event_model_input as inputs
    from tests.unit import test_event_saved_read as reader
    from tests.unit import test_saved_events as saved
    from tests.unit.test_owned_official_web import Probe


def repeated(text: str, length: int) -> str:
    return (text * (length // len(text) + 1))[:length]


def wording(length: int) -> Wording:
    return Wording(
        en=repeated(
            "The fictional update adds a training area and has limited scope. ", length
        ),
        zh_cn=repeated(
            "虚构更新增加练习区域，此处仅验证有界记录的保存和重开。", length
        ),
        zh_tw=repeated(
            "虛構更新增加練習區域，此處僅驗證有界記錄的儲存和重開。", length
        ),
    )


def large_input(
    monkeypatch: pytest.MonkeyPatch, metrics: dict[str, Any], *, summary: int
) -> None:
    """Use the existing owned fixture, replacing only synthetic transport/replies."""
    original_generate = generate_news_events

    class LargeProbe(Probe):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            response = await super().handle(request)
            if request.url.path == "/extract":
                call = json.loads(request.content)
                response = httpx.Response(
                    200,
                    json=dict(
                        results=[
                            dict(
                                url=url,
                                raw_content=repeated(
                                    "虚构更新说明练习区域和来源局限。", 4000
                                ),
                            )
                            for url in call["urls"]
                        ],
                        failed_results=[],
                        usage=dict(credits=1),
                    ),
                )
            metrics.setdefault("source_bytes", []).append(len(response.content))
            return response

    def source_json(raw: Any, **kwargs: Any) -> str:
        if "appnews" not in raw:
            return json.dumps(raw, **kwargs)
        template = raw["appnews"]["newsitems"][0]
        raw["appnews"]["newsitems"] = [
            {
                **template,
                "gid": str(100 + index),
                "title": repeated("虚构更新标题", 500),
                "contents": repeated("虚构更新资料说明练习区域和来源局限。", 1200),
                "url": "https://example.test/news/" + str(index),
                "author": repeated("作者", 300),
            }
            for index in range(20)
        ]
        value = json.dumps(raw, ensure_ascii=False, separators=(",", ":"))
        metrics.setdefault("source_bytes", []).append(len(value.encode()))
        return value

    def candidate(record: Any, name: str) -> NewsEventCandidate:
        return NewsEventCandidate(
            event_id=name,
            subject_id=event_subject(record),
            title=EventWording.model_validate(wording(200)),
            summary=EventWording.model_validate(wording(summary)),
            state="undetermined",
            quotes=(
                NewsEventQuote(
                    record_sha256=record.sha256, text=event_excerpt(record)[:1200]
                ),
            ),
            occurred=None,
            planned=None,
            updated=None,
            relation="none",
            related_event_id=None,
        )

    def draft(**kwargs: Any) -> NewsEventDraft:
        return NewsEventDraft(
            **{**kwargs, "events": kwargs["events"][:20], "limitations": wording(1600)}
        )

    def review(**kwargs: Any) -> NewsEventReview:
        return NewsEventReview(
            **{
                **kwargs,
                "decisions": tuple(
                    row.model_copy(
                        update={"reason": EventWording.model_validate(wording(1600))}
                    )
                    for row in kwargs["decisions"][:20]
                ),
                "limitations": wording(1600),
            }
        )

    def generate(*args: Any, **kwargs: Any) -> Any:
        client = kwargs["client"]
        metrics["records"] = len(args[0])
        try:
            return original_generate(*args, **kwargs)
        finally:
            metrics["calls"] = len(client.calls)
            metrics["input_bytes"] = [
                len(
                    json.dumps(
                        call["input"], ensure_ascii=False, separators=(",", ":")
                    ).encode()
                )
                for call in client.calls
            ]

    monkeypatch.setattr(saved, "Probe", LargeProbe)
    monkeypatch.setattr(inputs, "json", SimpleNamespace(dumps=source_json))
    monkeypatch.setattr(saved, "candidate", candidate)
    monkeypatch.setattr(saved, "NewsEventDraft", draft)
    monkeypatch.setattr(saved, "NewsEventReview", review)
    monkeypatch.setattr(saved, "generate_news_events", generate)


def test_full_source_inventory_reopens_without_mutation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    metrics: dict[str, Any] = {}
    large_input(monkeypatch, metrics, summary=800)
    sample = saved.fixture()
    value, evidence = sample.value, sample.evidence
    raw = value.to_bytes()
    assert metrics["records"] == 23 and metrics["calls"] == 2
    assert max(metrics["source_bytes"]) < 262144
    assert 600_000 < len(raw) < 1_048_576
    assert SavedEventOutcome.model_validate_json(raw) == value
    snapshot = StoredEventSnapshot.capture(
        raw,
        owner=value.context.owner_user_id,
        report_id=value.original.report_id,
        context=value.context,
        seal=value.validate_creation(evidence),
        attempt=evidence.completion.attempt,
        model_completion=evidence.completion.complete(value.artifact),
    )
    assert (
        snapshot.validate(evidence.before.original_bytes, now=value.completed_at)
        == value
    )
    before = snapshot.attempt.model_dump_json()

    def capture(*_args: Any, **_kwargs: Any) -> Any:
        return evidence.before.original_bytes, value, snapshot

    monkeypatch.setattr(reader, "capture", capture)
    reader.test_repository_and_owned_service_read_exact_version_after_transaction(
        "mixed", pinned=False
    )
    reader.test_bff_mixed_reopen_keeps_no_store_and_rechecks_owner()
    assert snapshot.attempt.model_dump_json() == before
    assert not snapshot.attempt.successful_report
    metrics["saved_bytes"] = len(raw)
    metrics["scope"] = (
        "serialization and mocked repository/BFF; not native SQL or billing"
    )
    (tmp_path / "capacity.json").write_text(json.dumps(metrics), encoding="utf-8")


def test_oversize_review_stops_before_second_model_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    metrics: dict[str, Any] = {}
    large_input(monkeypatch, metrics, summary=1600)
    with pytest.raises(ValueError, match="News review input exceeds"):
        saved.fixture()
    assert metrics["records"] == 23
    assert metrics["calls"] == 1
    assert metrics["input_bytes"][0] < 262144

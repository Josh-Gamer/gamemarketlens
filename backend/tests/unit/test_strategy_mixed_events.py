"""Mixed event strategy composition and independent readback; synthetic I/O only.

No catalog, durable worker, supplier quality or production acceptance is claimed.
The commercial fixture records a zero-call omission, not a successful collection.
"""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid5

import pytest

from game_market_intel.daily_product_usage import DailyUsage, ProductExecutionBinding
from game_market_intel.product_job_checkpoint import ProductPhaseClock
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.saved_event_view import SavedEventView
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.research_reports.strategy_news_bundle import (
    NewsStrategyBundle,
    compose_news_strategy,
)
from game_market_intel.research_reports.strategy_news_numeric import news_numeric_facts
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    present_semantic,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
)
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql.strategy_source_snapshot import (
    capture as capture_sources,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_event_snapshot import capture
    from test_report_extension_snapshot import unit
    from test_saved_events import fixture
    from test_strategy_semantic_units import word
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_event_snapshot import capture
    from tests.unit.test_report_extension_snapshot import unit
    from tests.unit.test_saved_events import fixture
    from tests.unit.test_strategy_semantic_units import word


def full_policy(**options: Any) -> Any:
    # The original web fixture only exercised discovery, not strategy use of its
    # synthetic Wikidata original. Bind that explicit grant before compiling v7.
    policy = web_policy(**options)
    data = policy.model_dump()
    data["source_grants"] += ({**data["source_grants"][0], "stream": "wikidata"},)
    return type(policy).model_validate(data)


def execution_plan() -> Any:
    with patch("tests.unit.test_automatic_official_web_search.web_policy", full_policy):
        return fixture().probe.execution


def composed(
    mode: str = "mixed",
) -> tuple[bytes, StoredEventSnapshot, NewsStrategyBundle]:
    with patch("tests.unit.test_automatic_official_web_search.web_policy", full_policy):
        canonical, saved, snapshot = capture(mode)
    plan = execution_plan()
    base = build_bundle(
        request_for((canonical,), plan.created_at),
        {snapshot.report_id: canonical},
        plan.model_plan.source_grants,
        now=saved.completed_at,
    )
    binding = SavedEventView(saved).binding
    value = compose_news_strategy(
        base,
        snapshot,
        canonical,
        saved.context,
        execution_sha256=binding.execution_sha256,
        collection_binding_sha256=binding.collection_binding_sha256,
        now=saved.completed_at,
        check=lambda: None,
    )
    return canonical, snapshot, value


@pytest.mark.parametrize(
    "mode", ["mixed", "web", "steam", "gap", "rejected", "absence"]
)
def test_mixed_input_preserves_valid_evidence_gaps_unknown_dates_and_legacy_root(
    mode: str,
) -> None:
    canonical, snapshot, value = composed(mode)
    before = (
        value.base.model_dump_json(),
        snapshot.payload,
        snapshot.attempt.model_dump_json(),
    )
    visible: Any = value.model_input(now=value.news.completed_at, check=lambda: None)
    assert value.schema_version == "strategy_evidence_v8"
    assert NewsStrategyBundle.model_validate_json(value.model_dump_json()) == value
    assert bool(visible["news"]["web_source_outcomes"]) is (mode != "steam")
    assert value.evidence[: len(value.base.evidence)] == value.base.evidence
    published = {
        row["record_sha256"]: row["published_at"]
        for row in visible["news"]["publication_dates"]
    }
    for record in value.records:
        assert published[record.sha256] == (
            record.item.published_at.isoformat()
            if isinstance(record, RetainedNewsExcerpt)
            else None
        )
    numeric = news_numeric_facts(value, now=value.news.completed_at)
    assert {f.evidence_id for f in numeric if f.meaning == "news_publication_time"} == {
        r.evidence_id for r in value.records if isinstance(r, RetainedNewsExcerpt)
    }
    if mode in {"web", "gap"}:
        assert visible["news"]["events"] and value.records
        assert visible["news"]["collection_coverage"] == "limited"
    if mode == "rejected":
        assert all(
            row["event"]["event_id"] != "event-0" for row in visible["news"]["events"]
        )
    if mode == "absence":
        assert not value.records and not visible["news"]["events"]
        assert value.evidence == value.base.evidence
    assert (
        snapshot.validate(
            canonical, now=snapshot.attempt.expires_at + timedelta(seconds=1)
        )
        == value.news
    )
    assert before == (
        value.base.model_dump_json(),
        snapshot.payload,
        snapshot.attempt.model_dump_json(),
    )


class Responses:
    def __init__(self, invalid: bool) -> None:
        self.invalid = invalid
        self.inputs: list[dict[str, Any]] = []

    def parse(self, **kwargs: Any) -> SimpleNamespace:
        data = json.loads(kwargs["input"])
        self.inputs.append(data)
        if kwargs["text_format"] is DraftSynthesis:
            event_ids = {
                row["evidence_id"] for row in data["news"]["publication_dates"]
            }
            original = next(
                row for row in data["evidence"] if row["evidence_id"] not in event_ids
            )
            event = next(
                (row for row in data["evidence"] if row["evidence_id"] in event_ids),
                None,
            )
            rows = [original, *([event] if event is not None else [])]
            findings = [
                dict(
                    finding_id=f"finding-{index}",
                    section="recent_developments" if index else "product_positioning",
                    kind="analysis_judgement",
                    text=word(
                        "Invented 999"
                        if index and self.invalid
                        else "Retained source report."
                    ),
                    rationale=word(
                        "The retained excerpt supports this limited interpretation."
                    ),
                    subject_ids=(row["subject_id"],),
                    supports=(row["evidence_id"],),
                    counterevidence=(),
                    confidence="limited",
                    limitations=word(
                        "Unknown dates and uncollected material remain unknown."
                    ),
                    condition=None,
                    validation_metric=None,
                    stop_condition=None,
                    priority=None,
                )
                for index, row in enumerate(rows)
            ]
            return SimpleNamespace(
                output_parsed=DraftSynthesis.model_validate(
                    dict(
                        findings=tuple(findings),
                        executive_finding_ids=tuple(
                            row["finding_id"] for row in findings
                        ),
                    )
                )
            )
        assert kwargs["text_format"] is DraftReview
        return SimpleNamespace(
            output_parsed=DraftReview.model_validate(
                dict(
                    decisions=tuple(
                        dict(
                            finding_id=row["finding_id"],
                            status="limited",
                            reason=word(
                                "The retained excerpt supports this limited claim."
                            ),
                            checked_evidence_ids=tuple(row["supports"]),
                        )
                        for row in data["draft"]["findings"]
                    ),
                    limitations=word("No independent confirmation is claimed."),
                )
            )
        )


def commercial_snapshot(
    news: StoredEventSnapshot, plan: AutomaticResearchPlan
) -> StoredCommercialStrategySnapshot:
    context = news.context
    start = plan.created_at
    operation = uuid5(context.attempt_id, "gamalytic:commercial_target:" + plan.sha256)
    preview = AutomaticGamalyticTarget(
        execution_sha256=plan.sha256,
        command_sha256="a" * 64,
        identity_sha256="b" * 64,
        phase=ProductPhaseClock(
            phase="commercial_target",
            started_at=start,
            deadline_at=start + timedelta(seconds=150),
        ),
        operation_id=operation,
        purchase_option_not_measured=False,
        collection=None,
        omission="missing_steam_identity",
    )
    phase = GamalyticPhaseResult(
        binding=GamalyticPhaseBinding.bind(plan, preview),
        records=(),
        completed_at=start,
    )
    return StoredCommercialStrategySnapshot.capture(
        context,
        plan.sha256,
        (("commercial_target", phase.model_dump_json().encode()),),
    )


def saved_case(mode: str = "mixed", *, invalid: bool = False) -> Any:
    canonical, news, base = composed(mode)
    plan = execution_plan()
    # All modes use the same owned v7 plan except the no-web source fixture.
    assert plan.sha256 == base.news_view.binding.execution_sha256
    context = news.context
    commercial = commercial_snapshot(news, plan)
    value = commercial.compose(base, plan)
    responses = Responses(invalid)
    now, run = value.news.completed_at, UUID(int=43001)
    generated = generate_strategy(
        value,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model=plan.model_plan.cost.model,
        run_id=run,
        clock=lambda: now,
        check=lambda: None,
        semantic=True,
    )
    assert isinstance(generated, SavedSemanticResearch)
    payload = generated.model_dump_json().encode()
    attempt = news.attempt
    for role in ("extraction", "synthesis"):
        assert role in {"extraction", "synthesis"}
        request = ModelRequestBinding(
            operation_id=run,
            stage=role,
            model=plan.model_plan.cost.model,
            request_sha256=("8" if role == "extraction" else "9") * 64,
        )
        attempt = attempt.claim_bound(
            ProductExecutionBinding(kind="strategy", request=request), now
        )
        attempt = attempt.settle_bound("strategy", run, role, 1, now)
    # No B call is planned; its unchanged target binding is still independently checked.
    from game_market_intel.research_reports.automatic_collection_plan import (
        bind_target_collection,
    )

    target = bind_target_collection(
        plan,
        context,
        plan.policy,
        report_id=news.report_id,
        original_sha256=value.news_view.binding.original.content_sha256,
        original_bytes=canonical,
        now=value.news_view.binding.created_at,
    )
    receipt = StrategyReceipt(
        run_id=run,
        owner_user_id=news.owner,
        report_id=news.report_id,
        binding_sha256=target.sha256,
        plan=plan.model_plan,
        state="completed",
        synthesis_state="settled",
        review_state="settled",
        synthesis_reserved=plan.model_plan.cost.reserve("extraction"),
        review_reserved=plan.model_plan.cost.reserve("synthesis"),
        synthesis_spent=1,
        review_spent=1,
        slot_released=True,
        created_at=now,
        updated_at=now,
        artifact_sha256=hashlib.sha256(payload).hexdigest(),
    )
    snapshot = StoredNewsStrategySnapshot(
        StoredStrategyPayload.capture(payload),
        replace(news, attempt=attempt),
        execution_payload=plan.model_dump_json().encode(),
        commercial=commercial,
    )
    return canonical, snapshot, receipt, generated, responses


@pytest.mark.parametrize("mode", ["mixed", "web", "gap", "absence"])
@pytest.mark.parametrize("invalid", [False, True])
def test_normal_saved_reopen_keeps_local_exclusions_and_accounting(
    mode: str, invalid: bool
) -> None:
    canonical, snapshot, receipt, saved, responses = saved_case(mode, invalid=invalid)
    assert len(responses.inputs) == 2
    assert saved.schema_version == "saved_strategic_research_v6"
    assert saved.artifact.schema_version == "strategic_research_v6"
    assert saved.language_version == "strategy-presentation-v6"
    assert saved.artifact.partial is (invalid and mode != "absence")
    assert parse_saved(snapshot.artifact.payload) == saved
    before = snapshot.news.payload, snapshot.news.attempt.model_dump_json()
    work = unit(canonical)
    work.strategy.command.return_value = receipt
    work.strategy.read_product_snapshot.return_value = (snapshot, receipt)
    result = OwnedStrategyService(
        MagicMock(return_value=work),
        clock=lambda: snapshot.news.attempt.expires_at + timedelta(seconds=1),
    ).read(snapshot.product.owner_user_id, receipt.report_id)
    assert result.saved == saved
    assert before == (snapshot.news.payload, snapshot.news.attempt.model_dump_json())
    usage = DailyUsage.from_attempts(
        snapshot.product.owner_user_id,
        snapshot.news.attempt.window,
        (snapshot.news.attempt,),
    )
    assert usage.paid_attempts == 1 and usage.successful_reports == 0
    work.commit.assert_not_called()
    work.daily_products.complete.assert_not_called()
    view = present_semantic(saved, now=saved.artifact.generated_at)
    assert view.findings
    for language in ("en", "zh-CN", "zh-TW"):
        assert language in {"en", "zh-CN", "zh-TW"}
        assert all(row.finding.text.read(language) for row in view.findings)
    assert snapshot.news.attempt.result is None


@pytest.fixture(scope="module")
def web_report_json() -> str:
    _, _, _, report, _ = saved_case("web")
    payload: str = report.model_dump_json()
    return payload


@pytest.mark.parametrize(
    "fault", ["bundle", "artifact", "saved", "language", "commercial"]
)
def test_mixed_saved_graph_cannot_hide_new_custody_in_legacy_versions(
    fault: str, web_report_json: str
) -> None:
    saved = SavedSemanticResearch.model_validate_json(web_report_json)
    before = saved.model_dump_json()
    data = json.loads(before)
    if fault == "bundle":
        data["artifact"]["bundle"]["schema_version"] = "strategy_evidence_v5"
    elif fault == "artifact":
        data["artifact"]["schema_version"] = "strategic_research_v5"
    elif fault == "saved":
        data["schema_version"] = "saved_strategic_research_v5"
    elif fault == "language":
        data["language_version"] = "strategy-presentation-v5"
    else:
        data["artifact"]["bundle"].pop("commercial")
    with pytest.raises(ValueError):
        SavedSemanticResearch.model_validate(data)
    assert saved.model_dump_json() == before


type CaptureCase = tuple[
    bytes, StoredNewsStrategySnapshot, StrategyReceipt, SavedSemanticResearch
]


@pytest.fixture(scope="module")
def capture_case(request: pytest.FixtureRequest) -> CaptureCase:
    canonical, snapshot, receipt, report, _ = saved_case(request.param)
    return canonical, snapshot, receipt, report


@pytest.mark.parametrize(
    "capture_case", ["mixed", "absence"], indirect=True, scope="module"
)
@pytest.mark.parametrize(
    "fault", [None, "seal", "owner", "unknown_version", "commercial", "fee"]
)
def test_independent_capture_never_trusts_embedded_evidence_alone(
    capture_case: CaptureCase, fault: str | None
) -> None:
    canonical, expected, receipt, saved = deepcopy(capture_case)
    news = expected.news
    assert expected.commercial is not None
    phases = expected.commercial.phases
    seal = news.seal.model_dump(mode="json")
    if fault == "seal":
        seal["outcome_sha256"] = "f" * 64
    elif fault == "unknown_version":
        seal["version"] = "unknown-seal"
    row = (
        news.payload,
        seal,
        news.model_completion.model_dump(mode="json")
        if news.model_completion
        else None,
        None,
        None,
        expected.execution_payload,
        [name for name, _ in phases],
        [] if fault == "commercial" else [raw for _, raw in phases],
    )
    session, active = MagicMock(), MagicMock()
    session.execute.return_value.one.return_value = row
    with patch(
        "game_market_intel.storage.postgresql.strategy_source_snapshot.PostgresqlDailyProductRepository"
    ) as daily:
        daily.return_value.read.return_value = news.attempt
        if fault in {"seal", "owner", "unknown_version", "commercial"}:
            with pytest.raises((ValueError, ResearchCostUnavailable)):
                capture_sources(
                    session,
                    UUID(int=999) if fault == "owner" else news.owner,
                    active,
                    receipt.report_id,
                    expected.artifact,
                )
        else:
            captured = capture_sources(
                session, news.owner, active, receipt.report_id, expected.artifact
            )
            assert captured == expected
            if fault == "fee":
                receipt = receipt.model_copy(update={"synthesis_spent": 2})
                with pytest.raises((ValueError, ResearchCostUnavailable)):
                    captured.validate(
                        receipt.report_id,
                        receipt,
                        canonical=canonical,
                        now=saved.artifact.generated_at,
                    )
            else:
                assert (
                    captured.validate(
                        receipt.report_id,
                        receipt,
                        canonical=canonical,
                        now=saved.artifact.generated_at,
                    )
                    == saved
                )
        session.commit.assert_not_called()

"""Direct profiles/history share reviewed originals without recursive reports."""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import (
    CandidateDecision,
    CompetitionBundle,
    SubjectHistory,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import (
    StrategyBundle,
    StrategySynthesisContent,
)
from game_market_intel.research_reports.strategy_history_figures import history_figure
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import HistoryRequest, HistoryUse
from game_market_intel.sources.itad_projection import ItadBinding

if TYPE_CHECKING:
    from test_strategy_core import NOW, FakeResponses
    from test_strategy_core import bundle as original_bundle
else:
    from tests.unit.test_strategy_core import NOW, FakeResponses
    from tests.unit.test_strategy_core import bundle as original_bundle


def retained(number: int, *, model: bool = True) -> RetainedCompetitiveProfile:
    raw: dict[str, Any] = {
        "id": number,
        "name": f"Original invented profile {number}",
        "url": f"https://www.igdb.com/games/original-competitive-fixture-{number}",
        "summary": f"Invented cooperative workshop with bounded sessions {number}.",
        "genres": [{"name": "Simulator"}],
        "platforms": [{"name": "PC (Microsoft Windows)"}],
        "game_modes": [{"name": "Co-operative"}],
        "game_type": {"type": "Main Game"},
    }
    if number == 100:
        raw["similar_games"] = [
            {
                "id": i,
                "name": f"Original invented profile {i}",
                "url": f"https://www.igdb.com/games/original-competitive-fixture-{i}",
            }
            for i in (101, 102, 103)
        ]
    source = IgdbCompetitiveProfileAdapter().project([raw], number, retrieved_at=NOW)
    use = CompetitiveProfileUse(
        igdb_id=number,
        authorization_reference="original-competition-fixture",
        expires_at=NOW + timedelta(hours=1),
        retention_until=NOW + timedelta(days=1),
        collection=True,
        storage=True,
        model_text=model,
        display=True,
        export=True,
        synthetic=True,
    )
    return RetainedCompetitiveProfile.retain(source, use)


def reader_v3_bundle() -> CompetitionBundle:
    """Rebuild the synthetic reader's pre-assessment inputs, not its outputs."""
    captured = bundle()
    data = captured.model_dump(mode="json")
    rows = (data["discovery"], *data["profiles"])
    for row, profile in zip(rows, captured.all_profiles, strict=True):
        evidence = profile.content.release_assessment
        assert evidence is not None and evidence.coverage == "missing"
        legacy = profile.content.model_copy(update={"release_assessment": None})
        row["content"] = legacy.model_dump(mode="json")
        row["content_sha256"] = legacy.sha256
    return CompetitionBundle.model_validate_json(json.dumps(data))


def bundle(*, model: bool = True) -> CompetitionBundle:
    base = original_bundle().model_dump(mode="json")
    base["scope"]["subjects"] = base["scope"]["subjects"][:1]
    base["evidence"] = [r for r in base["evidence"] if r["subject_id"] == "subject-0"]
    base["metrics"] = [r for r in base["metrics"] if r["subject_id"] == "subject-0"]
    request = HistoryRequest(
        binding=ItadBinding(
            igdb_id=100,
            steam_app_id=900001,
            itad_id="00000000-0000-4000-8000-000000000061",
            selection_revision=1,
        ),
        window_start=NOW - timedelta(days=31),
        window_end=NOW,
    )
    use = HistoryUse(
        request_sha256=request.sha256,
        authorization_reference="original-competition-fixture",
        expires_at=NOW + timedelta(hours=1),
        retention_until=NOW + timedelta(days=1),
        collection=True,
        storage=True,
        model_metrics=model,
        display=True,
        export=True,
        synthetic=True,
    )
    payload = []
    for days, price in ((31, 20), (20, None), (10, 0), (0, 30)):
        money = {"amount": price, "amountInt": (price or 0) * 100, "currency": "USD"}
        payload.append(
            {
                "timestamp": (NOW - timedelta(days=days)).isoformat(),
                "shop": {"id": 61, "name": "Steam"},
                "deal": None
                if price is None
                else {"price": money, "regular": money, "cut": 0},
            }
        )
    return CompetitionBundle(
        base=StrategyBundle.model_validate_json(json.dumps(base)),
        collected_at=NOW,
        discovery=retained(100, model=model),
        decisions=(
            CandidateDecision(
                igdb_id=101, role="direct_competitor", reason="Shared mechanics"
            ),
            CandidateDecision(
                igdb_id=102, role="experience_reference", reason="Session reference"
            ),
            CandidateDecision(
                igdb_id=103, role=None, reason="Outside the selected scope"
            ),
        ),
        profiles=(retained(101, model=model), retained(102)),
        histories=(
            SubjectHistory(
                subject_id="subject-0",
                snapshot=project_history(
                    json.dumps(payload).encode(), request, use, NOW
                ),
            ),
        ),
    )


class CompetitiveResponses(FakeResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        result = super().parse(**kwargs)
        if kwargs["text_format"] is StrategySynthesisContent:
            draft = result.output_parsed.model_dump(mode="json")
            for row in draft["findings"]:
                row["subject_ids"] = ["subject-0", "igdb-101", "igdb-102"]
                row["supports"] = ["e-0-positioning", "e-profile-igdb-101-summary"]
                row["counterevidence"] = ["e-profile-igdb-102-summary"]
            result.output_parsed = StrategySynthesisContent.model_validate_json(
                json.dumps(draft)
            )
        return result


def saved() -> tuple[SavedCompetition, CompetitiveResponses]:
    source = bundle()
    client = CompetitiveResponses()
    result = generate_strategy(
        source,
        client=cast(OpenAIClient, SimpleNamespace(responses=client)),
        model="synthetic-model",
        run_id=UUID(int=900),
        clock=lambda: NOW,
        check=lambda: None,
    )
    return result, client


def test_retained_source_identity_survives_json_round_trip() -> None:
    source = retained(100)
    again = RetainedCompetitiveProfile.model_validate_json(source.model_dump_json())
    assert source == again and source.content_sha256 == again.content.sha256
    assert source.content.candidates[2].igdb_id == 103
    assert source.content.profile.summary is not None


def test_manual_snapshots_outlive_dispatch_without_extending_finite_data() -> None:
    finite = bundle()
    data = finite.model_dump()
    for profile in (data["discovery"], *data["profiles"]):
        profile["use"]["version"] = "strategic-igdb-profile-use-v2"
        profile["use"]["retention_until"] = None
    data["histories"][0]["snapshot"]["use"].update(
        version="strategic-itad-history-use-v2", retention_until=None
    )
    manual = CompetitionBundle.model_validate(data)
    later = NOW + timedelta(days=3650)
    manual.require_retained(later)
    figure = history_figure(
        manual.histories[0].snapshot,
        subject_id="subject-0",
        evidence_id="e-history-subject-0",
        now=later,
    )
    original_figure = history_figure(
        finite.histories[0].snapshot,
        subject_id="subject-0",
        evidence_id="e-history-subject-0",
        now=NOW,
    )
    assert figure is not None and original_figure is not None
    assert figure.points == original_figure.points
    with pytest.raises(ValueError):
        history_figure(
            finite.histories[0].snapshot,
            subject_id="subject-0",
            evidence_id="e-history-subject-0",
            now=later,
        )
    assert manual.discovery and finite.discovery
    assert manual.discovery.content_sha256 == finite.discovery.content_sha256
    assert (
        manual.histories[0].snapshot.response_sha256
        == finite.histories[0].snapshot.response_sha256
    )
    with pytest.raises(ValueError):
        manual.discovery.use.authorize(100, later)
    with pytest.raises(ValueError):
        manual.histories[0].snapshot.use.authorize(
            manual.histories[0].snapshot.request, later
        )
    with pytest.raises(ValueError):
        finite.require_retained(NOW + timedelta(days=1))
    with pytest.raises(ValueError):
        manual.require_retained(NOW - timedelta(seconds=1))
    assert CompetitionBundle.model_validate_json(manual.model_dump_json()) == manual


@pytest.mark.parametrize("kind", ["profile", "history"])
@pytest.mark.parametrize("change", ["implicit_null", "missing", "finite_v2"])
def test_retention_needs_explicit_version_and_value(kind: str, change: str) -> None:
    source = bundle()
    use = (
        source.profiles[0].use
        if kind == "profile"
        else source.histories[0].snapshot.use
    )
    data = use.model_dump()
    if change == "missing":
        del data["retention_until"]
    elif change == "implicit_null":
        data["retention_until"] = None
    else:
        data["version"] = (
            "strategic-igdb-profile-use-v2"
            if kind == "profile"
            else "strategic-itad-history-use-v2"
        )
    with pytest.raises(ValidationError):
        type(use).model_validate(data)


def test_selection_reuses_only_target_and_retains_unselected_reason() -> None:
    source = bundle()
    subjects = source.scope.subjects
    assert len(source.base.scope.subjects) == 1 and len(subjects) == 3
    assert subjects[1].identity == "IGDB:101"
    assert "original_report_id" not in subjects[1].model_dump()
    assert source.decisions[2].role is None
    assert source.decisions[2].reason == "Outside the selected scope"
    assert CompetitionBundle.model_validate_json(source.model_dump_json()) == source


def test_two_roles_save_reopen_review_and_actual_history_geometry() -> None:
    result, fake = saved()
    assert len(fake.calls) == 2
    assert (
        result.artifact.bundle.base.scope.subjects[0].original_report_id
        == "report-000000000000"
    )
    assert len(result.artifact.accepted) == 1
    assert result.artifact.executive == result.artifact.accepted
    assert len(result.figures) == 1 and result.figures[0].kind == "positioning_matrix"
    history = result.history_figures[0]
    assert [p.y for p in history.points] == [606, None, 0, 909]
    assert str(history.axis_max) == "33.00"
    assert SavedCompetition.model_validate_json(result.model_dump_json()) == result
    assert result.language_version == "strategy-presentation-v2"


def test_permission_closes_source_text_metrics_and_derived_summaries() -> None:
    source = bundle(model=False)
    visible = json.dumps(source.model_input())
    assert "e-history-subject-0" not in visible
    assert "Invented cooperative workshop with bounded sessions 101" not in visible
    assert "Original invented profile 101" not in visible
    assert "Shared mechanics" not in visible
    assert "e-profile-igdb-102-summary" in visible
    assert source.histories[0].snapshot.use.display


@pytest.mark.parametrize(
    "change", ["decision", "profile", "identity", "history", "time", "mixed"]
)
def test_invalid_collection_graph_is_rejected(change: str) -> None:
    data = bundle().model_dump(mode="json")
    if change == "decision":
        data["decisions"].pop()
    elif change == "profile":
        data["profiles"].pop()
    elif change == "identity":
        data["base"]["scope"]["subjects"][0]["identity"] = "IGDB:999"
    elif change == "history":
        data["histories"][0]["subject_id"] = "igdb-101"
    elif change == "time":
        data["collected_at"] = (NOW - timedelta(seconds=1)).isoformat()
    else:
        data["profiles"][0]["use"]["synthetic"] = False
    with pytest.raises(ValidationError):
        CompetitionBundle.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("change", ["coordinate", "specification", "review", "source"])
def test_tampered_saved_collection_never_reopens(change: str) -> None:
    result, _ = saved()
    data = result.model_dump(mode="json")
    if change == "coordinate":
        data["history_figures"][0]["points"][0]["y"] = 605
    elif change == "specification":
        data["history_figures"][0]["specification_sha256"] = "f" * 64
    elif change == "review":
        data["artifact"]["roles"][1]["input_sha256"] = "f" * 64
    else:
        data["artifact"]["bundle"]["profiles"][0]["content"]["profile"]["summary"] = (
            "Changed"
        )
    with pytest.raises(ValidationError):
        SavedCompetition.model_validate_json(json.dumps(data))


def test_fresh_collection_keeps_original_cutoff_and_has_its_own_time() -> None:
    data = bundle().model_dump(mode="json")
    data["collected_at"] = (NOW + timedelta(minutes=2)).isoformat()
    source = CompetitionBundle.model_validate_json(json.dumps(data))
    assert source.scope.as_of == NOW + timedelta(minutes=2)
    assert source.base.scope.as_of == NOW
    assert source.base.evidence[0].retrieved_at == NOW
    assert source.sha256 != bundle().sha256


def test_expired_collection_stops_before_any_model_dispatch() -> None:
    source_client = CompetitiveResponses()
    with pytest.raises(ValueError, match="retention"):
        generate_strategy(
            bundle(),
            client=cast(OpenAIClient, SimpleNamespace(responses=source_client)),
            model="synthetic-model",
            run_id=UUID(int=901),
            clock=lambda: NOW + timedelta(days=1),
            check=lambda: None,
        )
    assert source_client.calls == []

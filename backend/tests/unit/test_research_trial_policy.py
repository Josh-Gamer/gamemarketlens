"""Offline trial clock, arbitrary selection and exact cross-ID regressions."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import IdentityCandidate, IgdbIdIdentityRequest
from game_market_intel.research_reports.joint_contract import (
    JointStop,
    SourceUseVersion,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
    trial_scope,
)

NOW = datetime(2026, 9, 29, 15, tzinfo=UTC)
OWNER = UUID("10000000-0000-4000-8000-000000000001")
TRIAL = UUID("20000000-0000-4000-8000-000000000002")


def window() -> ResearchTrialWindow:
    return ResearchTrialWindow(
        trial_id=TRIAL,
        owner_user_id=OWNER,
        starts_at=NOW,
        ends_at=NOW + timedelta(days=1),
        retention_until=NOW + timedelta(days=8),
    )


def candidate(
    game_id: int = 1950,
    title: str = "Clockwork Orchard",
    external: tuple[tuple[str, str], ...] = (),
) -> IdentityCandidate:
    return project_igdb_candidates(
        [
            {
                "id": game_id,
                "name": title,
                "slug": "synthetic-quest",
                "game_type": {"type": "Main Game"},
                "external_games": [
                    {"uid": uid, "external_game_source": {"name": source}}
                    for source, uid in external
                ],
            }
        ],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=game_id),
        evaluation_instant=NOW.timestamp(),
    )[0]


def test_clock_roundtrip_does_not_extend_window() -> None:
    original = window()
    restarted = ResearchTrialWindow.model_validate_json(original.model_dump_json())
    restarted.require_active(OWNER, NOW + timedelta(hours=23, minutes=59))
    assert restarted.starts_at.tzinfo is UTC
    assert restarted.ends_at.tzinfo is UTC
    assert restarted.retention_until is not None
    assert UTC is restarted.retention_until.tzinfo
    assert restarted.ends_at == original.ends_at
    assert restarted.retention_until == original.retention_until
    assert restarted.starts_at == original.starts_at
    assert restarted.spend_policy == "unlimited_total"
    assert "limit_units" not in restarted.model_dump()
    with pytest.raises(JointStop, match="deadline"):
        restarted.require_active(OWNER, NOW + timedelta(days=1))


@pytest.mark.parametrize("offset", [-1, 86400, 86401])
def test_window_rejects_early_and_expired_requests(offset: int) -> None:
    with pytest.raises(JointStop, match="deadline"):
        window().require_active(OWNER, NOW + timedelta(seconds=offset))


def test_window_rejects_other_owner_and_explicit_closure() -> None:
    with pytest.raises(JointStop, match="deadline"):
        window().require_active(UUID(int=99), NOW)
    with pytest.raises(JointStop, match="deadline"):
        window().model_copy(update={"closed": True}).require_active(OWNER, NOW)


@pytest.mark.parametrize("field", ["ends_at", "retention_until"])
def test_configuration_cannot_extend_either_deadline(field: str) -> None:
    raw = window().model_dump()
    raw[field] += timedelta(seconds=1)
    with pytest.raises(ValidationError):
        ResearchTrialWindow.model_validate(raw)


@pytest.mark.parametrize(
    "game_id,title", [(1950, "Clockwork Orchard"), (9001, "Other Game")]
)
def test_arbitrary_games_keep_distinct_canonical_ids(game_id: int, title: str) -> None:
    scope = trial_scope(
        TrialSelection(igdb_id=game_id, selected_title=title, language="zh-CN"),
        candidate(game_id, title, (("Steam", "123"), ("Wikidata", "Q42"))),
        revision=3,
        window=window(),
        now=NOW,
        use_versions=(),
    )
    assert scope.research_object.canonical_source_id == str(game_id)
    assert scope.research_object.title == title
    assert scope.locale == "zh-CN"
    assert scope.review_strata == (
        "english_schinese_positive_negative_first20_keep4_web_api_v1"
    )
    assert [binding.stream for binding in scope.bindings] == [
        "igdb",
        "wikidata",
        "steam_store",
        "steam_reviews",
    ]
    assert scope.bindings[2].provider_id == scope.bindings[3].provider_id == "123"
    assert scope.bindings[0].game_type == "unknown"
    assert "opencritic" in scope.requested_streams
    assert not any(binding.stream == "opencritic" for binding in scope.bindings)


@pytest.mark.parametrize("id_change,title_change", [(1, ""), (0, " forged")])
def test_client_cannot_select_different_identity(
    id_change: int, title_change: str
) -> None:
    with pytest.raises(JointStop, match="identity_conflict"):
        trial_scope(
            TrialSelection(
                igdb_id=1950 + id_change,
                selected_title="Clockwork Orchard" + title_change,
                language="en",
            ),
            candidate(),
            revision=1,
            window=window(),
            now=NOW,
            use_versions=(),
        )


def test_conflicting_official_steam_ids_are_not_guessed() -> None:
    with pytest.raises(JointStop, match="identity_conflict"):
        trial_scope(
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
            candidate(external=(("Steam", "123"), ("Steam", "456"))),
            revision=1,
            window=window(),
            now=NOW,
            use_versions=(),
        )


def test_trial_cannot_reuse_old_retention_permission() -> None:
    old_permission = SourceUseVersion(
        stream="igdb",
        version="synthetic-old-use-v1",
        storage=True,
        model_text=True,
        model_metrics=True,
        display=True,
        export=True,
        retention_until=NOW + timedelta(days=2),
    )
    with pytest.raises(JointStop, match="use_policy"):
        trial_scope(
            TrialSelection(
                igdb_id=1950, selected_title="Clockwork Orchard", language="en"
            ),
            candidate(),
            revision=1,
            window=window(),
            now=NOW,
            use_versions=(old_permission,),
        )

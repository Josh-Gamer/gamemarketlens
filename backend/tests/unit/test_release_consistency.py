"""Independent controls beyond the original publication row and ranking caps."""

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.identity.igdb import IgdbProjectionError, project_igdb_candidates
from game_market_intel.identity.platform_release import WINDOWS
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ScreenedIdentity,
    release_receipt,
)
from game_market_intel.services.experiment_comparison import compare

if TYPE_CHECKING:
    from test_experiment_acquisition import setup
    from test_experiment_comparison import prepared
    from test_experiment_release import notice, select
    from test_experiment_target import declared
    from test_joint_game_evidence import NOW
else:
    from tests.unit.test_experiment_acquisition import setup
    from tests.unit.test_experiment_comparison import prepared
    from tests.unit.test_experiment_release import notice, select
    from tests.unit.test_experiment_target import declared
    from tests.unit.test_joint_game_evidence import NOW


def test_official_day_cannot_precede_debut_even_with_global_status() -> None:
    for fault in ("later-debut", "later-released"):
        with pytest.raises(ValueError, match="Conflicting official"):
            select(allow=True, fault=fault)
    assert select(allow=True, fault="earlier-debut").entity_status == "unknown"


def test_sealed_legacy_evidence_does_not_issue_new_selection() -> None:
    target, lookup, *_ = declared()
    record = notice(target, lookup)
    chosen = select(allow=True)
    old = chosen.release_context.model_copy(
        update={
            "assessment": None,
            "first_release_date": int((NOW - timedelta(days=49)).timestamp()),
        }
    )
    item = chosen.model_copy(update={"release_context": old})
    assert release_receipt(item, record, archived=True) == record.receipt
    with pytest.raises(ValueError, match="Unconfirmed game release"):
        release_receipt(item, record)


@pytest.mark.parametrize("count", [6, 20])
def test_unseen_duplicate_outside_ranked_subset(count: int) -> None:
    target, *_ = declared()
    raw: list[dict[str, Any]] = [
        dict(
            id=n,
            name=target.title,
            game_type={"type": "Main Game"},
            platforms=[{"name": WINDOWS}],
            external_games=[
                {
                    "uid": str(target.steam if n in (1, count) else target.steam + n),
                    "external_game_source": {"name": "Steam"},
                }
            ],
        )
        for n in range(1, count + 1)
    ]
    request = target.request()
    assert (
        len(project_igdb_candidates(raw, request, evaluation_instant=NOW.timestamp()))
        == 5
    )
    adapter = ScreenedIdentity(target.steam)
    with pytest.raises(IgdbProjectionError, match="external_games"):
        adapter.project_candidates(raw, request, evaluation_instant=NOW.timestamp())
    raw[-1]["external_games"][0]["uid"] = str(target.steam + count)
    assert (
        len(
            adapter.project_candidates(raw, request, evaluation_instant=NOW.timestamp())
        )
        == 5
    )


@pytest.mark.parametrize("unsafe", ["\u0081", "\u202e", "\u2069"])
def test_bad_status_cannot_poison_an_independent_result(unsafe: str) -> None:
    target, *_ = declared()
    candidate, other = project_igdb_candidates(
        [
            {
                "id": 1,
                "name": target.title,
                "game_status": {"status": "Released" + unsafe},
            },
            {"id": 2, "name": "Other"},
        ],
        target.request(),
        evaluation_instant=NOW.timestamp(),
    )
    assert other.source_game_id == 2
    assessment = candidate.release_context.assessment
    assert (
        assessment
        and assessment.overall == "unrecognized"
        and assessment.verdict == "conflict"
    )


def test_later_profile_debut_without_notice_stops_before_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    payload = provider.data.itad.bound_payload()
    payload[0]["first_release_date"] = int((NOW - timedelta(days=49)).timestamp())
    payload[0].pop("release_dates", None)
    monkeypatch.setattr(provider.data.itad, "bound_payload", lambda: payload)
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(run.root(lookup, ()))
    assert issued[-4:] == [5, 6, 7, 8] and provider.revoke == 2


def test_fixed_pair_cannot_lose_earliest_date_before_discovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, lookup, provider, issued = setup(monkeypatch)
    payload = provider.data.itad.bound_payload()
    payload[0].pop("first_release_date", None)
    payload[0]["release_dates"] = [
        {
            "platform": {"name": WINDOWS},
            "date": int((NOW - timedelta(days=52 if n == 31 else 50)).timestamp()),
            "status": {"name": "Full Release"},
            "human": "X" * 180,
        }
        for n in range(32)
    ]
    monkeypatch.setattr(provider.data.itad, "bound_payload", lambda: payload)
    with pytest.raises(JointStop, match="identity_admission"):
        asyncio.run(run.root(lookup, ()))
    assert issued[-4:] == [5, 6, 7, 8] and provider.revoke == 2


@pytest.mark.parametrize(
    "fault",
    [
        {"version_title": "Deluxe"},
        {"game_status": {"status": "Beta"}},
        {"version_title": "Test edition"},
        {"parent_game": {"id": 765, "name": "Parent"}},
        {"first_release_date": int((NOW - timedelta(days=49)).timestamp())},
    ],
)
def test_competition_target_recheck_precedes_candidates_and_history(
    monkeypatch: pytest.MonkeyPatch, fault: dict[str, Any]
) -> None:
    run, need, root, mock, issued = prepared(monkeypatch)
    original = mock.reference

    def conflicting(number: int) -> dict[str, Any]:
        item = original(number)
        if number == root.selected.igdb:
            item.update(fault)
        return item

    monkeypatch.setattr(mock, "reference", conflicting)
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(compare(run, need, root, (), mock))
    assert issued[16:] == [17, 18, 19, 20]
    assert mock.ids == [1950] and mock.history_count == 0 and mock.provider.revoke == 3

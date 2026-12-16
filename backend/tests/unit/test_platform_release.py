"""Windows proof is scoped independently of list size and legacy display status."""

from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.identity.igdb import (
    IgdbProjectionError,
    project_igdb_candidates,
)
from game_market_intel.identity.models import (
    MAX_PROJECTED_RESPONSE_BYTES,
    IdentityReleaseContext,
    IdentityResolveData,
    NameIdentityRequest,
)
from game_market_intel.identity.platform_release import (
    WINDOWS,
    ReleaseAssessment,
    adjudicate,
    assess_igdb,
    retention_order,
)

AT = 1_800_000_000.0


def row(
    platform: str = WINDOWS,
    status: str | None = "Full Release",
    date: int = 1_700_000_000,
) -> dict[str, Any]:
    return {
        "date": date,
        "platform": {"name": platform},
        "status": {"name": status} if status else None,
    }


def subject(*rows: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": 401,
        "name": "North Wind",
        "game_type": {"type": "Main Game"},
        "platforms": [{"name": WINDOWS}],
        "release_dates": list(rows),
    }


def evidence(item: dict[str, Any]) -> ReleaseAssessment:
    return assess_igdb(item, AT, retained=len(item["release_dates"]))


@pytest.mark.parametrize("last", [13, 32])
def test_late_windows_and_conflict_witnesses(last: int) -> None:
    item = subject(*([row("Console")] * (last - 1)), row())
    first = assess_igdb(item, AT, retained=12)
    assert first.windows_full == 1 and first.conflicts == 0
    assert first.coverage == "limited" and first.verdict == "supported"
    assert first.overall is None and first.kind == "Main Game"
    assert retention_order(item, AT)[0] == last - 1
    item["release_dates"][1] = row(status="Early Access")
    conflict = assess_igdb(item, AT, retained=12)
    assert conflict.conflicts == 1 and conflict.windows_full == 1
    assert retention_order(item, AT)[:2] == (last - 1, 1)
    assert adjudicate(conflict, official=True).verdict == "conflict"
    item["release_dates"].reverse()
    assert evidence(item).verdict == "conflict"


@pytest.mark.parametrize(
    "kind", ["DLC", "Demo", "Expansion", "Remake", "Version", "Beta", "Main Game "]
)
def test_attachments_cannot_become_base_games(kind: str) -> None:
    item = subject(row())
    item["game_type"]["type"] = kind
    assert adjudicate(evidence(item), official=True).verdict == "different-edition"


@pytest.mark.parametrize(
    "fields",
    [
        {"game_status": {"status": "Early Access"}},
        {"game_status": {"status": "Beta"}},
        {"game_status": {"status": "Released "}},
        {"platforms": [{"name": "Console"}]},
        {"first_release_date": 1_750_000_000},
        {"release_dates": [row(), row(status="Full Release ")]},
        {"release_dates": [row(), row(date=1_900_000_000)]},
        {"release_dates": [row(WINDOWS + " ")]},
    ],
)
def test_conflict_cannot_be_overridden(fields: dict[str, Any]) -> None:
    result = evidence(dict(subject(row()), **fields))
    assert result.verdict == "conflict" and result.source == "none"
    assert adjudicate(result, official=True) == result


@pytest.mark.parametrize("status", [None, "Full Release"])
def test_unassigned_future_row_cannot_be_discarded(status: str | None) -> None:
    extra = row("Console", status, date=1_900_000_000)
    assert evidence(subject(row(), extra)).verdict == "supported"
    del extra["platform"]
    assessment = evidence(subject(row(), extra))
    assert assessment.verdict == "conflict"
    assert adjudicate(assessment, official=True) == assessment


def test_missing_is_not_early_access_or_a_positive() -> None:
    result = evidence(subject())
    assert result.coverage == "missing" and result.verdict == "insufficient"
    original = evidence(subject(row(status=None)))
    assert original.overall is None and original.verdict == "insufficient"
    assert adjudicate(original, official=True).source == "official"
    assert original.source == "none"
    target = subject(row("Console"))
    target["game_status"] = {"status": "Released"}
    assert evidence(target).verdict == "insufficient"
    target["version_parent"] = {"id": 77, "name": "Wind"}
    assert adjudicate(evidence(target), official=True).verdict == "different-edition"
    with pytest.raises(ValidationError):
        ReleaseAssessment.model_validate(
            dict(result.model_dump(), source="igdb", verdict="supported")
        )
    with pytest.raises(ValidationError):
        result.with_retention(1)


def test_large_search_review_does_not_overrun_or_drop_candidates() -> None:
    rows = [row("🧊" * 128, "🌐" * 128) for _ in range(30)]
    for item in rows:
        item["release_region"] = {"region": "🌐" * 128}
        item["human"] = "🕰" * 128
    games = [
        dict(subject(*rows, row(), row(status="Early Access")), id=i)
        for i in range(1, 6)
    ]
    request = NameIdentityRequest(mode="name", game_name="North Wind")
    result = project_igdb_candidates(games, request, evaluation_instant=AT)
    assert len(result) == 5
    data = IdentityResolveData(request_mode="name", candidates=result)
    assert len(data.model_dump_json().encode()) <= MAX_PROJECTED_RESPONSE_BYTES
    for candidate in result:
        ctx = candidate.release_context
        fact = ctx.assessment
        assert fact and fact.verdict == "conflict" and fact.coverage == "limited"
        assert fact.checked == 32 and 12 <= fact.retained == len(ctx.releases) < 32
        assert [r.status for r in ctx.releases[-2:]] == ["Full Release", "Early Access"]
    games[1]["release_dates"].append(row())
    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(games, request, evaluation_instant=AT)


def test_historical_release_context_is_not_labeled_complete() -> None:
    empty = IdentityReleaseContext(releases=())
    assert empty.model_dump() == {"first_release_date": None, "releases": ()}
    with pytest.raises(ValidationError):
        IdentityReleaseContext.model_validate(
            {"releases": tuple({} for _ in range(13))}
        )

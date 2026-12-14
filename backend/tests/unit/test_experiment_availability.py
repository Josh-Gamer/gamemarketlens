"""A new secret, worker or business success cannot reconcile a prior grant."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_availability as health
from game_market_intel.services.research_risk import Dependency

if TYPE_CHECKING:
    from test_experiment_capabilities import exposure
else:
    from tests.unit.test_experiment_capabilities import exposure

NOW = datetime(2026, 10, 12, tzinfo=UTC)
END = NOW + timedelta(minutes=1)


def fixture(
    feature: health.Feature, version: int, result: health.Result
) -> health.Measurement:
    op = digest([feature, version])
    return health.Measurement(
        binding=health.Binding(
            feature=feature,
            environment=digest("isolated"),
            deployment=digest(["deployment", version]),
            worker=digest(["worker", version]),
            provider=digest("igdb"),
            application=digest("shared"),
            credential=digest(["credential reference", version]),
            operation=op,
            subject=digest("subject"),
            rights=digest("rights"),
            limits=digest("limits"),
        ),
        observation=digest(["measurement", op]),
        start=NOW,
        end=NOW,
        expires=END,
        result=result,
        authentication=digest(["issue", op]) if result == "success" else None,
        validation=digest(["validate", op]) if result == "success" else None,
        business=digest(["business", op]) if result == "success" else None,
        cleanup=digest(["cleanup", op]) if result == "success" else None,
        accounting=digest(["ledger", op]),
    )


def register(*observations: health.Measurement) -> health.Review:
    return health.Review(
        version="provider-observations-v1",
        history=observations,
        exposures=(),
        authority=digest("test authority"),
        separation=digest("test independence"),
        expires=END,
        capacity=health.Capacity(
            application=digest("shared"),
            inventory=digest("complete census"),
            verified=NOW,
            expires=END,
            maximum=25,
            active=21,
            pending=1,
            reserved=1,
            unknown=1,
        ),
    )


def read(
    row: health.Measurement, book: health.Review, *, expired: bool = False
) -> health.Assessment:
    return health.assess(
        row.binding,
        book,
        expected=row.binding.key,
        current=book.key,
        at=END if expired else NOW,
        ceiling=25,
    )


@pytest.mark.parametrize(
    "feature",
    [
        "lookup",
        "identity",
        "profile",
        "image",
        "ordinary",
        "discovery",
        "reference",
        "study",
    ],
)
def test_rotation_and_complete_success_are_not_incident_findings(
    feature: health.Feature,
) -> None:
    missing = fixture("reference", 1, "unknown")
    fresh = fixture(feature, 2, "success")
    assert missing.binding.credential != fresh.binding.credential
    book = register(missing, fresh)
    assert "missing-incident-review" in read(fresh, book).constraints
    incident = exposure(
        Dependency(resource="application", identity=missing.binding.application),
        Dependency(resource="operation", identity=missing.binding.operation),
    ).model_copy(update={"event": missing.observation})
    reviewed = book.model_copy(update={"exposures": (incident,)})
    state = read(fresh, reviewed)
    assert state.state == "verified" and state.constraints == ("incident",)
    assert read(missing, reviewed, expired=True).state == "unknown"
    assert read(fixture(feature, 3, "success"), reviewed).state == "unverified"
    assert read(fresh, reviewed, expired=True).state == "stale"
    with pytest.raises(ValueError):
        health.assess(
            fresh.binding,
            book,
            expected=fresh.binding.key,
            current=reviewed.key,
            at=NOW,
            ceiling=25,
        )


@pytest.mark.parametrize(
    "result",
    [
        "configuration",
        "authentication",
        "permission",
        "unavailable",
        "timeout",
        "quota",
        "invalid",
    ],
)
def test_feature_evidence_and_recovery_stay_separate(result: health.Result) -> None:
    failed = fixture("image", 1, result)
    ok = fixture("lookup", 1, "success")
    repaired = fixture("image", 2, "success")
    before = register(failed, ok)
    assert read(failed, before).state == "failed"
    assert not read(ok, before).constraints
    assert read(repaired, before).state == "unverified"
    after = register(failed, ok, repaired)
    assert read(failed, after).state == "failed"
    assert read(repaired, after).state == "verified"
    with pytest.raises(ValueError):
        collision = repaired.model_copy(update={"observation": failed.observation})
        read(ok, register(failed, ok, collision))
    with pytest.raises(ValueError):
        read(ok, register(ok, ok))
    for phase in ("authentication", "validation", "business", "cleanup", "accounting"):
        with pytest.raises(ValueError):
            read(ok, register(ok.model_copy(update={phase: None})))


def test_resolution_for_another_operation_cannot_close_the_incident() -> None:
    missed = fixture("discovery", 1, "unknown")
    fresh = fixture("discovery", 2, "success")
    unrelated = exposure(
        Dependency(resource="application", identity=missed.binding.application),
        Dependency(resource="operation", identity=fresh.binding.operation),
    ).model_copy(
        update={
            "event": missed.observation,
            "resolution": "contained",
            "finding": digest("unrelated"),
        }
    )
    book = register(missed, fresh).model_copy(update={"exposures": (unrelated,)})
    assert read(fresh, book).constraints == ("missing-incident-review",)


def test_concurrent_grant_headroom_and_unknowns() -> None:
    # One more grant fits exactly.
    ok = fixture("discovery", 1, "success")
    book = register(ok)
    assert book.capacity and not read(ok, book).constraints
    for change in (
        {"active": 22},
        {"active": None},
        {"pending": None},
        {"reserved": None},
        {"unknown": None},
        {"maximum": 26},
        {"application": digest("another")},
        {"expires": NOW},
    ):
        capacity = book.capacity.model_copy(update=change)
        altered = book.model_copy(update={"capacity": capacity})
        assert "capacity" in read(ok, altered).constraints

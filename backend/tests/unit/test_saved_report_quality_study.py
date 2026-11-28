"""Scope, cost and trilingual revision boundaries of the saved-report comparison."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.quality_pair import saved_manifest
from game_market_intel.research_reports.quality_pair.saved_estimate import (
    REFERENCES,
    EstimateReviewGrant,
)
from game_market_intel.research_reports.quality_pair.saved_trial import (
    Revisions,
    _edited_readings,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle


def test_saved_report_experiment_has_one_finite_disjoint_manifest() -> None:
    nodes = saved_manifest.NODES
    assert [n.ordinal for n in nodes] == list(range(11, 19))
    assert len({n.operation for n in nodes}) == 8
    assert sum(n.reserve for n in nodes[:2]) == 510152000
    assert sum(n.reserve for n in nodes[2:]) == 1430616000
    assert sum(n.reserve for n in nodes) == saved_manifest.MAXIMUM_NANO_USD


def test_new_model_use_checks_owner_original_retention_deadline_and_both_facts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 11, 28, tzinfo=UTC)
    owner = UUID(int=1)
    rid = "report-123456789abc"
    monkeypatch.setattr(saved_manifest, "REPORT_HASH", sha256(rid.encode()).hexdigest())
    snapshot = {"example": "saved"}
    permission = SimpleNamespace(
        model_metrics=True,
        retention_until=now + timedelta(days=1),
        model_use_until=now - timedelta(days=3),
    )
    original = SimpleNamespace(report_id=rid, content_sha256=saved_manifest.ORIGINAL)

    def row(ref: str) -> SimpleNamespace:
        return SimpleNamespace(
            evidence_id=ref,
            original_sha256=fingerprint(snapshot),
            subject_id="subject-0",
            model_allowed=True,
            nature="supplier_estimate",
            reading_extent="retained_fact",
        )

    all_rows = [row(r) for r in sorted(REFERENCES | {"unrelated-fact"})]
    record = SimpleNamespace(
        snapshot=SimpleNamespace(model_dump=lambda **_: snapshot),
        binding=SimpleNamespace(permission=permission),
    )
    value = SimpleNamespace(
        news_view=SimpleNamespace(binding=SimpleNamespace(original=original)),
        news=SimpleNamespace(context=SimpleNamespace(owner_user_id=owner)),
        commercial=SimpleNamespace(phases=[SimpleNamespace(records=[record])]),
        evidence=all_rows,
    )
    bundle = cast(NewsStrategyBundle, value)
    grant = EstimateReviewGrant(owner, rid, now + timedelta(hours=3))
    assert grant.evidence(bundle, now).keys() == REFERENCES
    assert permission.model_use_until == now - timedelta(days=3)
    with pytest.raises(ValueError):
        grant.evidence(bundle, grant.deadline)
    with pytest.raises(ValueError):
        EstimateReviewGrant(UUID(int=2), rid, grant.deadline).evidence(bundle, now)
    with pytest.raises(ValueError):
        EstimateReviewGrant(owner, "report-fedcba987654", grant.deadline).evidence(
            bundle, now
        )
    for obj, name, replacement in [
        (permission, "model_metrics", False),
        (permission, "retention_until", now),
        (original, "content_sha256", "0" * 64),
        (all_rows[0], "original_sha256", "4" * 64),
        (
            value,
            "evidence",
            [r for r in all_rows if r.evidence_id != sorted(REFERENCES)[0]],
        ),
    ]:
        old = getattr(obj, name)
        setattr(obj, name, replacement)
        with pytest.raises(ValueError):
            grant.evidence(bundle, now)
        setattr(obj, name, old)


def test_targeted_edits_preserve_scope_and_unedited_translations() -> None:
    langs = ("en", "zh-CN", "zh-TW")
    request = {"edition_sha256": "a" * 64, "units": [{"unit_id": "estimate"}]}
    previous: dict[str, Any] = {
        "estimate": {
            lang: {"text": "Observation", "limitations": "Attributed estimate"}
            for lang in langs
        },
        "other": {lang: "unchanged" for lang in langs},
    }
    edit = {
        "field": "text",
        "readings": dict(zip(langs, ("New wording", "新措辞", "新措辭"), strict=True)),
    }

    def patch(items: list[dict[str, object]]) -> Revisions:
        return Revisions.model_validate({"edition_sha256": "a" * 64, "items": items})

    selected: list[dict[str, object]] = [{"unit_id": "estimate", "edits": [edit]}]
    revised = _edited_readings(patch(selected), request, previous)
    assert set(revised) == {"estimate"}
    assert all(
        revised["estimate"][lang]["limitations"] == "Attributed estimate"
        for lang in langs
    )
    assert previous["estimate"]["en"]["text"] == "Observation"
    with pytest.raises(ValueError):
        _edited_readings(patch([*selected, *selected]), request, previous)
    with pytest.raises(ValueError):
        _edited_readings(
            patch([{"unit_id": "other", "edits": [edit]}]), request, previous
        )
    previous["estimate"]["zh-TW"] = None
    with pytest.raises(ValueError):
        _edited_readings(patch(selected), request, previous)

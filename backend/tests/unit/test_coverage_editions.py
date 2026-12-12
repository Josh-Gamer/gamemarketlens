"""Keep the two comparison paths, edition permits and costs disjoint."""

from datetime import UTC, datetime
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_quality_study import StudyCommand
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import blind_trial
from game_market_intel.research_reports.quality_pair import coverage_manifest as trial
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.services.paired_followup_study import PairedFollowupStudy
from game_market_intel.services.scoped_reading_cache import ComparisonCache
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger


def test_task_pg_regression_tracks_the_installed_revision() -> None:
    """Offline linkage only. The task-PG owner runs verify(migration) on SC124."""
    from alembic.script import ScriptDirectory

    from tools.verification import coverage_editions_postgresql as regression
    from tools.verification import postgresql_foundation as pg

    scripts = ScriptDirectory.from_config(pg._alembic_config())
    revision = scripts.get_revision("r6ce0156")
    assert revision is not None
    assert revision.down_revision == regression.prior.REVISION
    assert revision.revision == regression.candidate.REVISION
    assert revision.module.admit_catalog is regression.candidate.admit_catalog


def test_registered_sources_and_costs() -> None:
    assert (
        trial.ROOT == "d1aa176fe28d1c9123f91f38505afcfa2f5acc19ec0bd4782b08aa60f10d6980"
    )
    assert set(trial.PREVIEWS) == {261, 286}
    assert len({s.first for s in trial.SAMPLES}) == 2
    assert len({s.original for s in trial.SAMPLES}) == 2
    assert tuple(trial.BY_ORDINAL) == tuple(range(262, 286))
    assert len({n.operation for n in trial.NODES}) == 24
    assert (
        sum(n.reserve for n in trial.NODES) == trial.MAXIMUM_NANO_USD == 5_885_280_000
    )
    ledger = FollowupLedger(Mock(spec=Session), UUID(int=1), lambda: None)
    for n in trial.NODES:
        assert [x for x in PairedFollowupStudy.nodes if x.ordinal == n.ordinal] == [n]
        with patch.object(ledger, "_fixed_policy") as get_policy:
            assert ledger.policy_for_node(n) is get_policy.return_value
            get_policy.assert_called_once_with(39, POSTREVIEW_POLICY)


@pytest.mark.parametrize("spec", trial.SAMPLES)
def test_no_shortcut_to_a_publishable_reading(spec: trial.CoverageOriginal) -> None:
    config = spec.sample(spec.claims + spec.findings)
    assert config.final_reading_version == 3 and config.repair_language_finals
    with pytest.raises(ValueError):
        spec.sample(spec.claims + spec.findings + 1)
    nodes = spec.nodes
    assert sum(n.reserve for n in nodes if n.gate is None) == 965_008_000
    assert sum(n.reserve for n in nodes) == 2_942_640_000
    paths: list[tuple[int, ...]] = []

    def walk(prefix: tuple[int, ...]) -> None:
        last = prefix[-1]
        assert trial.BY_ORDINAL[last] == spec
        if trial.may_finish(last):
            paths.append(prefix)
        for dest in trial.following(last):
            assert dest > last
            walk((*prefix, dest))

    walk((spec.start,))
    # 2 choices on the first content vote. For each language skip, reject
    # an unusable edit, or use one edit followed by one independent review.
    assert len(paths) == len(set(paths)) == 2 * 3**3
    for path in paths:
        assert {spec.start + i for i in (0, 3, 4, 5)} <= set(path)
        for off in (2, 7, 9, 11):
            if spec.start + off in path:
                assert spec.start + off - 1 in path
        assert (spec.start + 1 in path) == (spec.start + 2 in path)


@pytest.mark.parametrize("ordinal", range(261, 287))
@pytest.mark.parametrize("arm", ["candidate", "baseline"])
def test_only_registered_finals_can_be_read(ordinal: int, arm: str) -> None:
    StudyCommand.model_validate(dict(ordinal=str(ordinal), experiment="followup"))
    cache = ComparisonCache()
    cmd = dict(
        view="reading",
        ordinal=str(ordinal),
        arm=arm,
        language="en",
        confirmation="172ba3be-cce5-427f-bd53-2375fbb20a0d",
    )
    if ordinal not in (265, 266, 267, 277, 278, 279):
        assert ordinal not in cache.locks
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate(cmd)
        return
    assert (ordinal, arm) in cache.pdfs
    assert cache.pdfs[ordinal, "candidate"] is not cache.pdfs[ordinal, "baseline"]
    assert ReadingCommand.model_validate(cmd).ordinal == str(ordinal)
    with pytest.raises(ValidationError):
        ReadingCommand.model_validate({**cmd, "view": "pdf"})
    ReadingCommand.model_validate({**cmd, "view": "pdf", "edition_sha256": "a" * 64})


def test_exclude_whole_finding_for_every_reference_to_removed_layer() -> None:
    saved = Mock(spec=NewsStrategyBundle, base=Mock(), news=Mock())
    material = Mock()
    # Observations within a commercial source must be scoped just like estimates.
    material.evidence = [Mock(evidence_id="observation"), Mock(evidence_id="estimate")]
    saved.commercial_materials.return_value = [material]
    artifact = Mock(bundle=saved)
    kept = Mock(finding_id="supported", supports=["base"], counterevidence=[])
    for field in [
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
    ]:
        setattr(kept, field, None)
    artifact.accepted = [
        kept,
        Mock(finding_id="one", supports=["base", "estimate"], counterevidence=[]),
        Mock(finding_id="two", supports=["base"], counterevidence=["observation"]),
    ]
    limited = Mock(base=saved.base, news=saved.news, commercial=None)
    now = datetime.now(UTC)
    with (
        patch.object(NewsStrategyBundle, "model_validate", return_value=limited),
        patch.object(blind_trial, "build_numeric_catalog") as catalog,
    ):
        assert (
            blind_trial.retained_input(
                artifact, now, expected_findings=1, omit_commercial=("one", "two")
            )
            is limited
        )
        catalog.assert_called_once_with(limited, now=now)
        with pytest.raises(ValueError, match="commercial dependencies"):
            blind_trial.retained_input(
                artifact, now, expected_findings=1, omit_commercial=("one", "supported")
            )
        with pytest.raises(ValueError, match="Different saved review"):
            blind_trial.retained_input(
                artifact, now, expected_findings=1, omit_commercial=("one",)
            )

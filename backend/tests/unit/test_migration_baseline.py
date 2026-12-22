"""Synthetic evidence only. No database, restored image or command execution."""

from dataclasses import replace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import review_transfer_catalog as catalog
from game_market_intel.storage.postgresql.research_cost_catalog import CatalogLimits
from tools.database_plan import digest
from tools.verification import migration_baseline as lab
from tools.verification.catalog_measurement import Measurement


def _group() -> Measurement:
    return Measurement(
        catalog.REVISION,
        catalog.CONTRACT,
        catalog.REVISION,
        catalog.FULL_SHA256,
        catalog.COMPACT_SHA256,
        catalog.FULL_BYTES,
        CatalogLimits(**catalog.COUNTS),
    )


def _row(instance: int) -> lab.Capture:
    return lab.Capture(
        uuid4(),
        digest(["instance", instance]),
        instance,
        180007,
        digest("settings"),
        digest("historical scripts through predecessor"),
        _group(),
        lab.Synthetic(
            digest("configuration"),
            digest("generator and seed"),
            digest("permissions"),
            digest("history"),
            digest("protected rows"),
            digest("ledger"),
        ),
    )


def _bind(original: lab.Capture, restored: lab.Capture) -> lab.Baseline:
    return lab.bind(
        original,
        restored,
        catalog,
        artifact=digest("artifact"),
        chain=original.chain,
        full_chain_receipt=digest("full rebuild receipt"),
    )


def _case() -> tuple[lab.Baseline, lab.Pins, lab.Capture]:
    baseline = _bind(_row(1), _row(2))
    original = baseline.original
    pins = lab.Pins(
        baseline.key,
        baseline.artifact,
        original.chain,
        baseline.full_chain_receipt,
        original.fixture.configuration,
        original.fixture.seed,
    )
    return baseline, pins, _row(3)


def _choice(
    baseline: lab.Baseline | None,
    pins: lab.Pins | None,
    row: lab.Capture,
    *,
    force_full: bool = False,
) -> str:
    return lab.choose(
        baseline,
        row,
        catalog,
        pins,
        task=row.task,
        instance=row.instance,
        force_full=force_full,
    )


def test_review_and_fresh_evidence_are_both_required() -> None:
    baseline, pins, row = _case()
    assert lab.eligible(baseline, catalog, pins)
    assert _choice(baseline, pins, row) == "reuse_predecessor"
    assert not lab.eligible(baseline, catalog, pins, force_full=True)
    assert _choice(baseline, pins, row, force_full=True) == "full_rebuild"
    assert _choice(None, pins, row) == "full_rebuild"
    assert _choice(baseline, None, row) == "full_rebuild"
    for stale in (None, baseline.original, baseline.restored):
        decision = lab.choose(
            baseline, stale, catalog, pins, task=row.task, instance=row.instance
        )
        assert decision == "full_rebuild"
    for old in (baseline.original, baseline.restored):
        assert _choice(baseline, pins, old) == "full_rebuild"
    for task, instance in ((uuid4(), row.instance), (row.task, digest("elsewhere"))):
        decision = lab.choose(
            baseline, row, catalog, pins, task=task, instance=instance
        )
        assert decision == "full_rebuild"


def test_manifest_does_not_approve_itself_or_other_deployment_profiles() -> None:
    baseline, pins, row = _case()
    other = digest("different")
    for changed in (
        replace(pins, approved_manifest=other),
        replace(pins, artifact=other),
        replace(pins, chain=other),
        replace(pins, full_chain_receipt=other),
        replace(pins, configuration=other),
        replace(pins, seed=other),
    ):
        assert not lab.eligible(baseline, catalog, changed)
        assert _choice(baseline, changed, row) == "full_rebuild"
    for altered in (
        replace(baseline, image="other"),
        replace(baseline, artifact=other),
        replace(baseline, full_chain_receipt=other),
        replace(baseline, restored=_row(4)),
        replace(baseline, restored=baseline.original),
    ):
        assert not lab.eligible(altered, catalog, pins)
    other_image = replace(baseline, image="other")
    wrong = replace(pins, approved_manifest=other_image.key)
    assert not lab.eligible(other_image, catalog, wrong)


def test_reject_shared_instance_and_every_material_difference() -> None:
    baseline, pins, row = _case()
    original = baseline.original
    other = digest("changed")
    group = row.catalog
    dimensions = group._dimensions._replace(columns=0)
    fixture = row.fixture
    for changed in (
        replace(row, instance=original.instance),
        replace(row, boot=original.boot),
        replace(row, settings=other),
        replace(row, server=180006),
        replace(row, server=170018),
        replace(row, chain=other),
        replace(row, catalog=replace(group, observed_revision="wrong")),
        replace(row, catalog=replace(group, contract="wrong")),
        replace(row, catalog=replace(group, full_bytes=group.full_bytes + 1)),
        replace(row, catalog=replace(group, full_sha256=other)),
        replace(row, catalog=replace(group, compact_sha256=other)),
        replace(row, catalog=replace(group, _dimensions=dimensions)),
        replace(row, fixture=replace(fixture, configuration=other)),
        replace(row, fixture=replace(fixture, permissions=other)),
        replace(row, fixture=replace(fixture, seed=other)),
        replace(row, fixture=replace(fixture, history=other)),
        replace(row, fixture=replace(fixture, protected=other)),
        replace(row, fixture=replace(fixture, ledger=other)),
        replace(row, fixture=replace(fixture, ledger=fixture.history)),
        replace(row, fixture=replace(fixture, ledger="")),
    ):
        with pytest.raises(ValueError):
            _bind(original, changed)
        assert _choice(baseline, pins, changed) == "full_rebuild"


def _capture(c: Connection, row: lab.Capture) -> lab.Capture:
    return lab.capture(
        c,
        row.task,
        catalog,
        instance=row.instance,
        chain=row.chain,
        fixture=row.fixture,
    )


def test_capture_requires_guarded_read_only_consistent_snapshot() -> None:
    row = _row(1)
    c = MagicMock(spec=Connection)
    c.invalidated = False
    c.get_transaction.return_value = object()
    result = c.exec_driver_sql.return_value.one
    result.return_value = (row.server, True, row.boot, row.settings)
    module = "tools.verification.catalog_measurement"
    with (
        patch(module + "._isolated") as guard,
        patch(module + ".measure", return_value=row.catalog) as measure,
    ):
        guard.side_effect = ValueError("wrong task")
        with pytest.raises(ValueError, match="wrong task"):
            _capture(c, row)
        c.exec_driver_sql.assert_not_called()
        measure.assert_not_called()
        guard.side_effect = None
        assert _capture(c, row) == row
        guard.assert_called_with(c, row.task)
        measure.assert_called_once_with(c, row.task, catalog)
        c.exec_driver_sql.assert_called_once_with(lab._PROFILE)
        assert lab._PROFILE.strip().startswith("SELECT ")
        assert "transaction_read_only" in lab._PROFILE
        assert "repeatable read" in lab._PROFILE
        result.return_value = (row.server, False, row.boot, row.settings)
        with pytest.raises(ValueError, match="read-only"):
            _capture(c, row)
        result.return_value = (row.server, True, row.boot, row.settings)
        c.get_transaction.side_effect = [object(), object()]
        with pytest.raises(ValueError, match="Interrupted"):
            _capture(c, row)
        c.get_transaction.side_effect = None
        measure.return_value = replace(row.catalog, full_bytes=1)
        with pytest.raises(ValueError, match="catalog pins"):
            _capture(c, row)
    c.execute.assert_not_called()
    c.commit.assert_not_called()
    c.rollback.assert_not_called()

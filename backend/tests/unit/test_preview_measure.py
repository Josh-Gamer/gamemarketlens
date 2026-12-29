"""Synthetic guarded history and both SDK orientations without old ballots."""

from dataclasses import asdict, replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid5

import psycopg
import pytest
import test_experiment_preview_lineage as cases
import test_preview_chain_integrity as chain
import test_preview_history_fourth as projection
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    VERSION,
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    FirstCell,
    Request,
)
from game_market_intel.services import experiment_preview_lineage as lineage
from game_market_intel.services import experiment_preview_measure as sizing
from game_market_intel.services.experiment_panel_preflight import Measurement
from game_market_intel.storage.postgresql.preview_history_visibility import (
    GUARDED_PROJECTION,
)
from tools.verification import citation_panel_fixture as probe

if TYPE_CHECKING:
    from test_experiment_panel_bytes import _sdk_body
else:
    from tests.unit.test_experiment_panel_bytes import _sdk_body

batch = cases.batch
fourth = chain.fourth
_REQUEST = cases._id("preview-only")
_SEAL = cases._pin("seal-4")


@pytest.fixture(scope="module")
def candidate() -> CitedPanel:
    source = probe._original(cases._id("owner"), cases._id("trial"))
    projected = probe._projection(
        source, cases._id("new-study"), source.batch.closes + timedelta(hours=1), CHOICE
    )
    return replace(projected.build(), execution=digest("sizing-only"), blocks=True)


def _connection(proof: lineage.FourthEvidence, **changes: object) -> MagicMock:
    connection = MagicMock(spec=Connection)
    connection.dialect = MagicMock(name="pg")
    connection.dialect.name = "postgresql"
    connection.engine = MagicMock(echo=False, hide_parameters=True)
    connection.in_transaction.return_value = True
    connection.get_isolation_level.return_value = "REPEATABLE READ"
    driver = MagicMock(spec=psycopg.Connection)
    driver.autocommit = False
    driver.info.transaction_status = TransactionStatus.INTRANS
    connection.connection.driver_connection = driver
    result = connection.execute.return_value.__enter__.return_value
    row = {**projection._row(proof), "fourth_visible": True, **changes}
    result.keys.return_value = tuple(row)
    result.__iter__.return_value = [tuple(row.values())]
    return connection


def _scope(batch: cases.Batch, panel: CitedPanel, request: UUID = _REQUEST) -> str:
    # Independent registration pins. No journal fields or fourth binding.
    pins = [item.model_dump(mode="json") for item in batch[1] if item.singleton != 4]
    return digest(["position-zero-input-v1", str(request), panel.key, _SEAL, pins])


def _size(
    connection: Connection,
    panel: CitedPanel,
    batch: cases.Batch,
    expected: str,
    request: UUID = _REQUEST,
) -> sizing.Sizing:
    rows, pins = batch
    return sizing.measure_position_zero(
        connection,
        panel,
        rows,
        (pins[0], *pins[2:]),
        request=request,
        fourth_seal=_SEAL,
        expected=expected,
        at=panel.opened,
    )


def test_guard_then_size_both_directions(
    batch: cases.Batch, fourth: lineage.FourthEvidence, candidate: CitedPanel
) -> None:
    connection = _connection(fourth)
    expected = _scope(batch, candidate)
    seen: list[tuple[UUID, str]] = []
    probes: list[tuple[str, int, int]] = []
    verify = ReviewWire.verify_envelope

    def capture(wire: ReviewWire, ask: Request, native: Row) -> None:
        connection.execute.assert_called_once()
        verify(wire, ask, native)
        assert wire.version == VERSION
        assert wire.envelope["text"]["format"]["name"] == "BoundLocationsV2"
        actual = _sdk_body(wire.envelope)
        blind_wire.require_body(wire.body, actual)
        seen.append((wire.operation, ask.packet.assignment.candidate))
        original = blind_wire.request_body(native)
        probes.append((wire.commitment, len(original), len(actual)))

    assert candidate.inherited is None
    with patch.object(ReviewWire, "verify_envelope", capture):
        result = _size(connection, candidate, batch, expected)
    assert seen == [
        (uuid5(_REQUEST, f"blind-v1/{pos}"), side)
        for pos in range(4, 37)
        for side in ("left", "right")
    ]
    assert str(connection.execute.call_args.args[0]) == GUARDED_PROJECTION
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()
    assert asdict(result) == {
        "exclusion": {
            "excluded": (1, 2, 3),
            "original_seals_reverified": False,
            "fourth_binding_reverified": False,
            "authorized": False,
            "new_cost": 0,
        },
        "candidates": 33,
        "directions": 66,
        "largest": max(row[2] for row in probes),
        "limit": blind_wire.POLICY.limit,
        "commitment": digest(
            [expected, VERSION, blind_wire.SDK_VERSION, blind_wire.POLICY.limit, probes]
        ),
    }


def test_refuse_votes_live_input_and_rebinding_before_query(
    batch: cases.Batch, candidate: CitedPanel
) -> None:
    connection = MagicMock(spec=Connection)
    expected = _scope(batch, candidate)
    for invalid in (
        replace(candidate, inherited=cast(FirstCell, object())),
        replace(candidate, synthetic=False),
        replace(candidate, blocks=False),
    ):
        with pytest.raises(PermissionError, match="^Synthetic position-zero"):
            _size(connection, invalid, batch, expected)
    with pytest.raises(ValueError, match="^Different position-zero registration"):
        _size(connection, candidate, batch, expected, cases._id("other"))
    connection.execute.assert_not_called()


def test_history_refusal_precedes_measurement(
    batch: cases.Batch, fourth: lineage.FourthEvidence, candidate: CitedPanel
) -> None:
    expected = _scope(batch, candidate)
    with patch.object(sizing, "_measure") as measure:
        for change, cause in (
            ({"fourth_visible": False}, "Incomplete fourth visibility"),
            ({"marker__matches": False}, "Unconfirmed fourth source markers"),
            ({"counts__postings": 1}, "Unexpected fourth activity"),
        ):
            with pytest.raises(ValueError, match=f"^{cause}[.]$"):
                _size(_connection(fourth, **change), candidate, batch, expected)
        old = batch[1][-1].ticket
        with pytest.raises(ValueError, match="^Reused position-zero identity"):
            old_scope = _scope(batch, candidate, old)
            _size(_connection(fourth), candidate, batch, old_scope, old)
        measure.assert_not_called()


def test_native_total_cannot_substitute_for_light_probe_coverage(
    batch: cases.Batch, fourth: lineage.FourthEvidence, candidate: CitedPanel
) -> None:
    native = Measurement(33, 1, blind_wire.POLICY.limit)
    with (
        patch.object(sizing, "_measure", return_value=native),
        pytest.raises(ValueError, match="^Incomplete position-zero sizing"),
    ):
        _size(_connection(fourth), candidate, batch, _scope(batch, candidate))

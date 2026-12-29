"""Offline native-column fixtures for the fourth history projection."""

import re
from unittest.mock import MagicMock

import psycopg
import pytest
import test_experiment_preview_lineage as cases
import test_preview_chain_integrity as history
from psycopg.pq import TransactionStatus
from pydantic import ValidationError
from sqlalchemy import Connection, text

from game_market_intel.services import experiment_preview_fourth as registration
from game_market_intel.services import experiment_preview_lineage as preview
from game_market_intel.storage.postgresql import preview_history_fourth as pg
from game_market_intel.storage.postgresql import preview_history_visibility as visible

batch = cases.batch
fourth = history.fourth


def _row(proof: preview.FourthEvidence) -> dict[str, object]:
    parts = proof.model_dump()
    parts["first"], parts["second"] = parts.pop("pointers")
    for name in ("roster", "successor_roster"):
        parts[name]["samples"] = list(parts[name]["samples"])
    row: dict[str, object] = {
        f"{group}__{field}": value
        for group, columns in parts.items()
        for field, value in columns.items()
    }
    row["marker__matches"] = True
    return row


def _decode(*rows: dict[str, object]) -> preview.FourthEvidence:
    return registration.project(
        rows,
        owner=cases._id("owner"),
        old_study=cases._id("original"),
        old_task=cases._id("task"),
        ledger_pin=cases._pin("ledger"),
        fourth_seal=cases._pin("seal-4"),
    )


def _verify(
    batch: cases.Batch,
    row: dict[str, object],
    anchors: tuple[preview.Anchor, ...] | None = None,
) -> preview.Exclusion:
    panels, pins = batch
    return registration.verify_preview(
        panels,
        (pins[0], *pins[2:]) if anchors is None else anchors,
        (row,),
        owner=cases._id("owner"),
        old_study=cases._id("original"),
        old_task=cases._id("task"),
        ledger_pin=cases._pin("ledger"),
        fourth_seal=cases._pin("seal-4"),
    )


def test_guarded_history_readback(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    connection = MagicMock(spec=Connection)
    connection.dialect = MagicMock()
    connection.dialect.name = "postgresql"
    connection.engine = MagicMock(echo=False, hide_parameters=True)
    result = connection.execute.return_value.__enter__.return_value
    panels, pins = batch
    row = dict(_row(fourth), fourth_visible=True)
    anchors = (pins[0], *pins[2:])

    def check(*items: dict[str, object]) -> preview.Exclusion:
        result.keys.return_value = tuple(row)
        result.__iter__.return_value = [tuple(item.values()) for item in items]
        return registration.verify_guarded_preview(
            connection,
            panels,
            anchors,
            owner=cases._id("owner"),
            old_study=cases._id("original"),
            old_task=cases._id("task"),
            ledger_pin=cases._pin("ledger"),
            fourth_seal=cases._pin("seal-4"),
        )

    required = "^Protected preview snapshot required[.]$"
    connection.in_transaction.return_value = True
    connection.get_isolation_level.return_value = "REPEATABLE READ"
    driver = MagicMock(spec=psycopg.Connection)
    connection.connection.driver_connection = driver
    for autocommit, state in (
        (True, TransactionStatus.INTRANS),
        (False, TransactionStatus.IDLE),
        (False, TransactionStatus.ACTIVE),
        (False, TransactionStatus.INERROR),
        (False, TransactionStatus.UNKNOWN),
    ):
        driver.autocommit = autocommit
        driver.info.transaction_status = state
        with pytest.raises(ValueError, match=required):
            check(row)
    connection.get_isolation_level.assert_not_called()
    driver.autocommit = False
    driver.info.transaction_status = TransactionStatus.INTRANS
    for active, isolation in ((True, "READ COMMITTED"), (False, "REPEATABLE READ")):
        connection.in_transaction.return_value = active
        connection.get_isolation_level.return_value = isolation
        with pytest.raises(ValueError, match=required):
            check(row)
    connection.execute.assert_not_called()
    connection.in_transaction.return_value = True
    assert check(row) == _verify(batch, _row(fourth))
    connection.execute.assert_called_once()

    def replace_transaction(*args: object) -> bool:
        connection.get_transaction.return_value = object()
        return False

    connection.execute.return_value.__exit__.side_effect = replace_transaction
    with pytest.raises(ValueError, match=required):
        check(row)
    connection.execute.return_value.__exit__.side_effect = None
    connection.get_isolation_level.return_value = "SERIALIZABLE"
    assert check(row) == _verify(batch, _row(fourth))
    statement, params = connection.execute.call_args.args
    assert str(statement) == visible.GUARDED_PROJECTION
    assert params == {
        "owner": cases._id("owner"),
        "old_study": cases._id("original"),
        "old_task": cases._id("task"),
        "ledger_pin": cases._pin("ledger"),
        "fourth_seal": cases._pin("seal-4"),
    }
    for gate in (False, None, 1, "true"):
        with pytest.raises(ValueError, match="^Incomplete fourth visibility[.]$"):
            check(dict(row, fourth_visible=gate))
    for rows in ((), (row, row), (dict(row, enrollment__singleton=None),)):
        with pytest.raises(ValueError, match="^Missing or repeated fourth history[.]$"):
            check(*rows)
    with pytest.raises(ValueError, match="^Unexpected fourth activity[.]$"):
        check(dict(row, counts__postings=1))
    with pytest.raises(ValueError, match="^Unconfirmed fourth source markers[.]$"):
        check(dict(row, marker__matches=False))
    connection.commit.assert_not_called()
    connection.rollback.assert_not_called()


def test_registration_stays_server_side(fourth: preview.FourthEvidence) -> None:
    params = text(pg.PROJECTION).compile().params
    assert params is not None
    assert set(params) == {
        "owner",
        "old_study",
        "old_task",
        "ledger_pin",
        "fourth_seal",
    }
    # The database checks the registration. The reader may receive neither
    # selections nor scope, budget, raw bytes or the mandate as a substitute.
    columns = pg.PROJECTION.split("IS TRUE AS marker__matches,", 1)[1]
    columns = columns.split("FROM enrolled g4", 1)[0].strip()
    labels = re.findall(r" AS ([a-z_]+__[a-z_]+)\b", columns)
    assert len(set(labels)) == len(labels)
    assert set(labels) == set(_row(fourth)) - {"marker__matches"}
    for item in columns.split(","):
        column = re.fullmatch(r"[a-z0-9_]+\.([a-z_]+) AS [a-z_]+__\1", item.strip())
        assert column and column[1] not in {"scope", "budget", "target", "packet"}


def test_native_projection_round_trip_and_lineage(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    row = _row(fourth)
    assert "r5.opens AS successor_roster__opens" in pg.PROJECTION
    assert "t0.binding AS registration__binding" in pg.PROJECTION
    assert _decode(row) == fourth
    result = _verify(batch, row)
    assert result.excluded == (1, 2, 3) and result.new_cost == 0
    assert not result.fourth_binding_reverified
    assert not result.original_seals_reverified and not result.authorized
    with pytest.raises(ValueError, match="^Unexpected fourth activity[.]$"):
        _verify(batch, dict(row, counts__postings=1))
    with pytest.raises(ValueError, match="^Different fourth successor preview[.]$"):
        _verify(batch, dict(row, preview__born=batch[0][2].opened))


def test_restricted_path_requires_marker_match_and_external_seal(
    batch: cases.Batch, fourth: preview.FourthEvidence
) -> None:
    row = _row(fourth)
    pins = batch[1]
    for anchors in (pins, pins[1:], pins[:-1], ()):
        with pytest.raises(ValueError, match="^Unexpected preview anchors[.]$"):
            _verify(batch, row, anchors)
    for match in (False, None, "true", 1):
        with pytest.raises(ValueError, match="^Unconfirmed fourth source markers[.]$"):
            _verify(batch, dict(row, marker__matches=match))
    fields = ("enrollment__seal", "plan__seal", "preview__old_seal")
    for altered in ((fields[0],), (fields[1],), (fields[2],), fields):
        changed = {key: cases._pin("different") for key in altered}
        with pytest.raises(ValueError, match="^Different fourth registration seal[.]$"):
            _verify(batch, {**row, **changed})


def test_fourth_projection_needs_one_exact_result(
    fourth: preview.FourthEvidence,
) -> None:
    row = _row(fourth)
    for rows in ((), (row, row)):
        with pytest.raises(ValueError, match="^Missing or repeated fourth history[.]$"):
            _decode(*rows)
    with pytest.raises(ValueError, match="^Unexpected fourth history columns[.]$"):
        _decode(dict(row, unrequested=1))
    for key in row:
        incomplete = row.copy()
        del incomplete[key]
        with pytest.raises(ValueError, match="^Unexpected fourth history columns[.]$"):
            _decode(incomplete)
    for key in ("roster__samples", "successor_roster__samples"):
        for malformed in (None, [], [cases._id("one")], "two", fourth.roster.samples):
            message = "^Unexpected fourth history sample array[.]$"
            with pytest.raises(ValueError, match=message):
                _decode({**row, key: malformed})


def test_fourth_projection_scope_and_types(fourth: preview.FourthEvidence) -> None:
    row = _row(fourth)
    for part in ("enrollment", "successor", "preview"):
        for field in ("owner_id", "ledger_pin"):
            value = cases._id("other") if field == "owner_id" else cases._pin("other")
            with pytest.raises(ValueError, match="^Foreign fourth history[.]$"):
                _decode({**row, f"{part}__{field}": value})
    for field in ("old_study", "old_task", "ledger_pin"):
        changed = row.copy()
        for part in ("enrollment", "successor", "preview"):
            key = f"{part}__{field}"
            if key in changed:
                changed[key] = (
                    cases._pin("other") if field == "ledger_pin" else cases._id("other")
                )
        with pytest.raises(ValueError, match="^Foreign fourth history[.]$"):
            _decode(changed)
    for key in ("plan__study", "registration__opens", "admit__exposure"):
        with pytest.raises(ValidationError) as error:
            _decode({**row, key: str(row[key])})
        assert error.value.errors()[0]["loc"] == tuple(key.split("__"))
    with pytest.raises(ValidationError) as error:
        _decode(dict(row, counts__leases=False))
    assert error.value.errors()[0]["loc"] == ("counts", "leases")

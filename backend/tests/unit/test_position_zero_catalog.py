"""The empty local installer and hosted projection have disjoint pins."""

from dataclasses import replace
from unittest.mock import Mock

import psycopg
import pytest
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import position_zero as ddl
from game_market_intel.storage.postgresql import position_zero_catalog as catalog
from game_market_intel.storage.postgresql import position_zero_upgrade as upgrade
from game_market_intel.storage.postgresql import review_preparation_upgrade as prior
from game_market_intel.storage.postgresql import standing_return_catalog
from tools.verification import catalog_measurement as lab

_TASK = "gmi_g16w_0123456789ab"
_HOST = catalog.Measurement(
    catalog.FULL_SHA256, catalog.COMPACT_SHA256, catalog.FULL_BYTES
)


def test_inert_definitions_cannot_supply_authority() -> None:
    program = ddl.disabled_installation()
    assert program.count("!unbound-no-database!") == 7
    assert "inet_server_addr()" in program
    assert "inet_server_port()" in program
    assert all(s not in program for s in ("@ZERO_TARGET@", "@POLICY@", "@DECISIONS@"))
    assert program.endswith(ddl.verify_empty() + "SET LOCAL ROLE NONE;\n")
    stub = ddl.Installation("a" * 64, "b" * 64, "c" * 64)
    assert stub.inventory not in repr(stub)
    for invalid in (
        stub,
        replace(stub, inventory="!unbound-no-database!"),
        replace(stub, decisions="disabled"),
        replace(stub, policy="disabled"),
    ):
        with pytest.raises(ValueError):
            ddl.reviewed(invalid)


def _connection(database: str) -> Mock:
    c = Mock(spec=Connection)
    driver = Mock(spec=psycopg.Connection)
    driver.info.dbname = database
    driver.info.hostaddr = "127.0.0.1"
    driver.info.port = 5432
    driver.closed = False
    c.connection.driver_connection = driver
    return c


def test_profile_is_not_chosen_by_trying_both_digests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert _HOST != catalog.DISABLED
    snapshot = {"catalog": {"counts": catalog.COUNTS}}
    monkeypatch.setattr(catalog, "snapshot", Mock(return_value=snapshot))
    for db, expected, other in (
        (_TASK, catalog.DISABLED, _HOST),
        ("hosted", _HOST, catalog.DISABLED),
    ):
        c = _connection(db)
        assert catalog.measurements(c) == expected
        assert catalog.measurements(c.connection.driver_connection) == expected
        fingerprint = Mock(return_value=other.compact)
        definition = Mock(return_value=other.full)
        monkeypatch.setattr(catalog, "catalog_fingerprint", fingerprint)
        monkeypatch.setattr(catalog, "definition_digest", definition)
        with pytest.raises(ValueError, match="catalog differs"):
            catalog.verify_upgrade(c)
        definition.assert_not_called()
        fingerprint.return_value = expected.compact
        with pytest.raises(ValueError, match="definitions differ"):
            catalog.verify_upgrade(c)
        definition.return_value = expected.full
        catalog.verify_upgrade(c)
        assert definition.call_args.kwargs["expected_size"] == expected.size


def test_isolated_endpoint_and_receipt_must_agree() -> None:
    for database, host, port in (
        (_TASK, "192.0.2.1", 5432),
        (_TASK, "127.0.0.1", 5678),
        (_TASK + "0", "127.0.0.1", 5432),
        ("", "127.0.0.1", 5432),
    ):
        c = _connection(database)
        c.connection.driver_connection.info.hostaddr = host
        c.connection.driver_connection.info.port = port
        with pytest.raises(ValueError):
            catalog.measurements(c)
    assert lab.isolated_pins(standing_return_catalog) == (
        standing_return_catalog.FULL_SHA256,
        standing_return_catalog.COMPACT_SHA256,
        standing_return_catalog.FULL_BYTES,
    )
    assert lab.isolated_pins(catalog) == catalog.DISABLED
    measured = lab.Measurement(
        catalog.REVISION,
        catalog.CONTRACT,
        catalog.REVISION,
        *catalog.DISABLED,
        lab._counts(catalog.COUNTS, catalog.LIMITS),
    )
    measured.verify(catalog)
    for conflict in (
        replace(measured, full_bytes=_HOST.size),
        replace(measured, full_sha256=_HOST.full),
        replace(measured, compact_sha256=_HOST.compact),
        replace(measured, observed_revision=standing_return_catalog.REVISION),
    ):
        with pytest.raises(ValueError):
            conflict.verify(catalog)


@pytest.mark.parametrize(
    "visible,active", [(False, False), (None, False), (True, True)]
)
def test_partial_visibility_or_activity_is_not_empty(
    monkeypatch: pytest.MonkeyPatch, visible: bool | None, active: bool
) -> None:
    monkeypatch.setattr(prior, "verify_readback", Mock())
    c = _connection("hosted")
    c.exec_driver_sql.return_value.scalar_one_or_none.return_value = visible
    c.exec_driver_sql.return_value.scalar_one.return_value = active
    with pytest.raises(ValueError, match="visibility|activity"):
        upgrade.verify_readback(c, Mock(), Mock(), "conservation")
    assert c.exec_driver_sql.call_count == (2 if visible else 1)

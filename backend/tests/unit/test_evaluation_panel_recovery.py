"""SC169 recovery admission. Keep closed tickets and held fees immutable."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import evaluation_panel_recovery as history
from game_market_intel.storage.postgresql import panel_recovery_upgrade as upgrade

SEAL = "1" * 64
BINDING = "2" * 64
ORIGINAL = "3" * 64
PIN = history.closure_pin(SEAL, BINDING, ORIGINAL)


def test_closure_pins_the_old_authority_and_the_unique_ticket() -> None:
    expected = f"gml-panel-unstarted-v1:{SEAL}:{BINDING}:{ORIGINAL}"
    assert PIN == sha256(expected.encode("ascii")).hexdigest()
    for changed in (
        (BINDING, SEAL, ORIGINAL),
        (SEAL, ORIGINAL, BINDING),
        (SEAL, BINDING, SEAL),
    ):
        assert history.closure_pin(*changed) != PIN


@pytest.mark.parametrize("position", range(7))
@pytest.mark.parametrize("refusal", [True, None, 0])
def test_no_ambiguous_or_failed_guard_permits_transfer(
    position: int, refusal: bool | int | None
) -> None:
    connection = MagicMock(spec=Connection)
    row: list[object] = [False] * 7
    row[position] = refusal
    result = connection.exec_driver_sql.return_value
    result.one.return_value = tuple(row)
    with pytest.raises(ValueError, match="historical panel"):
        upgrade._closed(connection, SEAL, PIN)
    result.one.return_value = (False,) * 7
    upgrade._closed(connection, SEAL, PIN)
    connection.commit.assert_not_called()


def test_unbound_or_expired_preview_stops_before_catalog_access() -> None:
    c = MagicMock(spec=Connection)
    invalid = upgrade.Preview(
        uuid4(),
        uuid4(),
        "4" * 64,
        "5" * 40,
        uuid4(),
        "6" * 64,
        "7" * 64,
        "8" * 64,
        datetime.now(UTC) - timedelta(seconds=30),
    )
    with pytest.raises(ValueError):
        upgrade.install(c, seal=SEAL, decision=PIN, preview=invalid)
    with pytest.raises(ValueError):
        upgrade.install(c, preview=invalid)
    with pytest.raises(ValueError):
        upgrade.install(c, seal=SEAL, decision=PIN)
    c.exec_driver_sql.assert_not_called()
    c.execute.assert_not_called()


@pytest.mark.parametrize("seal", ["", "0" * 64, PIN, SEAL[:-1], "X" * 64])
def test_reject_ambiguous_pin_without_querying(seal: str) -> None:
    c = MagicMock(spec=Connection)
    with pytest.raises(ValueError):
        upgrade._closed(c, seal, PIN)
    c.exec_driver_sql.assert_not_called()
    c.execute.assert_not_called()

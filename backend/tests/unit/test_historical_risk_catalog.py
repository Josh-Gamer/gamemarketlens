"""Historical risk admission must never fall back to a different catalog."""

from typing import cast
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    controlled_policy_catalog,
    model_capacity_catalog,
    password_recovery_catalog,
    security_contract,
)
from game_market_intel.storage.postgresql import (
    historical_risk_catalog as catalog,
)


@pytest.mark.parametrize("consumer", ["password", "product", "administration"])
def test_successor_dispatches_once_without_historical_fallback(
    monkeypatch: pytest.MonkeyPatch,
    consumer: str,
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    selected = Mock()
    monkeypatch.setattr(catalog, "admit_historical_risk_catalog", selected)
    monkeypatch.setattr(
        security_contract,
        "latest_security_profile",
        lambda _: catalog.CONTRACT,
        # The selected profile must be checked once, without old-profile fallback.
    )
    if consumer == "password":

        def call() -> None:
            password_recovery_catalog.admit_password_catalog(
                connection, revision=catalog.CONTRACT
            )
    elif consumer == "product":

        def call() -> None:
            actual = model_capacity_catalog.admit_product_job_catalog(connection)
            assert actual == catalog.CONTRACT
    else:

        def call() -> None:
            actual = controlled_policy_catalog.admit_administration_version(connection)
            assert actual == catalog.CONTRACT

    call()
    selected.assert_called_once_with(connection)
    selected.side_effect = ValueError("Changed historical catalog")
    with pytest.raises(ValueError, match="Changed historical catalog"):
        call()
    assert selected.call_count == 2


def test_exact_successor_digest_is_mandatory(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    projection = Mock(return_value={"synthetic": "reviewed"})
    digest = Mock(return_value=catalog.HISTORICAL_RISK_COMPACT_SHA256)
    monkeypatch.setattr(catalog, "historical_risk_snapshot", projection)
    monkeypatch.setattr(catalog, "catalog_fingerprint", digest)
    catalog.admit_historical_risk_catalog(connection)
    projection.assert_called_once_with(connection, compact=True)
    for changed in (
        "",
        "changed",
        model_capacity_catalog.MODEL_CAPACITY_COMPACT_SHA256,
    ):
        digest.return_value = changed
        with pytest.raises(ValueError, match="incompatible"):
            catalog.admit_historical_risk_catalog(connection)


def test_password_snapshot_uses_successor_projection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    projection = Mock(return_value={"synthetic": "audit ledger included"})
    monkeypatch.setattr(catalog, "historical_risk_snapshot", projection)
    actual = password_recovery_catalog.password_catalog_snapshot(
        connection, revision=catalog.CONTRACT
    )
    assert actual == projection.return_value
    projection.assert_called_once_with(connection)

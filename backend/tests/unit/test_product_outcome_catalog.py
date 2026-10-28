"""SC45 admission rejects predecessor/damaged catalogs without fee side effects."""

from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_freshness_catalog,
    controlled_policy_catalog,
    model_capacity_catalog,
    password_recovery_catalog,
    security_contract,
)
from game_market_intel.storage.postgresql import (
    product_outcome_catalog as catalog,
)

if TYPE_CHECKING:
    from test_news_product_catalog import connection_for, envelope
else:
    from tests.unit.test_news_product_catalog import (
        connection_for,
        envelope,
    )


@pytest.mark.parametrize("fault", ["changed", "missing_count", "overflow", "extra"])
def test_damaged_or_unfrozen_successor_catalog_is_rejected(fault: str) -> None:
    value = envelope()
    if fault == "missing_count":
        del value["snapshot"]["catalog"]["counts"]["functions"]
    elif fault == "overflow":
        value["snapshot"]["catalog"]["counts"]["functions"] = catalog.LIMITS.functions
    elif fault == "extra":
        value["snapshot"]["unexpected"] = True
    with pytest.raises(ValueError):
        catalog.admit_product_outcome_catalog(connection_for(value))


@pytest.mark.parametrize(
    "digest",
    [
        "",
        "0" * 64,
        administration_freshness_catalog.FRESHNESS_SHA256,
        administration_freshness_catalog.FRESHNESS_COMPACT_SHA256,
    ],
)
def test_predecessor_digest_cannot_admit_successor(
    monkeypatch: pytest.MonkeyPatch, digest: str
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    monkeypatch.setattr(catalog, "product_outcome_snapshot", Mock(return_value={}))
    monkeypatch.setattr(catalog, "catalog_fingerprint", lambda _: digest)
    with pytest.raises(ValueError, match="incompatible"):
        catalog.admit_product_outcome_catalog(connection)


@pytest.mark.parametrize("consumer", ["worker", "administration", "password"])
def test_consumers_require_fresh_exact_successor_admission(
    monkeypatch: pytest.MonkeyPatch, consumer: str
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    monkeypatch.setattr(
        security_contract, "latest_security_profile", lambda _: catalog.CONTRACT
    )
    monkeypatch.setattr(
        security_contract, "security_profile", lambda *_: catalog.CONTRACT
    )
    exact = Mock(side_effect=ValueError("Unapproved schema or ACL drift"))
    monkeypatch.setattr(catalog, "admit_product_outcome_catalog", exact)
    with pytest.raises(ValueError, match="Unapproved schema or ACL drift"):
        if consumer == "worker":
            model_capacity_catalog.admit_product_job_catalog(connection)
        elif consumer == "administration":
            controlled_policy_catalog.admit_administration_version(connection)
        else:
            password_recovery_catalog.admit_password_catalog(connection)
    exact.assert_called_once_with(connection)

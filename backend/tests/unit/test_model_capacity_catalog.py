"""SC40 support is explicit, frozen and separate from activation."""

from typing import cast
from unittest.mock import MagicMock, Mock

import pytest
from pydantic import ValidationError
from sqlalchemy.engine import Connection

from game_market_intel.administration_admission_state import RiskSnapshot
from game_market_intel.storage.postgresql import (
    model_capacity_catalog as catalog,
)
from game_market_intel.storage.postgresql import (
    security_contract,
)


@pytest.mark.parametrize(
    "profile", ["gml-security-v39-product-queue", catalog.CONTRACT]
)
def test_product_job_admits_only_its_exact_profile(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    monkeypatch.setattr(security_contract, "latest_security_profile", lambda _: profile)
    old = Mock()
    current = Mock()
    monkeypatch.setattr(catalog, "admit_product_queue_catalog", old)
    monkeypatch.setattr(catalog, "admit_model_capacity_catalog", current)
    assert catalog.admit_product_job_catalog(connection) == profile
    selected, other = (current, old) if profile == catalog.CONTRACT else (old, current)
    selected.assert_called_once_with(connection)
    other.assert_not_called()
    selected.side_effect = ValueError("Changed catalog")
    with pytest.raises(ValueError, match="Changed catalog"):
        catalog.admit_product_job_catalog(connection)
    assert selected.call_count == 2
    other.assert_not_called()


@pytest.mark.parametrize(
    "profile", ["gml-security-v38-semantic-validation", "r6mc0071", "unknown", ""]
)
def test_unknown_or_pre_queue_profile_cannot_use_worker(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    monkeypatch.setattr(security_contract, "latest_security_profile", lambda _: profile)
    old = Mock()
    current = Mock()
    monkeypatch.setattr(catalog, "admit_product_queue_catalog", old)
    monkeypatch.setattr(catalog, "admit_model_capacity_catalog", current)
    with pytest.raises(ValueError, match="incompatible"):
        catalog.admit_product_job_catalog(connection)
    old.assert_not_called()
    current.assert_not_called()


def test_successor_requires_frozen_digest_without_accepting_predecessor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = cast(Connection, MagicMock(spec=Connection))
    projection = Mock(return_value={"synthetic": "exact"})
    digest = Mock(return_value=catalog.MODEL_CAPACITY_COMPACT_SHA256)
    monkeypatch.setattr(catalog, "product_queue_snapshot", projection)
    monkeypatch.setattr(catalog, "catalog_fingerprint", digest)
    catalog.admit_model_capacity_catalog(connection)
    projection.assert_called_once_with(connection, compact=True)
    for value in [
        "",
        "changed",
        "7e25e4c1313c17170f4917d8a13d7f6951350b55e398c1d5b61fef798d2ed84b",
    ]:
        digest.return_value = value
        with pytest.raises(ValueError, match="incompatible"):
            catalog.admit_model_capacity_catalog(connection)


@pytest.mark.parametrize("active", [1, 2, 3, 4])
def test_management_can_observe_bounded_capacity_without_granting_it(
    active: int,
) -> None:
    value = RiskSnapshot(
        enabled=False,
        max_active=active,
        max_unresolved=4,
        max_held_units=10_000_000_000,
        recent_unresolved=1,
    )
    assert value.max_active == active and value.enabled is False
    assert value.max_held_units == 10_000_000_000 and value.recent_unresolved == 1


@pytest.mark.parametrize(("active", "unresolved"), [(0, 4), (5, 5), (True, 4), (4, 3)])
def test_management_rejects_out_of_range_or_inconsistent_capacity(
    active: object, unresolved: int
) -> None:
    with pytest.raises(ValidationError):
        RiskSnapshot.model_validate(
            dict(
                enabled=True,
                max_active=active,
                max_unresolved=unresolved,
                max_held_units=10_000_000_000,
                recent_unresolved=1,
            )
        )

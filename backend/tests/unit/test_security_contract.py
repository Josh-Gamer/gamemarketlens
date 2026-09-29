"""An independent marker selects a candidate; only the complete catalog admits it."""

from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql import password_recovery_catalog as recovery
from game_market_intel.storage.postgresql import security_contract as contract


@pytest.mark.parametrize("head", ["r6sc0028", "business0099", "another_future_head"])
def test_new_heads_require_marker_and_frozen_catalog(head: str) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.side_effect = [
        head,
        "SELECT 'gml-security-v1'::text",
    ]
    with (
        patch.object(recovery, "password_catalog_snapshot", return_value={"bad": True}),
        pytest.raises(ValueError, match="catalog is incompatible"),
    ):
        recovery.admit_password_catalog(connection)
    connection.execute.return_value.scalar_one.side_effect = [
        head,
        "SELECT 'gml-security-v1'::text",
    ]
    with (
        patch.object(recovery, "password_catalog_snapshot") as snapshot,
        patch.object(
            recovery,
            "catalog_fingerprint",
            return_value=contract.SECURITY_CATALOG_SHA256,
        ),
    ):
        recovery.admit_password_catalog(connection)
        snapshot.assert_called_once_with(
            connection, revision=contract.SECURITY_CONTRACT
        )


@pytest.mark.parametrize("marker", [False, None, 1, "true"])
def test_missing_or_malformed_marker_does_not_admit_unknown_head(
    marker: object,
) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.return_value = marker
    with pytest.raises(ValueError, match="unavailable"):
        contract.security_profile(connection, "next_business")


def test_legacy_profile_is_not_relabeled_as_independent() -> None:
    connection = MagicMock()
    assert contract.security_profile(connection, "r5na0027") == "r5na0027"
    connection.execute.assert_not_called()

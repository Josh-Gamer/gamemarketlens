"""Finite token-pacing catalog admission cannot turn a marker into authority."""

from typing import cast
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import password_recovery_catalog as recovery
from game_market_intel.storage.postgresql import (
    password_revalidation_catalog as catalog,
)


@pytest.mark.parametrize(
    "paced,account_errors,empty_read,typed_absence,revision",
    [
        (False, False, False, False, "r5pc0023"),
        (True, False, False, False, "r5pt0024"),
        (True, True, False, False, "r5ae0025"),
        (True, True, True, False, "r5ri0026"),
        (True, True, True, True, "r5na0027"),
    ],
)
def test_metadata_discriminator_still_requires_complete_catalog(
    paced: bool,
    account_errors: bool,
    empty_read: bool,
    typed_absence: bool,
    revision: str,
) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.side_effect = [
        paced,
        account_errors,
        empty_read,
        typed_absence,
        None,  # The legacy catalog has no independent contract marker body.
    ]
    assert catalog.capacity_catalog_revision(connection) == revision
    expected = {
        "r5pc0023": catalog.CAPACITY_CATALOG_SHA256,
        "r5pt0024": catalog.TOKEN_PACING_CATALOG_SHA256,
        "r5ae0025": catalog.ACCOUNT_ERRORS_CATALOG_SHA256,
        "r5ri0026": catalog.REVOCATION_READ_CATALOG_SHA256,
        "r5na0027": catalog.ABSENCE_CATALOG_SHA256,
    }[revision]
    with (
        patch.object(
            recovery, "password_catalog_snapshot", return_value={}
        ) as snapshot,
        patch.object(recovery, "catalog_fingerprint", return_value=expected),
    ):
        recovery.admit_password_catalog(connection, revision=revision)
    snapshot.assert_called_once_with(connection, revision=revision)
    for wrong in ("0" * 64, catalog.REVALIDATION_CATALOG_SHA256):
        with (
            patch.object(recovery, "password_catalog_snapshot", return_value={}),
            patch.object(recovery, "catalog_fingerprint", return_value=wrong),
            pytest.raises(ValueError, match="catalog is incompatible"),
        ):
            recovery.admit_password_catalog(connection, revision=revision)


@pytest.mark.parametrize("value", [None, 0, 1, "true", [], {}])
def test_non_boolean_metadata_is_closed(value: object) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.return_value = value
    with pytest.raises(ValueError, match="metadata unavailable"):
        catalog.capacity_catalog_revision(cast(Connection, connection))

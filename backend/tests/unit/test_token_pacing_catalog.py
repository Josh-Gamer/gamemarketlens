"""Finite token-pacing catalog admission cannot turn a marker into authority."""

from typing import cast
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import password_recovery_catalog as recovery
from game_market_intel.storage.postgresql import (
    password_revalidation_catalog as catalog,
)


@pytest.mark.parametrize("paced,revision", [(False, "r5pc0023"), (True, "r5pt0024")])
def test_metadata_discriminator_still_requires_complete_catalog(
    paced: bool, revision: str
) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.return_value = paced
    assert catalog.capacity_catalog_revision(connection) == revision
    expected = (
        catalog.TOKEN_PACING_CATALOG_SHA256
        if paced
        else catalog.CAPACITY_CATALOG_SHA256
    )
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

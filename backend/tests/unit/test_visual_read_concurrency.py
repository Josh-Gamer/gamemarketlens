"""Fail closed on an unknown predecessor or incompatible visual-read catalog."""

from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql import password_recovery_catalog as password
from game_market_intel.storage.postgresql import visual_read_catalog as catalog
from game_market_intel.storage.postgresql.native_visual_schema import visual_body
from game_market_intel.storage.postgresql.private_research_visual import CONFIGURE
from game_market_intel.storage.postgresql.report_language_catalog import (
    LANGUAGE_CATALOG_SHA256,
    LANGUAGE_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.visual_read_concurrency import (
    concurrent_visual_body,
)


@pytest.mark.parametrize("source", ["", CONFIGURE + CONFIGURE, "unknown definition"])
def test_unrecognized_predecessor_is_rejected_before_ddl(source: str) -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        concurrent_visual_body(source)


def test_reapplying_successor_is_rejected() -> None:
    result = concurrent_visual_body(visual_body(CONFIGURE))
    with pytest.raises(ValueError, match="ambiguous"):
        concurrent_visual_body(result)


@pytest.mark.parametrize(
    ("profile", "digest", "accepted"),
    [
        (
            catalog.VISUAL_READ_SECURITY_CONTRACT,
            catalog.VISUAL_READ_CATALOG_SHA256,
            True,
        ),
        (catalog.VISUAL_READ_SECURITY_CONTRACT, LANGUAGE_CATALOG_SHA256, False),
        (catalog.VISUAL_READ_SECURITY_CONTRACT, "f" * 64, False),
        (LANGUAGE_SECURITY_CONTRACT, catalog.VISUAL_READ_CATALOG_SHA256, False),
        (LANGUAGE_SECURITY_CONTRACT, LANGUAGE_CATALOG_SHA256, True),
    ],
)
def test_password_consumers_require_exact_successor_or_frozen_predecessor(
    profile: str, digest: str, accepted: bool
) -> None:
    connection = MagicMock()
    with (
        patch.object(password, "password_catalog_snapshot", return_value={}),
        patch.object(password, "catalog_fingerprint", return_value=digest),
    ):
        if accepted:
            password.admit_password_catalog(connection, revision=profile)
        else:
            with pytest.raises(ValueError, match="incompatible"):
                password.admit_password_catalog(connection, revision=profile)


@pytest.mark.parametrize("digest", [LANGUAGE_CATALOG_SHA256, "", "f" * 64])
def test_direct_successor_admission_rejects_stale_or_unknown_catalog(
    digest: str,
) -> None:
    with (
        patch.object(catalog, "language_catalog_snapshot", return_value={}),
        patch.object(catalog, "catalog_fingerprint", return_value=digest),
        pytest.raises(ValueError, match="incompatible"),
    ):
        catalog.admit_visual_read_catalog(MagicMock())

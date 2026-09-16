"""Finite revision profiles reject stale, mixed and unknown fingerprints."""

from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql import research_cost_catalog as catalog

OLD = "c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433"
COMPLETE = "9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d"
PARTIAL = "498f0da6fabe01373dad029b2128f8d94d5e275d45cbf0dac1f88d29984ed2fb"


@pytest.mark.parametrize(
    ("revision", "digest", "accepted"),
    [
        ("g18m0014", OLD, True),
        ("r4ad0015", COMPLETE, True),
        ("g18m0014", COMPLETE, False),
        ("r4ad0015", OLD, False),
        ("g18m0014", PARTIAL, False),
        ("r4ad0015", PARTIAL, False),
        ("g18m0014", "0" * 64, False),
        ("r4ad0015", "0" * 64, False),
    ],
)
def test_revision_requires_its_exact_complete_fingerprint(
    revision: str, digest: str, accepted: bool
) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.return_value = revision
    with (
        patch.object(catalog, "cost_catalog_snapshot") as snapshot,
        patch.object(catalog, "catalog_fingerprint", return_value=digest),
    ):
        if accepted:
            catalog.admit_cost_catalog(connection)
        else:
            with pytest.raises(ValueError, match="catalog is incompatible"):
                catalog.admit_cost_catalog(connection)
        snapshot.assert_called_once_with(connection)


@pytest.mark.parametrize("revision", [None, "", "r4ad0016", "g18m0014,r4ad0015"])
def test_unknown_or_mixed_revision_never_learns_a_catalog(revision: str | None) -> None:
    connection = MagicMock()
    connection.execute.return_value.scalar_one.return_value = revision
    with patch.object(catalog, "cost_catalog_snapshot") as snapshot:
        with pytest.raises(ValueError, match="revision is incompatible"):
            catalog.admit_cost_catalog(connection)
        snapshot.assert_not_called()

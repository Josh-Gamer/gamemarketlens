"""Legacy startup inventory never grants current image-resource admission."""

from typing import cast

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import visual_catalog as catalog


@pytest.mark.parametrize(
    ("digest", "inventory", "accepted"),
    [
        (catalog.VISUAL_CATALOG_SHA256, False, True),
        (catalog.VISUAL_CATALOG_SHA256, True, True),
        (catalog.LEGACY_VISUAL_CATALOG_SHA256, False, False),
        (catalog.LEGACY_VISUAL_CATALOG_SHA256, True, True),
        ("f" * 64, False, False),
        ("f" * 64, True, False),
    ],
)
def test_exact_catalog_boundary(
    monkeypatch: pytest.MonkeyPatch, digest: str, inventory: bool, accepted: bool
) -> None:
    monkeypatch.setattr(catalog, "visual_catalog_snapshot", lambda _: None)
    monkeypatch.setattr(catalog, "catalog_fingerprint", lambda _: digest)
    connection = cast(Connection, object())
    if accepted:
        catalog.admit_visual_catalog(connection, application_inventory=inventory)
    else:
        with pytest.raises(ValueError, match="Saved visual catalog unavailable"):
            catalog.admit_visual_catalog(connection, application_inventory=inventory)


def test_default_remains_current_catalog_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(catalog, "visual_catalog_snapshot", lambda _: None)
    monkeypatch.setattr(
        catalog, "catalog_fingerprint", lambda _: catalog.LEGACY_VISUAL_CATALOG_SHA256
    )
    with pytest.raises(ValueError, match="Saved visual catalog unavailable"):
        catalog.admit_visual_catalog(cast(Connection, object()))

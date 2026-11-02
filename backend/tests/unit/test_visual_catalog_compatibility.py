"""Legacy startup inventory never grants current image-resource admission."""

from unittest.mock import MagicMock, Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import visual_catalog as catalog


def connection_for(marker: str | None = None) -> MagicMock:
    connection = MagicMock(spec=Connection)
    connection.execute.return_value.scalar_one_or_none.return_value = marker
    return connection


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
    connection = connection_for()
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
        catalog.admit_visual_catalog(connection_for())


@pytest.mark.parametrize("inventory", [False, True])
@pytest.mark.parametrize(
    ("digest", "accepted"),
    [
        (catalog.ARTWORK_CATALOG_SHA256, True),
        (catalog.VISUAL_CATALOG_SHA256, False),
        (catalog.LEGACY_VISUAL_CATALOG_SHA256, False),
        ("f" * 64, False),
    ],
)
@pytest.mark.parametrize(
    "profile",
    [
        "gml-security-v42-durable-artwork",
        "gml-security-v43-news-product",
        "gml-security-v46-commercial-product",
    ],
)
def test_durable_marker_requires_exact_catalog_even_for_inventory(
    monkeypatch: pytest.MonkeyPatch,
    digest: str,
    accepted: bool,
    inventory: bool,
    profile: str,
) -> None:
    connection = connection_for(f" \nSELECT '{profile}'::text\n ")
    snapshot = object()
    connection.execute.return_value.scalar_one.return_value = snapshot
    fingerprint = Mock(return_value=digest)
    previous = Mock(side_effect=AssertionError("No durable-image legacy fallback"))
    monkeypatch.setattr(catalog, "catalog_fingerprint", fingerprint)
    monkeypatch.setattr(catalog, "visual_catalog_snapshot", previous)
    if accepted:
        catalog.admit_visual_catalog(
            connection, application_inventory=inventory, durable=True
        )
    else:
        with pytest.raises(ValueError, match="Saved visual catalog unavailable"):
            catalog.admit_visual_catalog(
                connection, application_inventory=inventory, durable=True
            )
    fingerprint.assert_called_once_with(snapshot)
    previous.assert_not_called()
    assert connection.execute.call_count == 2
    marker_query, snapshot_query = connection.execute.call_args_list
    assert "SELECT p.prosrc FROM pg_proc" in str(marker_query.args[0])
    assert snapshot_query.args[1] == {
        "tables": [catalog.VISUAL_TABLE],
        "functions": sorted(catalog.ARTWORK_FUNCTIONS),
    }


@pytest.mark.parametrize(
    "marker",
    [
        "SELECT 'gml-security-v41-historical-risk'::text",
        "SELECT 'gml-security-v43-durable-artwork'::text",
        "SELECT 'gml-security-v42-durable-artwork'::text || ''",
    ],
)
def test_other_markers_cannot_select_sc42_admission(
    monkeypatch: pytest.MonkeyPatch, marker: str
) -> None:
    connection = connection_for(marker)
    previous = Mock(return_value=object())
    monkeypatch.setattr(catalog, "visual_catalog_snapshot", previous)
    monkeypatch.setattr(
        catalog, "catalog_fingerprint", lambda _: catalog.ARTWORK_CATALOG_SHA256
    )
    with pytest.raises(ValueError, match="Saved visual catalog unavailable"):
        catalog.admit_visual_catalog(connection, application_inventory=True)
    previous.assert_called_once_with(connection)
    assert connection.execute.call_count == 1

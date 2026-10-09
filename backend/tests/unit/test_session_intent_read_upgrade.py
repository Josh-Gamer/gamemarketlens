"""Ended-read repair boundaries and strict catalog admission."""

from unittest.mock import Mock

import pytest

from game_market_intel.storage.postgresql import session_intent_read_catalog as catalog
from game_market_intel.storage.postgresql.session_intent_read_upgrade import (
    NEW_READ,
    OLD_READ,
    read_definition,
)


def test_only_optional_read_order_changes() -> None:
    before = "current owner/session/identity guards\n"
    after = "\ncancel/link/consume binding guards"
    original = before + OLD_READ + after
    assert read_definition(original) == before + NEW_READ + after


@pytest.mark.parametrize("definition", ["", OLD_READ + OLD_READ, NEW_READ])
def test_unexpected_or_already_repaired_definition_refused(definition: str) -> None:
    with pytest.raises(ValueError):
        read_definition(definition)


def test_fingerprint_drift_does_not_reach_visual_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    visual = Mock()
    monkeypatch.setattr(catalog, "source_schedule_snapshot", lambda _: {})
    monkeypatch.setattr(catalog, "catalog_fingerprint", lambda _: "wrong")
    monkeypatch.setattr(catalog, "admit", visual)
    with pytest.raises(ValueError, match="incompatible"):
        catalog.admit_session_intent_catalog(Mock())
    visual.assert_not_called()


def test_matching_fingerprint_still_checks_visual_permissions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    visual = Mock(side_effect=ValueError("visual permission drift"))
    monkeypatch.setattr(catalog, "source_schedule_snapshot", lambda _: {})
    monkeypatch.setattr(
        catalog, "catalog_fingerprint", lambda _: catalog.SESSION_INTENT_SHA256
    )
    monkeypatch.setattr(catalog, "admit", visual)
    with pytest.raises(ValueError, match="visual permission drift"):
        catalog.admit_session_intent_catalog(Mock())
    visual.assert_called_once()

"""Successor admission must never fall back after a failed exact gate."""

from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    official_web_wait_catalog as predecessor,
)
from game_market_intel.storage.postgresql import security_contract
from game_market_intel.storage.postgresql import wait_verification_catalog as successor


@pytest.mark.parametrize("profile", [predecessor.CONTRACT, successor.CONTRACT])
def test_supported_wait_version_uses_only_its_own_catalog(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    connection = Mock(spec=Connection)
    old, new = Mock(), Mock()
    monkeypatch.setattr(security_contract, "latest_security_profile", lambda _: profile)
    monkeypatch.setattr(predecessor, "admit_web_wait_catalog", old)
    monkeypatch.setattr(successor, "admit_wait_verification_catalog", new)
    successor.admit_supported_web_wait_catalog(connection)
    selected, excluded = (new, old) if profile == successor.CONTRACT else (old, new)
    selected.assert_called_once_with(connection)
    excluded.assert_not_called()


def test_bad_successor_catalog_does_not_fall_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = Mock()
    monkeypatch.setattr(
        security_contract, "latest_security_profile", lambda _: successor.CONTRACT
    )
    monkeypatch.setattr(predecessor, "admit_web_wait_catalog", old)
    monkeypatch.setattr(successor, "web_wait_snapshot", lambda *_a, **_k: {})
    with pytest.raises(ValueError, match="incompatible"):
        successor.admit_supported_web_wait_catalog(Mock(spec=Connection))
    old.assert_not_called()


def test_pre_wait_version_cannot_gain_wait_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        security_contract,
        "latest_security_profile",
        lambda _: "gml-security-v48-continuing-web",
    )
    with pytest.raises(ValueError, match="unavailable"):
        successor.admit_supported_web_wait_catalog(Mock(spec=Connection))

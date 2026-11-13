"""Successor admission must never fall back after a failed exact gate."""

from unittest.mock import Mock

import pytest
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    event_semantic_catalog as semantic,
)
from game_market_intel.storage.postgresql import (
    news_recovery_catalog as recovery,
)
from game_market_intel.storage.postgresql import (
    official_web_wait_catalog as predecessor,
)
from game_market_intel.storage.postgresql import security_contract
from game_market_intel.storage.postgresql import strategic_wait_catalog as strategic
from game_market_intel.storage.postgresql import wait_verification_catalog as successor


@pytest.mark.parametrize(
    "profile",
    [
        predecessor.CONTRACT,
        successor.CONTRACT,
        recovery.CONTRACT,
        strategic.CONTRACT,
        semantic.CONTRACT,
    ],
)
def test_supported_wait_version_uses_only_its_own_catalog(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    connection = Mock(spec=Connection)
    gates = {
        contract: Mock()
        for contract in (
            predecessor.CONTRACT,
            successor.CONTRACT,
            recovery.CONTRACT,
            strategic.CONTRACT,
            semantic.CONTRACT,
        )
    }
    monkeypatch.setattr(security_contract, "latest_security_profile", lambda _: profile)
    monkeypatch.setattr(
        predecessor, "admit_web_wait_catalog", gates[predecessor.CONTRACT]
    )
    monkeypatch.setattr(
        successor, "admit_wait_verification_catalog", gates[successor.CONTRACT]
    )
    monkeypatch.setattr(
        recovery, "admit_news_recovery_catalog", gates[recovery.CONTRACT]
    )
    monkeypatch.setattr(
        strategic, "admit_strategic_wait_catalog", gates[strategic.CONTRACT]
    )
    monkeypatch.setattr(
        semantic, "admit_event_semantic_catalog", gates[semantic.CONTRACT]
    )
    successor.admit_supported_web_wait_catalog(connection)
    for contract, gate in gates.items():
        if contract == profile:
            gate.assert_called_once_with(connection)
        else:
            gate.assert_not_called()


@pytest.mark.parametrize(
    "profile",
    [successor.CONTRACT, recovery.CONTRACT, strategic.CONTRACT, semantic.CONTRACT],
)
def test_bad_successor_catalog_does_not_fall_back(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    old = Mock()
    monkeypatch.setattr(security_contract, "latest_security_profile", lambda _: profile)
    monkeypatch.setattr(predecessor, "admit_web_wait_catalog", old)
    chosen = {
        successor.CONTRACT: successor,
        recovery.CONTRACT: recovery,
        strategic.CONTRACT: strategic,
        semantic.CONTRACT: semantic,
    }[profile]
    monkeypatch.setattr(chosen, "web_wait_snapshot", lambda *_a, **_k: {})
    previous = Mock()
    if profile in {recovery.CONTRACT, strategic.CONTRACT, semantic.CONTRACT}:
        monkeypatch.setattr(successor, "admit_wait_verification_catalog", previous)
    if profile in {strategic.CONTRACT, semantic.CONTRACT}:
        monkeypatch.setattr(recovery, "admit_news_recovery_catalog", previous)
    if profile == semantic.CONTRACT:
        monkeypatch.setattr(strategic, "admit_strategic_wait_catalog", previous)
    with pytest.raises(ValueError, match="incompatible"):
        successor.admit_supported_web_wait_catalog(Mock(spec=Connection))
    old.assert_not_called()
    previous.assert_not_called()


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

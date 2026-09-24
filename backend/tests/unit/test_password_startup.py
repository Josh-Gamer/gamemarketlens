"""Configured startup matrix; no database, provider or credential reads."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api import bff_application_resources as module
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_password_change_http import candidate
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_password_change_http import candidate


@pytest.mark.parametrize(
    "revision,active,configured,accept",
    [
        ("r4it0016", False, False, True),
        ("r4it0016", False, True, False),
        ("r5ps0017", False, False, True),
        ("r5ps0017", False, True, True),
        ("r5ps0017", True, False, False),
        ("r5ps0017", True, True, True),
    ],
)
def test_configured_lifespan_uses_database_policy_without_changing_static_contract(
    monkeypatch: pytest.MonkeyPatch,
    revision: str,
    active: bool,
    configured: bool,
    accept: bool,
) -> None:
    probe = ResourceProbe(monkeypatch)
    monkeypatch.setattr(module, "admit_application_database", lambda *_: revision)

    def policy(
        _engine: object,
        configuration: PasswordChangeConfiguration | None,
        *,
        issuance_policy: str,
    ) -> bool:
        assert issuance_policy == "r5-fresh-auth-300-v1"
        if active and configuration is None:
            raise ValueError("Active configuration required.")
        return active

    monkeypatch.setattr(module, "require_policy_configuration", policy)
    monkeypatch.setattr(module, "admit_password_receiver", lambda _: None)
    app = create_protected_app(
        candidate() if configured else synthetic_configuration(),
        factories=probe.factories(),
    )
    if accept:
        with TestClient(app, base_url="https://reports.example.invalid") as client:
            assert client.get("/api/v1/session").status_code in {200, 400, 401, 403}
        assert len(probe.engines) == (4 if configured else 3)
    else:
        with pytest.raises(RuntimeError, match="resource lifecycle failed"):
            with TestClient(app):
                raise AssertionError("Invalid startup matrix was accepted.")
    assert all(
        probe.events.count("close:db" + str(index)) == 1
        for index in range(len(probe.engines))
    )

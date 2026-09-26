"""An explicit empty intent read is successful; security refusals stay refusals."""

from dataclasses import replace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

if TYPE_CHECKING:
    import test_bff_session_api as sessions
else:
    from tests.integration import test_bff_session_api as sessions

from game_market_intel.api.bff_session_http import _intent_response
from game_market_intel.api.bff_session_runtime import BffSessionRuntime
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
    RevocationIntentResult,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.research_session_gateway import (
    revocation_intent_command,
)


def test_empty_gateway_result_is_read_only_and_has_no_pending_action() -> None:
    session = MagicMock()
    session.execute.return_value.scalar_one.return_value = {"outcome": "empty"}
    command = RevocationIntentCommand("read", uuid4(), uuid4(), b"s" * 32)
    result = revocation_intent_command(cast(Session, session), command)
    assert result == RevocationIntentResult("empty")
    assert result.pending is None and result.cookie_disposition == "retain_cookie"
    for action in ("create", "cancel", "link", "consume"):
        with pytest.raises(PersistenceValidationError):
            revocation_intent_command(
                cast(Session, session),
                replace(
                    command,
                    action=action,
                    intent_id=uuid4(),
                    purpose="revoke_all",
                ),
            )
    session.commit.assert_not_called()


def test_explicit_empty_response_is_200_without_cookie_mutation() -> None:
    response = _intent_response(RevocationIntentResult("empty"))
    assert response.status_code == 200
    assert b'"outcome":"empty","intent":null' in bytes(response.body)
    assert "set-cookie" not in response.headers


def test_forbidden_is_not_reclassified_as_empty() -> None:
    response = _intent_response(RevocationIntentResult("forbidden"))
    assert response.status_code == 403 and b'"forbidden"' in bytes(response.body)
    response = _intent_response(
        RevocationIntentResult(
            "authentication_required", cookie_disposition="clear_cookie"
        )
    )
    assert response.status_code == 401
    assert "set-cookie" in response.headers


@pytest.mark.parametrize(
    "failure", [None, "csrf_missing", "csrf_wrong", "origin", "session"]
)
def test_automatic_read_preserves_real_http_and_mutation_guards(
    monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    original = sessions._Memory.runtime
    commands: list[RevocationIntentCommand] = []

    def runtime(memory: sessions._Memory) -> BffSessionRuntime:
        result = original(memory)
        object.__setattr__(result, "research_session_v2", True)
        result.revocation_intents._enabled = True
        return result

    def read(
        gateway: object, command: RevocationIntentCommand
    ) -> RevocationIntentResult:
        commands.append(command)
        return RevocationIntentResult("empty")

    monkeypatch.setattr(sessions._Memory, "runtime", runtime)
    monkeypatch.setattr(sessions._Uow, "session_revocation_intent", read, raising=False)
    memory = sessions._Memory()
    token = memory.seed(sessions.OWNER_A, 42)
    with TestClient(memory.app(), base_url=sessions.ORIGIN) as client:
        csrf = sessions._csrf(client, token)
        headers = sessions._headers(token, csrf)
        if failure == "csrf_missing":
            del headers["X-GMI-CSRF"]
        elif failure == "csrf_wrong":
            headers["X-GMI-CSRF"] = "c1.invalid." + "x" * 43
        elif failure == "origin":
            headers["Origin"] = "https://foreign.example.invalid"
        elif failure == "session":
            headers["Cookie"] = sessions.COOKIE + "=s1.invalid." + "x" * 43
        response = client.post(
            "/api/v1/sessions/revocation-intent",
            headers=headers,
            json={"action": "read"},
        )
    if failure is None:
        assert response.status_code == 200
        assert response.json()["data"] == {"outcome": "empty", "intent": None}
        assert len(commands) == 1 and commands[0].action == "read"
    else:
        assert response.status_code == (401 if failure == "session" else 403)
        assert commands == []
    assert all(row.projection.revoked_at is None for row in memory.rows.values())

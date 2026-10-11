"""HTTP-facing administrator identity checks; provider/native SQL tests are separate."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.administration_access import AdministrationAccessState
from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
    BffAdministrationIdentity,
)
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
    PostgresqlAdministration,
)

if TYPE_CHECKING:
    from test_administration_reauthentication import HANDOFF, NOW
    from test_bff_session_runtime import ORIGIN, empty_runtime
    from test_postgresql_administration import PROOF, REQUEST, fixture
else:
    from tests.unit.test_administration_reauthentication import HANDOFF, NOW
    from tests.unit.test_bff_session_runtime import ORIGIN, empty_runtime
    from tests.unit.test_postgresql_administration import PROOF, REQUEST, fixture

CONTEXT = SafeAuthenticatedSessionContext(
    PROOF.owner,
    "operator_admin",
    PROOF.session,
    NOW - timedelta(minutes=2),
    NOW - timedelta(minutes=1),
    NOW + timedelta(hours=1),
    NOW + timedelta(hours=4),
    b"x" * 32,
)
METADATA = SessionMutationRequestMetadata(
    "POST",
    ORIGIN,
    None,
    "same-origin",
    "application/json",
    "synthetic-csrf",
    "synthetic-cookie",
    REQUEST,
)


def subject(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[BffAdministrationIdentity, Mock, Mock, Mock]:
    runtime = empty_runtime([])
    store, _, _ = fixture()
    resolve = Mock(
        return_value=CurrentSessionResolution("authenticated", "retain_cookie", CONTEXT)
    )
    authorize = Mock(
        return_value=SessionMutationAuthorizationResult(
            "authorized", "retain_cookie", CONTEXT
        )
    )
    access = Mock(
        return_value=AdministrationAccessState(
            capabilities=("observe",), reauthenticated=False
        )
    )
    monkeypatch.setattr(CurrentSessionService, "resolve", resolve)
    monkeypatch.setattr(SessionMutationGuard, "authorize", authorize)
    monkeypatch.setattr(PostgresqlAdministration, "read_access", access)
    return BffAdministrationIdentity(runtime, store), resolve, authorize, access


def test_menu_read_is_passive_owner_bound_and_does_not_need_mfa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, resolve, _, access = subject(monkeypatch)
    owners: list[BusinessSessionAuthorization] = []

    def capture_access(_: UUID) -> AdministrationAccessState:
        authorization = current_authorization()
        assert authorization is not None
        owners.append(authorization)
        return AdministrationAccessState(
            capabilities=("observe",), reauthenticated=False
        )

    access.side_effect = capture_access
    with authorization_scope(PROOF):
        result = service.read_access("synthetic-cookie", REQUEST)
        assert current_authorization() == PROOF
    assert not result.reauthenticated and owners[0].owner == CONTEXT.user_id
    assert owners[0].deadline == CONTEXT.absolute_expires_at
    resolve.assert_called_once_with(
        "synthetic-cookie", correlation_id=REQUEST, business_activity=False
    )
    assert current_authorization() is None


@pytest.mark.parametrize(
    "change",
    [
        {"user_role": "user"},
        {"credential_digest": None},
    ],
)
def test_valid_user_or_missing_server_proof_cannot_reach_operator_store(
    monkeypatch: pytest.MonkeyPatch,
    change: dict[str, Any],
) -> None:
    service, resolve, _, access = subject(monkeypatch)
    resolve.return_value = CurrentSessionResolution(
        "authenticated", "retain_cookie", replace(CONTEXT, **change)
    )
    with authorization_scope(PROOF), pytest.raises(AdministrationRequestDenied):
        service.read_access("synthetic-cookie", REQUEST)
    access.assert_not_called()


@pytest.mark.parametrize(
    "outcome,disposition,code,clear",
    [
        ("anonymous", "no_cookie_action", "authentication_required", False),
        ("invalid_session", "clear_cookie", "authentication_required", True),
        ("account_unavailable", "clear_cookie", "authentication_required", True),
        ("deletion_pending", "clear_cookie", "authentication_required", True),
        ("service_unavailable", "retain_cookie", "service_unavailable", False),
    ],
)
def test_session_failure_preserves_its_exact_clear_cookie_semantics(
    monkeypatch: pytest.MonkeyPatch,
    outcome: Any,
    disposition: Any,
    code: str,
    clear: bool,
) -> None:
    service, resolve, _, access = subject(monkeypatch)
    resolve.return_value = CurrentSessionResolution(outcome, disposition, None)
    with pytest.raises(AdministrationRequestDenied) as caught:
        service.read_access("synthetic-cookie", REQUEST)
    assert (caught.value.code, caught.value.clear_session) == (code, clear)
    access.assert_not_called()


def test_reauthentication_preparation_requires_csrf_and_rechecks_live_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, authorize, access = subject(monkeypatch)
    proof = service.prepare(METADATA)
    assert proof.owner == CONTEXT.user_id and proof.session == CONTEXT.session_id
    authorize.assert_called_once_with(METADATA, business_activity=False)
    access.assert_called_once_with(REQUEST)
    assert current_authorization() is None
    authorize.return_value = SessionMutationAuthorizationResult(
        "rejected", "retain_cookie", None
    )
    access.reset_mock()
    with pytest.raises(AdministrationRequestDenied) as caught:
        service.prepare(METADATA)
    assert caught.value.code == "access_denied" and not caught.value.clear_session
    access.assert_not_called()


def test_grant_refusal_does_not_replace_login_with_global_session_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, access = subject(monkeypatch)
    access.side_effect = AdministrationAccessDenied()
    with pytest.raises(AdministrationAccessDenied):
        service.prepare(METADATA)
    assert current_authorization() is None


def test_begin_and_callback_use_different_verified_sessions_and_restore_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, resolve, _, _ = subject(monkeypatch)
    proof = service.prepare(METADATA)
    seen = []
    begin = Mock(side_effect=lambda *_: seen.append(current_authorization()))
    complete = Mock(side_effect=lambda *_: seen.append(current_authorization()))
    monkeypatch.setattr(PostgresqlAdministration, "begin_challenge", begin)
    monkeypatch.setattr(PostgresqlAdministration, "complete_challenge", complete)
    resolve.return_value = CurrentSessionResolution(
        "authenticated", "retain_cookie", replace(CONTEXT, session_id=UUID(int=701))
    )
    with authorization_scope(PROOF):
        service.begin(proof, HANDOFF.authorization_attempt_id, UUID(int=702))
        service.complete("new-internal-cookie", HANDOFF, UUID(int=703))
        assert current_authorization() == PROOF
    assert seen[0] is not None and seen[0].session == CONTEXT.session_id
    assert seen[1] is not None and seen[1].session == UUID(int=701)
    complete.assert_called_once_with(HANDOFF, UUID(int=703))
    resolve.assert_called_once_with(
        "new-internal-cookie", correlation_id=UUID(int=703), business_activity=False
    )

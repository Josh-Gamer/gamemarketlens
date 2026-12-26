"""The controlled supervisor cannot nest the password gateway's event loop."""

import asyncio
from collections.abc import Callable
from threading import Thread, current_thread
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_study_host import Host, study_revalidation
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_scope import (
    check_deadline,
    execution_budget,
    protected_session,
)
from game_market_intel.services.experiment_control import Command
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

if TYPE_CHECKING:
    from test_password_revalidation_capacity import CONFIG, URL
else:
    from tests.unit.test_password_revalidation_capacity import CONFIG, URL


def invoke(action: str, step: Callable[[], None]) -> None:
    host = Mock(spec=Host)
    # Use real defaults so Mock cannot invent a continuation or blind panel.
    host.continuation = Host.continuation
    host.panel = Host.panel
    host.config = Mock(repair=None)
    host.control = Mock()
    host.resources = Mock()

    def execute(*args: object, **kwargs: object) -> str:
        step()
        return "recorded"

    host.control.execute.side_effect = execute
    fields = {} if action == "read" else {"ticket": uuid4(), "expected": "c" * 64}
    command = Command.model_validate(
        dict(
            experiment="controlled-pair-v1",
            action=action,
            registration="a" * 64,
            **fields,
        )
    )
    try:
        result = Host.handle(host, command, uuid4(), uuid4(), Mock(), lambda: False)
    finally:
        host.control.execute.assert_called_once()
        host.control.enroll.assert_not_called()
        host.control.linked.assert_not_called()
    assert result == {"status": "recorded"}


@pytest.mark.parametrize("action", ["advance", "inventory"])
def test_joined_checks_keep_each_session_and_deadline(
    action: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = PasswordRevalidationGateway(URL, CONFIG, Mock())
    claim = AsyncMock(return_value={"outcome": "fresh"})
    monkeypatch.setattr(gateway, "_claim", claim)
    threads: list[Thread] = []

    def observe(owner: UUID) -> None:
        threads.append(current_thread())
        gateway.ensure(owner)

    check = study_revalidation(observe)
    owner = uuid4()

    async def supervised() -> None:
        for i in (1, 2):
            session, digest = uuid4(), bytes([i]) * 32
            with protected_session(owner, session, digest), execution_budget(2):
                limit = check_deadline(20)
                if i == 1:
                    check(owner)
                else:
                    await InlineResearchReportExecutor().run(lambda: check(owner))
                assert claim.await_count == i
                args, deadline = claim.await_args_list[-1].args
                assert args[0] == owner and args[3:] == (session, digest)
                assert deadline == limit

    invoke(action, lambda: asyncio.run(supervised()))
    assert threads[0] is threads[1] and threads[0] is not current_thread()
    assert not threads[0].is_alive()
    invoke("read", lambda: check(owner))
    invoke(action, lambda: check(owner))
    check(owner)
    assert threads[2:] == [current_thread()] * 3
    assert claim.await_count == 5


@pytest.mark.parametrize("reason", ["foreign", "expired", "revoked"])
def test_no_retry_or_progress_after_denial(
    reason: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = PasswordRevalidationGateway(URL, CONFIG, Mock())
    claim = AsyncMock(return_value={"outcome": "invalid_session"})
    monkeypatch.setattr(gateway, "_claim", claim)
    check = study_revalidation(gateway.ensure)
    owner = uuid4()

    async def supervised() -> None:
        with protected_session(owner, uuid4(), b"x" * 32):
            with execution_budget(0 if reason == "expired" else 2):
                check(uuid4() if reason == "foreign" else owner)
        pytest.fail("continued after refusal")

    error = (
        PasswordRevalidationUnavailable
        if reason == "expired"
        else SessionAuthorizationRequired
    )
    with pytest.raises(error):
        invoke("advance", lambda: asyncio.run(supervised()))
    assert claim.await_count == (1 if reason == "revoked" else 0)
    with pytest.raises(SessionAuthorizationRequired):
        check(owner)
    assert claim.await_count == (2 if reason == "revoked" else 1)

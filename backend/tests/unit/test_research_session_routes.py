"""Actual route activity classification and sensitive transaction failure seams."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.current_session import CurrentSessionService
from game_market_intel.authentication.mutation_guard import SessionMutationGuard
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
    RevocationIntentResult,
)

if TYPE_CHECKING:
    import test_bff_direct_research_api as direct
    import test_bff_report_history_api as history
    import test_session_revocation as revocation
    from test_bff_auth_api import ProtocolTransport
    from test_bff_auth_api import key as key
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
else:
    from tests.integration import test_bff_direct_research_api as direct
    from tests.integration import test_bff_report_history_api as history
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_auth_api import key as key
    from tests.unit import test_session_revocation as revocation
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )


def test_actual_history_original_and_passive_capacity_entry_classification(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = CurrentSessionService.resolve
    activities: list[bool] = []

    def tracked(self: CurrentSessionService, *args: Any, **kwargs: Any) -> Any:
        activities.append(kwargs.get("business_activity", False))
        return original(self, *args, **kwargs)

    async def run() -> None:
        memory = history.ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with history.report_client(memory, provider) as client:
            owner, _ = await history.signed_in(client, provider)
            memory.add(owner)
            monkeypatch.setattr(CurrentSessionService, "resolve", tracked)
            for suffix, expected in (
                ("?view=capacity", False),
                ("", True),
                ("/" + history.REPORT, True),
                ("/" + history.REPORT + "/artifacts/json", True),
                ("/" + history.REPORT + "/artifacts/markdown", True),
            ):
                activities.clear()
                result = await client.get(
                    history.BASE + suffix, headers=history.SAME_ORIGIN
                )
                assert result.status_code == 200
                assert activities == [expected]
            activities.clear()
            response = await client.get(
                history.BASE + "?user_initiated=true", headers=history.SAME_ORIGIN
            )
            assert response.status_code == 400 and activities == []

    asyncio.run(run())


def test_actual_search_generate_and_internal_completion_classification(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = SessionMutationGuard.authorize
    activities: list[bool] = []

    def tracked(self: SessionMutationGuard, *args: Any, **kwargs: Any) -> Any:
        activities.append(kwargs.get("business_activity", False))
        return original(self, *args, **kwargs)

    async def run() -> None:
        memory = direct.DirectMemory()
        sources, model = SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct.direct_client(memory, provider, sources, model) as client:
            _, csrf = await history.signed_in(client, provider)
            headers = {**history.SAME_ORIGIN, "X-GMI-CSRF": csrf}
            monkeypatch.setattr(SessionMutationGuard, "authorize", tracked)
            for operation, payload in (
                ("search", {"game_name": "Synthetic Quest"}),
                ("igdb", selected_request("igdb")),
            ):
                activities.clear()
                response = await client.post(
                    direct.PATHS[operation], headers=headers, json=payload
                )
                assert response.status_code == 200
                assert activities[0] is True
                assert activities[1:] and not any(activities[1:])

    asyncio.run(run())


@pytest.mark.parametrize("operation", ["other", "all"])
@pytest.mark.parametrize("stage", ["consume", "mutation", "commit", "close"])
def test_sensitive_intent_and_mutation_share_one_failure_boundary_without_retry(
    monkeypatch: pytest.MonkeyPatch, operation: str, stage: str
) -> None:
    results = list(revocation._successes())
    if stage == "mutation":
        results[1 if operation == "other" else 2] = RuntimeError("synthetic")
    options: dict[str, BaseException] = {}
    if stage in {"commit", "close"}:
        options["commit_error" if stage == "commit" else "exit_error"] = RuntimeError(
            "synthetic"
        )
    service, ledger, _, unit, factory, _ = revocation._configured(
        monkeypatch,
        material=revocation._authorized_material(),
        results=(results[0], results[1], results[2]),
        uow_options=options,
    )
    service._requires_intent = True
    intent_id = uuid4()

    def consume(
        self: revocation._Gateway, command: RevocationIntentCommand
    ) -> RevocationIntentResult:
        ledger.append("consume")
        assert command.intent_id == intent_id
        assert command.action == "consume"
        assert command.purpose == "revoke_" + operation
        assert command.target_session_id == (
            revocation._TARGET_ID if operation == "other" else None
        )
        if stage == "consume":
            raise RuntimeError("synthetic")
        return RevocationIntentResult("consumed")

    monkeypatch.setattr(
        revocation._Gateway, "session_revocation_intent", consume, raising=False
    )
    result = (
        service.revoke_other_session(
            revocation._request(),
            target_session_id=revocation._TARGET_ID,
            intent_id=intent_id,
        )
        if operation == "other"
        else service.revoke_all_sessions(revocation._request(), intent_id=intent_id)
    )
    assert result.outcome == (
        "reauthentication_required"
        if operation == "all" and stage in {"commit", "close"}
        else "service_unavailable"
    )
    assert factory.calls == 1 and ledger.count("consume") == 1
    assert ledger.count("revoke_" + operation) == int(stage != "consume")
    assert ledger.count("commit") == int(stage in {"commit", "close"})
    assert unit.terminal == (
        "commit"
        if stage == "close"
        else "commit_attempted"
        if stage == "commit"
        else "implicit_rollback"
    )

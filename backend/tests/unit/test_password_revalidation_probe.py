"""The fresh path cannot create requests, extend clocks or bypass a failed check."""

import asyncio
from time import monotonic
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
    PasswordRevalidationUnavailable,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.password_revalidation_probe import (
    BOUNDARY,
    handoff_claim_source,
    probe_source,
)


def gateway(*, enabled: bool = True) -> PasswordRevalidationGateway:
    return PasswordRevalidationGateway(
        SecretStr(
            "postgresql+psycopg://checker:synthetic@127.0.0.1/task?sslmode=disable"
        ),
        ManagementConfiguration(
            "https://synthetic.us.auth0.com/",
            "SyntheticDatabase",
            "synthetic-probe",
            SecretStr("synthetic-secret"),
        ),
        MagicMock(),
        shared_probe=enabled,
    )


@pytest.mark.parametrize(
    "outcome", ["fresh", "disabled", "invalid_session", "unavailable"]
)
def test_probe_decision_never_calls_the_mutating_claim(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    check = gateway()
    command = AsyncMock(return_value={"outcome": outcome})
    monkeypatch.setattr(check, "_command", command)
    values = (uuid4(), uuid4(), "client", uuid4(), b"a" * 32)
    result = asyncio.run(check._claim(values, monotonic() + 10))
    assert result == {"outcome": outcome}
    command.assert_awaited_once_with(
        "SELECT gmi.check_password_revalidation(%s,%s,%s,%s,%s)", values
    )


def test_only_explicit_claim_required_uses_original_request_and_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check = gateway()
    command = AsyncMock(
        side_effect=[{"outcome": "claim_required"}, {"outcome": "fresh"}]
    )
    monkeypatch.setattr(check, "_command", command)
    values = (uuid4(), uuid4(), "client", uuid4(), b"a" * 32)
    assert asyncio.run(check._claim(values, monotonic() + 10)) == {"outcome": "fresh"}
    assert [call.args for call in command.await_args_list] == [
        ("SELECT gmi.check_password_revalidation(%s,%s,%s,%s,%s)", values),
        ("SELECT gmi.claim_password_revalidation(%s,%s,%s,%s,%s)", values),
    ]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        {"outcome": []},
        {"outcome": "claimed"},
        {"outcome": "fresh", "extra": 1},
    ],
)
def test_malformed_probe_has_no_fallback(
    monkeypatch: pytest.MonkeyPatch, bad: object
) -> None:
    check = gateway()
    command = AsyncMock(return_value=bad)
    monkeypatch.setattr(check, "_command", command)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(check._claim((), monotonic() + 10))
    assert command.await_count == 1


def test_probe_transport_failure_is_not_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check = gateway()
    command = AsyncMock(side_effect=PasswordRevalidationUnavailable)
    monkeypatch.setattr(check, "_command", command)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(check._claim((), monotonic() + 10))
    assert command.await_count == 1


def test_expired_budget_does_not_start_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    check = gateway()
    command = AsyncMock()
    monkeypatch.setattr(check, "_command", command)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(check._claim((), monotonic() - 1))
    command.assert_not_awaited()


def test_probe_cannot_extend_budget_before_mutating_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check = gateway()
    clock = iter([0.0, 11.0])
    monkeypatch.setattr(
        "game_market_intel.storage.postgresql.password_revalidation_gateway.monotonic",
        lambda: next(clock),
    )
    command = AsyncMock(return_value={"outcome": "claim_required"})
    monkeypatch.setattr(check, "_command", command)
    with pytest.raises(PasswordRevalidationUnavailable):
        asyncio.run(check._claim((), 10.0))
    assert command.await_count == 1


def test_predecessor_keeps_its_original_interface(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check = gateway(enabled=False)
    command = AsyncMock(return_value={"outcome": "fresh"})
    monkeypatch.setattr(check, "_command", command)
    assert asyncio.run(check._claim((), monotonic() + 10)) == {"outcome": "fresh"}
    command.assert_awaited_once_with(
        "SELECT gmi.claim_password_revalidation(%s,%s,%s,%s,%s)", ()
    )


def test_probe_retains_every_predecessor_guard_and_drops_write_tail() -> None:
    prefix = (
        "BEGIN\n    PERFORM principal_guard();\n"
        "    -- Serialize short admission decisions; no lock crosses supplier I/O.\n"
        "    PERFORM pg_advisory_xact_lock(18417,22);\n"
        "    PERFORM identity_session_policy_absence_and_expiry_guards();\n"
    )
    result = probe_source(prefix + BOUNDARY + "\nINSERT INTO requests;\nEND ")
    assert (
        result
        == prefix.replace(
            "-- Serialize short admission decisions; no lock crosses supplier I/O.",
            "-- Fresh observations share the mutex; writers still exclude this probe.",
        ).replace(
            "pg_advisory_xact_lock(18417,22)", "pg_advisory_xact_lock_shared(18417,22)"
        )
        + "    RETURN jsonb_build_object('outcome','claim_required');\nEND "
    )


def test_handoff_refresh_does_not_extend_ttl_or_reconcile_unknown_twice() -> None:
    fresh = (
        "WHERE o.external_identity_id=i.external_identity_id "
        "AND o.valid_until>checked\n"
        "            AND r.confirmed_at IS NOT NULL"
    )
    reconcile = "AND o.valid_until>checked AND r.confirmed_at IS NULL"
    ttl = "stamp+interval '600 seconds'"
    source = fresh + "\n" + BOUNDARY + "\n" + reconcile + "\n" + ttl
    changed = handoff_claim_source(source)
    assert "o.valid_until>checked+interval '10 seconds'" in changed
    assert changed.split(BOUNDARY)[1] == source.split(BOUNDARY)[1]
    assert reconcile in changed and ttl in changed
    with pytest.raises(ValueError):
        handoff_claim_source(changed)
    with pytest.raises(ValueError):
        handoff_claim_source(source + "\n" + fresh)


@pytest.mark.parametrize("source", ["changed predecessor", BOUNDARY + BOUNDARY])
def test_ambiguous_predecessor_stops_install(source: str) -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        probe_source(source)

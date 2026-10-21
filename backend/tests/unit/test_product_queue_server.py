"""Fictional renewal input must not bypass password safety or access the network."""

import asyncio
from time import monotonic
from typing import Literal

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.password_revalidation import (
    AbsentPasswordObservation,
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordObservation,
    PasswordRevalidationUnavailable,
)
from tools.verification.product_queue_events import event_records
from tools.verification.product_queue_password_transport import password_transport

MANAGEMENT = ManagementConfiguration(
    issuer="https://synthetic-r5.us.auth0.com/",
    connection="synthetic_connection",
    client_id="synthetic_queue_client",
    client_secret=SecretStr("synthetic-queue-password-secret"),
)


def test_fixture_event_reader_preserves_adjacent_records_and_rejects_damage() -> None:
    content = (
        "INFO: ordinary server log\n"
        '{"event":"model_boundary","stage":"DraftReview"}'
        '{"event":"renewal_unavailable","category":"PersistenceUnavailableError"}\n'
        '{"event":"renewal_finished","accepted":true}\n'
    )
    assert [row["event"] for row in event_records(content)] == [
        "model_boundary",
        "renewal_unavailable",
        "renewal_finished",
    ]
    for broken in (
        '{"event":"renewal_finished"',
        '{"event":"renewal_finished"}truncated',
        '{"event":"renewal_finished"}{"unexpected":true}',
    ):
        with pytest.raises(ValueError):
            event_records(broken)


RESET = "2026-01-01T00:00:00Z"
SUBJECT = "auth0|independent-931"


@pytest.mark.parametrize("kind", ["present", "absent"])
def test_fixture_password_renewal_uses_real_client_and_frozen_input(kind: str) -> None:
    async def run() -> None:
        profiles = [[SUBJECT, kind, RESET]]
        transport = password_transport(profiles, MANAGEMENT)
        profiles[0][2] = "2099-01-01T00:00:00Z"
        client = ManagementPasswordClient(MANAGEMENT, transport=transport)
        permitted: list[str] = []

        async def permit(stage: Literal["token", "user"]) -> None:
            permitted.append(stage)

        try:
            result = await client.observe(
                SUBJECT, deadline=monotonic() + 5, permit=permit
            )
            assert permitted == ["token", "user"]
            if kind == "present":
                assert (
                    isinstance(result, PasswordObservation)
                    and result.reset_text == RESET
                )
            else:
                assert isinstance(result, AbsentPasswordObservation)
            with pytest.raises(PasswordRevalidationUnavailable):
                await client.observe(
                    "auth0|unknown", deadline=monotonic() + 5, permit=permit
                )
        finally:
            client.close()

    asyncio.run(run())


def test_fixture_rejects_duplicate_or_nonfictional_password_inputs() -> None:
    with pytest.raises(AssertionError):
        password_transport(
            [[SUBJECT, "present", RESET], [SUBJECT, "absent", None]], MANAGEMENT
        )
    with pytest.raises(AssertionError):
        password_transport([["auth0|unrelated", "present", RESET]], MANAGEMENT)
    with pytest.raises(AssertionError):
        password_transport([[SUBJECT, "present", None]], MANAGEMENT)
    with httpx.Client(
        transport=password_transport([[SUBJECT, "present", RESET]], MANAGEMENT)
    ) as client:
        with pytest.raises(AssertionError):
            client.get("https://other.example.invalid/api/v2/users/" + SUBJECT)

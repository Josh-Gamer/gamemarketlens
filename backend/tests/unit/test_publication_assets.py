"""Actual HTTP adapter success, isolation, explicit scope and closed failures."""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest

from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import NOW


def test_elapsed_shared_preparation_deadline_does_not_read_keys() -> None:
    scenario = VisualScenario()
    provider = scenario.provider("a" * 64, UUID(int=1))
    key_reads: list[bool] = []

    def credentials() -> tuple[str, str]:
        key_reads.append(True)
        return "synthetic-client", "synthetic-secret"

    provider.credentials = credentials
    result = provider.prepare(
        14593,
        "a" * 64,
        threading.Event(),
        owner_user_id=UUID(int=1),
        preparation_deadline=0,
    )
    assert not result.images and not scenario.calls and not key_reads


def test_three_roles_actual_transport_and_one_use() -> None:
    scenario = VisualScenario()
    provider = scenario.provider("a" * 64, UUID(int=1))
    bundle = provider.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert tuple(image.provenance.kind for image in bundle.images) == (
        "artwork",
        "cover",
        "screenshot",
    )
    assert scenario.calls == [
        "token",
        "validate",
        "metadata",
        "cdn",
        "cdn",
        "cdn",
        "revoke",
    ]
    assert len({image.provenance.safe_sha256 for image in bundle.images}) == 3
    again = provider.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert not again.images and "consumed" in again.status
    assert len(scenario.calls) == 7


@pytest.mark.parametrize(
    "failure", ["404", "timeout", "redirect", "html", "oversize", "compressed"]
)
def test_first_failed_resource_stops_without_retry_or_fallback(failure: str) -> None:
    scenario = VisualScenario(failure)
    provider = scenario.provider("a" * 64, UUID(int=1))
    bundle = provider.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert not bundle.images and "No retry" in bundle.status
    assert scenario.calls == ["token", "validate", "metadata", "cdn", "revoke"]


@pytest.mark.parametrize(
    "mismatch", ["owner", "game", "hash", "expired", "distribution", "cancelled"]
)
def test_no_credentials_or_client_before_current_exact_admission(mismatch: str) -> None:
    scenario = VisualScenario()
    provider = scenario.provider("a" * 64, UUID(int=1))
    assert provider.admission is not None
    if mismatch == "expired":
        provider.clock = lambda: NOW + timedelta(minutes=6)
    if mismatch == "distribution":
        provider.admission = replace(provider.admission, distribution=False)
    key_reads: list[bool] = []

    def forbidden() -> tuple[str, str]:
        key_reads.append(True)
        return "synthetic-client", "synthetic-secret"

    provider.credentials = forbidden
    event = threading.Event()
    if mismatch == "cancelled":
        event.set()
    result = provider.prepare(
        2 if mismatch == "game" else 14593,
        "b" * 64 if mismatch == "hash" else "a" * 64,
        event,
        owner_user_id=UUID(int=2 if mismatch == "owner" else 1),
    )
    assert not result.images and not scenario.calls and not key_reads

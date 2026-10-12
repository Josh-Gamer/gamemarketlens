"""Actual HTTP/session boundaries with synthetic notification persistence."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.administration_attention import AttentionSummary
from game_market_intel.administration_notification_views import (
    NotificationObservation,
    NotificationPage,
    NotificationState,
)
from game_market_intel.administration_notifications import (
    NotificationBatchReceipt,
    NotificationBatchSnapshot,
    NotificationBatchStatus,
)
from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.storage.persistence_errors import PersistenceOperationError

if TYPE_CHECKING:
    from test_administration_incidents import NOW, PAGE, SUMMARY
    from test_bff_administration_http import enabled
    from test_bff_administration_http import key as key
    from test_bff_administration_incidents import INCIDENT_PATH, administrator, auth
else:
    from tests.unit.test_administration_incidents import NOW, PAGE, SUMMARY
    from tests.unit.test_bff_administration_http import enabled
    from tests.unit.test_bff_administration_http import key as key
    from tests.unit.test_bff_administration_incidents import (
        INCIDENT_PATH,
        administrator,
        auth,
    )

STATE = NotificationState(
    incident_id=SUMMARY.incident_id,
    owner_user_id=SUMMARY.owner_user_id,
    revision=1,
    notification_revision=1,
    notification_kind="fault",
    attention_mask=1,
    acknowledged_revision=0,
    acknowledged_mask=0,
    unread=True,
    cost_state="pending_cost",
    pending_since=NOW - timedelta(days=1),
    recent_incidents=1,
    work_state="review",
)
SNAPSHOT = NotificationBatchSnapshot(
    snapshot_id=UUID(int=20),
    scope="page",
    observed_at=NOW,
    expires_at=NOW + timedelta(minutes=5),
    item_count=1,
)
READY = NotificationBatchStatus(
    snapshot=SNAPSHOT, observed_at=NOW, state="ready", receipt=None
)
APPLIED = NotificationBatchStatus(
    snapshot=SNAPSHOT,
    observed_at=NOW,
    state="applied",
    receipt=NotificationBatchReceipt(
        snapshot_id=SNAPSHOT.snapshot_id,
        request_id=UUID(int=21),
        acknowledged_at=NOW,
        acknowledged_count=1,
    ),
)
PAYLOADS: dict[str, dict[str, object]] = {
    "notifications": {},
    "notification-state": {"incident_id": str(STATE.incident_id)},
    "notification-prepare": {
        "request_id": str(SNAPSHOT.snapshot_id),
        "scope": "page",
        "items": [
            STATE.model_dump(
                mode="json",
                include={
                    "incident_id",
                    "revision",
                    "notification_revision",
                    "notification_kind",
                    "attention_mask",
                },
            )
        ],
    },
    "notification-status": {"snapshot_id": str(SNAPSHOT.snapshot_id)},
    "notification-apply": {
        "snapshot_id": str(SNAPSHOT.snapshot_id),
        "request_id": str(UUID(int=21)),
    },
}
RESULTS = {
    "notifications": NotificationPage(
        page=PAGE,
        states=(STATE,),
        summary=AttentionSummary(observed_at=NOW, has_unread=True),
    ),
    "notification-state": NotificationObservation(observed_at=NOW, state=STATE),
    "notification-prepare": READY,
    "notification-status": READY,
    "notification-apply": APPLIED,
}


@pytest.mark.parametrize("operation", PAYLOADS)
def test_notifications_preserve_session_and_bind_database_actor(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, notifications=True)
        factory.return_value.scalar.return_value = RESULTS[operation].model_dump(
            mode="json"
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            before = [row.projection for row in memory.rows.values()]
            count = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert response.status_code == 200, response.text
            assert response.json()["data"] == RESULTS[operation].model_dump(mode="json")
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"
            assert [row.projection for row in memory.rows.values()] == before
            assert len(provider.calls) == count
            assert factory.call_count == 1
            assert factory.return_value.scalar.call_args.args[1]["owner"] == (
                before[0].user_id
            )
            assert current_authorization() is None

    asyncio.run(run())


@pytest.mark.parametrize("operation", PAYLOADS)
@pytest.mark.parametrize("case", ["ordinary", "revoked", "csrf", "origin", "off"])
def test_notification_security_refusal_precedes_database(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    case: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch, key, notifications=case != "off"
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            if case != "ordinary":
                administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if case == "csrf":
                headers.pop("X-GMI-CSRF")
            if case == "origin":
                headers["Origin"] = "https://foreign.example.invalid"
            if case == "revoked":
                for row in memory.rows.values():
                    row.projection = replace(row.projection, revoked_at=memory.now)
            count = len(provider.calls)
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert response.status_code == (
                404 if case == "off" else 401 if case == "revoked" else 403
            )
            factory.assert_not_called()
            assert len(provider.calls) == count

    asyncio.run(run())


@pytest.mark.parametrize("operation", PAYLOADS)
def test_foreign_actor_and_invalid_persistence_never_succeed(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key, notifications=True)
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation] | {"actor_user_id": str(UUID(int=900))},
            )
            assert response.status_code == 400
            factory.assert_not_called()
            factory.return_value.scalar.return_value = {"unexpected": "value"}
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert response.status_code == 503
            transaction = factory.return_value.begin.return_value
            assert transaction.__exit__.call_args.args[0] is PersistenceOperationError
            factory.return_value.commit.assert_not_called()

    asyncio.run(run())

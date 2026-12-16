"""Real session/CSRF routing with synthetic incident persistence."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.administration_attention import (
    AttentionAcknowledgement,
    AttentionAcknowledgementRequest,
    AttentionSummary,
    IncidentAttention,
)
from game_market_intel.administration_incidents import IncidentAcknowledgement
from game_market_intel.administration_provider_health import ProviderHealth
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.business_session import current_authorization

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_administration_admission_state import ADMISSION
    from test_administration_attention import snapshot
    from test_administration_incidents import ACK, PAGE, SUMMARY, TIMELINE
    from test_administration_operation_state import STATE
    from test_bff_administration_allowance import administrator
    from test_bff_administration_http import enabled
    from test_bff_administration_http import key as key
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit.test_administration_admission_state import ADMISSION
    from tests.unit.test_administration_attention import snapshot
    from tests.unit.test_administration_incidents import ACK, PAGE, SUMMARY, TIMELINE
    from tests.unit.test_administration_operation_state import STATE
    from tests.unit.test_bff_administration_allowance import administrator
    from tests.unit.test_bff_administration_http import enabled
    from tests.unit.test_bff_administration_http import key as key

# Shared request fixtures for the attention-boundary regression.
__all__ = [
    "INCIDENT_PATH",
    "PAYLOADS",
    "RESULTS",
    "administrator",
    "auth",
    "enabled",
]

ATTENTION = IncidentAttention.model_validate(snapshot())
ATTENTION_ACK = AttentionAcknowledgementRequest(
    incident_id=ATTENTION.incident_id,
    revision=ATTENTION.revision,
    attention_mask=ATTENTION.attention_mask,
    request_id=ACK.request_id,
)
HEALTH = ProviderHealth.model_validate(
    dict(
        observed_at=ATTENTION.observed_at,
        provider="igdb",
        scheduled=0,
        complete_inventory=False,
        capacity_available=None,
        study=dict(
            permits=1, missing_or_failed_cleanup=1, last_permit=ATTENTION.observed_at
        ),
        discovery=dict(
            permits=4,
            issue=1,
            validate=1,
            business=1,
            cleanup=1,
            unobserved=0,
            last_permit=ATTENTION.observed_at,
        ),
        reviewed=dict(
            orders=1,
            withdrawn=0,
            open=0,
            cleanup_confirmed=1,
            destroyed=1,
            unreconciled=0,
            unknown=0,
            latest=ATTENTION.observed_at,
        ),
    )
)
PAYLOADS = {
    "provider-health": {},
    "summary": {},
    "read": {},
    "timeline": {"incident_id": str(SUMMARY.incident_id)},
    "state": {"incident_id": str(STATE.incident_id)},
    "admission": {"incident_id": str(ADMISSION.incident_id)},
    "attention": {"incident_id": str(ATTENTION.incident_id)},
    "acknowledge": ACK.model_dump(mode="json"),
    "acknowledge-attention": ATTENTION_ACK.model_dump(mode="json"),
}
RESULTS = {
    "provider-health": HEALTH,
    "summary": AttentionSummary(observed_at=ATTENTION.observed_at, has_unread=True),
    "read": PAGE,
    "timeline": TIMELINE,
    "state": STATE,
    "admission": ADMISSION,
    "attention": ATTENTION,
    "acknowledge": IncidentAcknowledgement(
        incident_id=ACK.incident_id, acknowledged_revision=ACK.acknowledged_revision
    ),
    "acknowledge-attention": AttentionAcknowledgement(
        incident_id=ATTENTION_ACK.incident_id,
        acknowledged_revision=ATTENTION_ACK.revision,
        acknowledged_mask=ATTENTION_ACK.attention_mask,
    ),
}


@pytest.mark.parametrize("operation", PAYLOADS)
def test_passive_authenticated_request_preserves_binding_and_session(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, operation: str
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch, key, provider_health=operation == "provider-health"
        )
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
            before = [r.projection for r in memory.rows.values()]
            provider_calls = len(provider.calls)
            result = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert result.status_code == 200, result.text
            assert result.json()["data"] == RESULTS[operation].model_dump(mode="json")
            assert "set-cookie" not in result.headers
            assert result.headers["cache-control"] == "no-store"
            assert [r.projection for r in memory.rows.values()] == before
            assert len(provider.calls) == provider_calls
            assert factory.call_count == 1
            parameters = factory.return_value.scalar.call_args.args[1]
            assert parameters["owner"] == before[0].user_id
            assert current_authorization() is None

    asyncio.run(run())


def _disposition() -> dict[str, object]:
    return {
        "kind": "discovery",
        "started": "2026-01-01T00:00:00Z",
        "phase": "reviewed",
        "revoked": True,
        "held": False,
        "entries": 1,
        "changed": "2026-03-02T00:00:00Z",
        "next_at": "2026-04-01T00:00:00Z",
    }


@pytest.mark.parametrize("capable", [True, False])
@pytest.mark.parametrize("requested", [True, False])
def test_internal_provider_view_needs_both_catalog_and_client_support(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    capable: bool,
    requested: bool,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch, key, provider_health=True, provider_disposition=capable
        )
        data = HEALTH.model_dump(mode="json")
        assert "disposition" not in data
        if capable and requested:
            data["disposition"] = [_disposition()]
        query = factory.return_value.scalar
        query.return_value = data
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if requested:
                headers["X-GML-Provider-View"] = "disposition-v1"
            count = len(provider.calls)
            result = await client.post(
                INCIDENT_PATH + "/provider-health", headers=headers, json={}
            )
            assert result.status_code == 200
            assert result.json()["data"] == data
            assert result.headers["cache-control"] == "no-store"
            assert len(provider.calls) == count
            query.assert_called_once()
            sql = str(query.call_args.args[0])
            assert "gmi.read_administration_provider_health(:owner)" in sql
            assert ("gmi.read_provider_disposition(:owner)" in sql) is (
                capable and requested
            )

    asyncio.run(run())


def test_internal_provider_view_rejects_inconsistent_or_private_records() -> None:
    data = HEALTH.model_dump(mode="json")
    sample = _disposition()
    for rows in (
        None,
        [sample, sample],
        [dict(sample, kind="trial")],
        [dict(sample, held=1)],
        [dict(sample, entries=True)],
        [dict(sample, phase="pending")],
        [dict(sample, started="2026-01-01T01:00:00+01:00")],
        [dict(sample, next_at=None)],
        [dict(sample, changed="2026-03-01T23:59:59.999999Z")],
        [dict(sample, changed="2099-02-01T00:00:00Z")],
        [dict(sample, token="synthetic")],
    ):
        with pytest.raises(ValueError):
            ProviderHealth.model_validate_json(json.dumps(dict(data, disposition=rows)))
    empty = json.dumps(dict(data, disposition=[]))
    assert ProviderHealth.model_validate_json(empty).disposition == ()


@pytest.mark.parametrize("operation", PAYLOADS)
@pytest.mark.parametrize("case", ["ordinary", "revoked", "csrf", "origin"])
def test_refusal_happens_before_any_operator_work(
    monkeypatch: pytest.MonkeyPatch,
    key: rsa.RSAPrivateKey,
    operation: str,
    case: str,
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(
            monkeypatch,
            key,
            provider_health=operation == "provider-health",
            provider_disposition=operation == "provider-health",
        )
        async with auth.client_for(memory, provider) as client:
            assert (await auth.login(client, provider)).status_code == 303
            if case != "ordinary":
                administrator(memory)
            headers = {
                **auth.SAME_ORIGIN,
                "X-GMI-CSRF": (await auth.bootstrap(client))["csrf_token"],
            }
            if operation == "provider-health":
                headers["X-GML-Provider-View"] = "disposition-v1"
            if case == "csrf":
                headers.pop("X-GMI-CSRF")
            if case == "origin":
                headers["Origin"] = "https://foreign.example.invalid"
            if case == "revoked":
                for row in memory.rows.values():
                    row.projection = replace(row.projection, revoked_at=memory.now)
            count = len(provider.calls)
            result = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=headers,
                json=PAYLOADS[operation],
            )
            assert result.status_code == (401 if case == "revoked" else 403)
            assert ("set-cookie" in result.headers) == (case == "revoked")
            assert len(provider.calls) == count
            factory.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize(
    "body,status",
    [
        ('{"cursor":null,"cursor":null}', 400),
        ('{"owner_user_id":"forged"}', 400),
        ('{"cursor":' + " " * 4096 + "null}", 413),
    ],
)
def test_untrusted_read_body_is_bounded_and_closed(
    monkeypatch: pytest.MonkeyPatch, key: rsa.RSAPrivateKey, body: str, status: int
) -> None:
    async def run() -> None:
        memory, provider, factory = enabled(monkeypatch, key)
        async with auth.client_for(memory, provider) as client:
            result = await client.post(
                INCIDENT_PATH + "/read",
                headers={**auth.SAME_ORIGIN, "Content-Type": "application/json"},
                content=body,
            )
            assert result.status_code == status
            factory.assert_not_called()
            assert not provider.calls

    asyncio.run(run())

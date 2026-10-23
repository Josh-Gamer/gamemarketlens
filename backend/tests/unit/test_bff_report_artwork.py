"""Artwork recovery is explicit, owned, session-protected and disconnect-safe."""

from __future__ import annotations

import asyncio
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock

import pytest

from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)

if TYPE_CHECKING:
    from uuid import UUID

    from cryptography.hazmat.primitives.asymmetric import rsa
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_product_job_extension import saved as saved

    from game_market_intel.publication.visual_configuration import VisualUse
    from game_market_intel.storage.report_history_snapshot import (
        StoredAutomaticReportSnapshot,
    )
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_product_job_extension import saved as saved


def visual(
    state: str = "not_started", *, enabled: bool = True
) -> tuple[MagicMock, dict[str, str]]:
    delivery = MagicMock(spec=PrivateSavedVisualDelivery)
    delivery.durable_artwork = enabled
    delivery.admission = Mock()
    states = dict(web=state, pdf=state)

    def status(*args: *tuple[UUID, str, str, int, VisualUse]) -> ArtworkStatus:
        value = states[args[-1]]
        return ArtworkStatus.model_validate(
            dict(
                state=value,
                can_prepare=value == "not_started",
            )
        )

    delivery.admission.artwork_status.side_effect = status
    delivery.lease.return_value.__enter__.return_value.prepare.side_effect = lambda: (
        states.update(web="ready")
    )
    return delivery, states


@pytest.mark.parametrize(
    "state", ["not_started", "preparing", "ready", "unknown", "expired"]
)
def test_read_is_private_and_never_claims(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    state: str,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, _ = await signed_in(client, provider)
            original = memory.add(owner, saved[0].validate())
            delivery, _ = visual(state)
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            url = f"/api/v1/reports/{original.report.report_id}/artwork"
            response = await client.get(url, headers=SAME_ORIGIN)
            assert response.status_code == 200
            secure(response)
            assert response.json()["data"]["web"]["state"] == state
            delivery.lease.assert_not_called()
            calls = delivery.admission.artwork_status.call_args_list
            assert all(call.args[0] == owner for call in calls)
            await signed_in(client, provider, subject="synthetic-b")
            assert (await client.get(url, headers=SAME_ORIGIN)).status_code == 404

    asyncio.run(run())


@pytest.mark.parametrize(
    "state", ["preparing", "ready", "unknown", "expired", "fetch_failed"]
)
def test_consumed_or_expired_allowance_cannot_be_retried(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
    state: str,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved[0].validate())
            delivery, _ = visual(state)
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            response = await client.post(
                f"/api/v1/reports/{original.report.report_id}/artwork",
                headers={**SAME_ORIGIN, "x-gmi-csrf": csrf},
                json={"use": "web"},
            )
            assert response.status_code == 409
            secure(response)
            delivery.lease.assert_not_called()

    asyncio.run(run())


def test_explicit_prepare_rechecks_and_duplicate_does_not_dispatch(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved[0].validate())
            delivery, _ = visual()
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            url = f"/api/v1/reports/{original.report.report_id}/artwork"
            rejected = await client.post(url, headers=SAME_ORIGIN, json={"use": "web"})
            assert rejected.status_code == 403
            delivery.lease.assert_not_called()
            headers = {**SAME_ORIGIN, "x-gmi-csrf": csrf}
            for body in ({}, {"use": "both"}, {"use": "web", "reset": True}):
                refused = await client.post(url, headers=headers, json=body)
                assert refused.status_code == 400
            response = await client.post(url, headers=headers, json={"use": "web"})
            assert response.status_code == 200
            secure(response)
            assert response.json()["data"]["web"]["state"] == "ready"
            assert response.json()["data"]["pdf"]["can_prepare"] is True
            assert delivery.lease.call_count == 1
            call = delivery.lease.call_args.args
            assert call[:3] == ("web", original.report.report_id, original.json_sha256)
            assert call[4] == owner
            duplicate = await client.post(url, headers=headers, json={"use": "web"})
            assert duplicate.status_code == 409
            assert delivery.lease.call_count == 1

    asyncio.run(run())


def test_disconnect_drains_accepted_preparation_and_reopen_reads_result(
    key: rsa.RSAPrivateKey,
    saved: tuple[StoredAutomaticReportSnapshot, ...],
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        started, finish = Event(), Event()
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved[0].validate())
            delivery, states = visual()
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)

            def prepare() -> None:
                started.set()
                assert finish.wait(3)
                states["web"] = "ready"

            lease = delivery.lease.return_value.__enter__.return_value
            lease.prepare.side_effect = prepare
            url = f"/api/v1/reports/{original.report.report_id}/artwork"
            request = asyncio.create_task(
                client.post(
                    url,
                    headers={**SAME_ORIGIN, "x-gmi-csrf": csrf},
                    json={"use": "web"},
                )
            )
            assert await asyncio.to_thread(started.wait, 3)
            request.cancel()
            await asyncio.sleep(0)
            assert not request.done()
            finish.set()
            with pytest.raises(asyncio.CancelledError):
                await request
            response = await client.get(url, headers=SAME_ORIGIN)
            assert response.json()["data"]["web"]["state"] == "ready"
            assert delivery.lease.call_count == 1

    asyncio.run(run())

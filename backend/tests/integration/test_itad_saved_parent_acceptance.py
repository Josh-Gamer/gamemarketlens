"""Saved ITAD roots use new authenticated intents, never reconstructed receipts."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.services.owned_report_continuations import (
    ContinuationUnavailable,
    OwnedContinuationFlow,
)
from game_market_intel.storage.report_history_records import (
    OwnedAutomaticReportDetail,
)
from tools.verification.itad_fixtures import NOW, SENTINEL

if TYPE_CHECKING:
    from test_bff_report_capacity_api import fill
    from test_itad_saved_parent_api import DIRECT, base, boot, selected
else:
    from tests.integration.test_bff_report_capacity_api import fill
    from tests.integration.test_itad_saved_parent_api import (
        DIRECT,
        base,
        boot,
        selected,
    )


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


async def seed(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> tuple[base.ContinuationMemory, OwnedAutomaticReportDetail, dict[str, str]]:
    memory = base.ContinuationMemory()
    memory.now = NOW
    async with boot(memory, key, monkeypatch) as values:
        client, owner = values[:2]
        response = await client.post(
            DIRECT, json={"selection": selected().model_dump()}
        )
        assert response.status_code == 200, response.text
        capture = response.json()["data"]["history_capture"]
        assert capture["status"] == "saved", capture
        parent = memory.saved[(owner, capture["report_id"])]
    assert memory.continuation is not None and memory.continuation._closed
    memory.now += timedelta(hours=2)
    memory.monotonic += 7200
    return (
        memory,
        parent,
        {
            "report_id": parent.report.report_id,
            "scope_sha256": parent.scope_sha256,
            "json_sha256": parent.json_sha256,
            "markdown_sha256": parent.markdown_sha256,
        },
    )


async def intent(client: httpx.AsyncClient, parent: str) -> dict[str, str]:
    response = await client.post(base.CREATE.replace("{report_id}", parent), json={})
    assert response.status_code == 200, response.text
    return {"regeneration_intent_id": response.json()["data"]["regeneration_intent_id"]}


@pytest.mark.parametrize("coverage", ["complete", "partial"])
def test_cross_window_ingress_child_preserves_root_and_strict_family(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, coverage: str
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, owner, gate, fixture, model, probe = values[:6]
            root = parent.report.report_id
            fill(memory, owner, 4)
            before = dict(memory.saved)
            assert (await client.get("/api/v1/reports/" + root)).status_code == 200
            assert not gate._parents and not probe.calls and not fixture.requests
            body = await intent(client, root)
            assert not probe.calls and not fixture.requests
            if coverage == "partial":
                fixture.prices[0]["deals"] = fixture.prices[0]["deals"][:1]
            response = await client.post(base.RUN, json=body)
            assert response.status_code == 200, response.text
            data = response.json()["data"]
            assert data["history_capture"]["status"] == "saved"
            child_id = data["history_capture"]["report_id"]
            child = memory.saved[(owner, child_id)]
            assert child.report.generation_number == 1
            assert child.report.parent_report_id == child.report.root_report_id == root
            assert child.refinement_kind == "rerun_same_scope"
            assert child.refinement_note is None
            assert child.scope_sha256 == parent.scope_sha256
            assert (
                child.regeneration_descriptor_json
                == parent.regeneration_descriptor_json
            )
            assert child.report.operation == parent.report.operation
            assert child.report.report_family == "igdb_itad_price_snapshot"
            assert len(memory.saved) == 5
            assert all(memory.saved[k] == v for k, v in before.items())
            assert memory.saved[(owner, root)] == parent
            assert child.report_json_bytes != parent.report_json_bytes
            assert len(fixture.requests) == 3 and len(model.requests) == 2
            assert probe.calls.count("reserve") == 1
            assert probe.calls.count("settle") == 2
            assert probe.calls[-2:] == ["close", "commit"]
            assert all(
                SENTINEL not in r["input"] + r["instructions"] for r in model.requests
            )
            assert not gate._parents
            assert memory.continuation is not None
            assert memory.continuation._saved_parent_consumed
            assert (await client.post(base.RUN, json=body)).status_code == 409
            root_denied = await client.post(
                base.CREATE.replace("{report_id}", root), json={}
            )
            child_denied = await client.post(
                base.CREATE.replace("{report_id}", child_id), json={}
            )
            assert root_denied.status_code == child_denied.status_code == 409
            assert len(fixture.requests) == 3 and len(model.requests) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    [
        "report_id",
        "scope_sha256",
        "json_sha256",
        "markdown_sha256",
        "retired",
        "missing",
        "metadata1",
        "lineage1",
        "child",
        "future",
        "inverted_time",
        "descriptor",
        "scope",
        "wrong_owner",
        "csrf",
        "origin",
        "client_grant",
    ],
)
def test_saved_parent_mismatch_denies_before_reserve_or_source(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        owner, root = parent.report.owner_user_id, parent.report.report_id
        if fault in grant:
            grant[fault] = "report-ffffffffffff" if fault == "report_id" else "f" * 64
        elif fault == "retired":
            memory.retired.add((owner, root))
        elif fault == "missing":
            del memory.saved[(owner, root)]
        elif fault == "metadata1":
            memory.saved[(owner, root)] = replace(parent, metadata_version=1)
        elif fault == "lineage1":
            memory.saved[(owner, root)] = replace(parent, lineage_version=1)
        elif fault in ("child", "future", "inverted_time", "wrong_owner"):
            changes: dict[str, dict[str, Any]] = {
                "child": {"generation_number": 1, "parent_report_id": root},
                "future": {"generated_at": memory.now + timedelta(seconds=1)},
                "inverted_time": {
                    "saved_at": parent.report.generated_at - timedelta(seconds=1)
                },
                "wrong_owner": {"owner_user_id": UUID(int=999)},
            }
            summary = replace(parent.report, **changes[fault])
            memory.saved[(owner, root)] = replace(parent, report=summary)
        elif fault == "descriptor":
            memory.saved[(owner, root)] = replace(
                parent, regeneration_descriptor_json=b"{}"
            )
        elif fault == "scope":
            memory.saved[(owner, root)] = replace(parent, scope_sha256="f" * 64)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, _, gate, fixture, model, probe = values[:6]
            if fault == "csrf":
                client.headers["X-GMI-CSRF"] = "bad"
            elif fault == "origin":
                client.headers["Origin"] = "https://other.invalid"
            response = await client.post(
                base.CREATE.replace("{report_id}", root),
                json={"saved_parent": grant} if fault == "client_grant" else {},
            )
            assert response.status_code in (400, 403, 409, 503), response.text
            assert not gate._parents and not fixture.requests and not model.requests
            assert not probe.calls

    asyncio.run(run())


@pytest.mark.parametrize(
    "boundary", ["full_create", "unknown_create", "full_run", "unknown_run"]
)
def test_capacity_precedes_grant_consumption_and_paid_work(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, owner, _, fixture, model, probe = values[:6]
            body = (
                await intent(client, parent.report.report_id)
                if boundary.endswith("run")
                else {}
            )
            if boundary.startswith("full"):
                fill(memory, owner, 5)
            else:
                memory.list_result = "unknown"
            response = await client.post(
                base.RUN
                if body
                else base.CREATE.replace("{report_id}", parent.report.report_id),
                json=body,
            )
            assert response.status_code in (409, 503), response.text
            assert memory.continuation is not None
            assert not memory.continuation._saved_parent_consumed
            assert not fixture.requests and not model.requests and not probe.calls
            assert memory.saved[(owner, parent.report.report_id)] == parent

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault", ["empty", "itad_identity", "steam_identity", "expiry", "config", "deleted"]
)
def test_run_revalidates_without_fallback_or_automatic_retry(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            client, owner, gate, fixture, model, probe = values[:6]
            body = await intent(client, parent.report.report_id)
            if fault == "empty":
                fixture.prices[0]["deals"] = []
            elif fault == "itad_identity":
                fixture.lookup["game"]["id"] = "00000000-0000-4000-8000-000000000099"
            elif fault == "steam_identity":
                fixture.app_id += 1
            elif fault == "expiry":
                memory.now += timedelta(hours=1)
            elif fault == "config":
                gate.config = replace(gate.config, saved_parent=None)
            else:
                memory.retired.add((owner, parent.report.report_id))
            response = await client.post(base.RUN, json=body)
            assert response.status_code in (409, 503), response.text
            assert not model.requests and len(memory.saved) == 1
            assert memory.continuation is not None
            assert memory.continuation._saved_parent_consumed == (
                fault in ("empty", "itad_identity", "steam_identity")
            )
            calls = list(probe.calls), len(fixture.requests)
            assert (await client.post(base.RUN, json=body)).status_code != 200
            assert calls == (list(probe.calls), len(fixture.requests))
            if probe.calls:
                assert probe.calls[-2:] == ["close", "commit"]

    asyncio.run(run())


def test_forged_flow_cannot_acquire_a_saved_parent_execution(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory, parent, grant = await seed(key, monkeypatch)
        async with boot(memory, key, monkeypatch, grant) as values:
            _, owner, _, fixture, model, probe = values[:6]
            runtime = memory.continuation
            assert runtime is not None
            binding, _ = runtime.read_parent(owner, parent.report.report_id)
            flow = OwnedContinuationFlow(
                owner,
                UUID(int=1),
                "regeneration",
                "",
                "claimed",
                0,
                600,
                1200,
                binding=binding,
            )
            with pytest.raises(ContinuationUnavailable):
                await runtime.generate_direct(flow)
            assert not runtime._saved_parent_consumed
            assert not fixture.requests and not model.requests and not probe.calls

    asyncio.run(run())

"""Controlled R3 routes through original auth, pipelines, history and lineage."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.services import research_reports
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_controlled_research import CommandProbe
    from test_research_cost_luna import luna_model
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.unit import test_bff_direct_research_runtime as fixtures
    from tests.unit.test_controlled_research import CommandProbe
    from tests.unit.test_research_cost_luna import luna_model


@asynccontextmanager
async def controlled_client(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Any, ...]]:
    memory, sources, model = (
        base.ContinuationMemory(),
        fixtures.SyntheticSources(),
        luna_model(),
    )
    model.costs.policy = current_cost_policy()
    monkeypatch.setattr(fixtures, "TITLE", "Hades")
    monkeypatch.setattr(fixtures, "NOW", memory.now)

    monkeypatch.setattr(
        research_reports, "datetime", SimpleNamespace(now=lambda tz: memory.now)
    )
    provider = base.ProtocolTransport(key, memory)
    async with base.continuation_client(memory, provider, sources, model) as client:
        owner, csrf = await base.signed_in(client, provider)
        now = [memory.now]
        gate = ControlledResearchAdmission(
            ControlledResearchConfiguration(
                mode="igdb_only",
                owner=owner,
                starts_at=memory.now - timedelta(minutes=1),
                ends_at=memory.now + timedelta(minutes=59),
                policy_version=CURRENT_POLICY_VERSION,
                query="Hades",
                language="en",
                igdb_id=1942,
            ),
            lambda: now[0],
        )
        probe = CommandProbe()
        direct = memory.direct
        assert direct is not None
        object.__setattr__(direct, "controlled_research", gate)
        object.__setattr__(
            direct,
            "_cost_admission",
            ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate),
        )
        settings = direct._settings.model_copy(
            update={"research_report_openai_model": LUNA_MODEL}
        )
        object.__setattr__(direct, "_settings", settings)
        headers = dict(base.SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
        sources.on_source = lambda: base.assert_closed(memory)
        model.on_call = lambda: base.assert_closed(memory)
        yield client, memory, sources, model, owner, headers, gate, now, probe


@pytest.mark.parametrize("boundary", ["reserve", "source", "extraction"])
def test_window_expiry_does_not_block_known_settlement(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    async def run() -> None:
        async with controlled_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, gate, now, probe = values

            def expire() -> None:
                base.assert_closed(memory)
                now[0] = gate.config.ends_at

            if boundary == "reserve":
                commit = probe.commit

                def committed() -> None:
                    commit()
                    if probe.calls == ["reserve", "commit"]:
                        expire()

                monkeypatch.setattr(probe, "commit", committed)
            elif boundary == "source":
                sources.on_source = expire
            else:
                model.on_call = expire
            response = await client.post(
                base.PATHS["igdb"],
                headers=headers,
                json=fixtures.selected_request("igdb"),
            )
            assert response.status_code != 200
            assert len(sources.calls) == (0 if boundary == "reserve" else 1)
            assert len(model.requests) == (1 if boundary == "extraction" else 0)
            assert probe.calls.count("settle") == (1 if boundary == "extraction" else 0)
            assert probe.calls[-2:] == ["close", "commit"]
            assert memory.saved == {}

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["search_only", "igdb_only"])
def test_fixed_search_never_reads_paid_eligibility(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    async def run() -> None:
        async with controlled_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, gate, now, probe = values
            if mode == "search_only":
                config = replace(gate.config, mode="search_only", igdb_id=None)
                object.__setattr__(
                    memory.direct,
                    "controlled_research",
                    ControlledResearchAdmission(config, lambda: now[0]),
                )
            for _ in range(2):
                response = await client.post(
                    base.PATHS["search"],
                    headers=headers,
                    json={"game_name": "Hades", "language": "en"},
                )
                assert response.status_code == 200, response.text
                assert response.json()["data"]["matches"]
            before = list(sources.calls)
            for changes in (
                {"game_name": "Other"},
                {"language": "zh"},
                {"platform": "PC"},
                {"region": "US"},
                {"release_or_edition": "Deluxe"},
            ):
                rejected = await client.post(
                    base.PATHS["search"],
                    headers=headers,
                    json={"game_name": "Hades", "language": "en", **changes},
                )
                assert rejected.status_code != 200
            assert sources.calls == before
            assert len(sources.calls) == 12
            assert model.requests == probe.calls == []

    asyncio.run(run())


def test_saved_parent_reopens_downloads_and_regenerates_once(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        async with controlled_client(key, monkeypatch) as values:
            client, memory, sources, model, owner, headers, gate, _, probe = values
            initial = await client.post(
                base.PATHS["igdb"],
                headers=headers,
                json=fixtures.selected_request("igdb"),
            )
            assert initial.status_code == 200, initial.text
            capture = initial.json()["data"]["history_capture"]
            assert capture["status"] == "saved"
            parent_id = capture["report_id"]
            detail = await client.get(capture["detail_path"], headers=base.SAME_ORIGIN)
            assert detail.status_code == 200, detail.text
            parent = memory.saved[(owner, parent_id)]
            for kind, expected in (
                ("json", parent.report_json_bytes),
                ("markdown", parent.report_markdown_bytes),
            ):
                download = await client.get(
                    detail.json()["data"]["artifacts"][kind]["download_path"],
                    headers=base.SAME_ORIGIN,
                )
                assert download.status_code == 200 and download.content == expected
            assert model.calls == ["extraction", "selection"]
            assert len(sources.calls) == 1
            intent = await client.post(
                base.CREATE.replace("{report_id}", parent_id), headers=headers, json={}
            )
            assert intent.status_code == 200, intent.text
            body = {
                "regeneration_intent_id": intent.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            child = await client.post(base.RUN, headers=headers, json=body)
            assert child.status_code == 200, child.text
            child_capture = child.json()["data"]["history_capture"]
            assert child_capture["status"] == "saved"
            child_id = child_capture["report_id"]
            stored = memory.saved[(owner, child_id)]
            assert stored.report.parent_report_id == parent_id
            assert stored.report.root_report_id == parent_id
            assert stored.report.generation_number == 1
            assert stored.scope_sha256 == parent.scope_sha256
            assert (
                stored.regeneration_descriptor_json
                == parent.regeneration_descriptor_json
            )
            assert len(sources.calls) == 2
            assert model.calls == ["extraction", "selection"] * 2
            assert probe.calls.count("dispatch") == probe.calls.count("settle") == 4
            replay = await client.post(base.RUN, headers=headers, json=body)
            assert replay.status_code == 409
            denied_child = await client.post(
                base.CREATE.replace("{report_id}", child_id), headers=headers, json={}
            )
            assert denied_child.status_code != 200
            # Actual persisted parent validation supplements the in-memory receipt.
            for summary in (
                replace(
                    parent.report,
                    generated_at=gate.config.starts_at - timedelta(seconds=1),
                ),
                replace(parent.report, generation_number=1),
            ):
                memory.saved[(owner, parent_id)] = replace(parent, report=summary)
                denied = await client.post(
                    base.CREATE.replace("{report_id}", parent_id),
                    headers=headers,
                    json={},
                )
                assert denied.status_code != 200
            memory.saved[(owner, parent_id)] = parent
            assert len(model.requests) == 4

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    ["owner", "expired", "search_only", "id", "title", "csrf", "origin", "family"],
)
def test_controlled_denials_precede_sources_and_model(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    async def run() -> None:
        async with controlled_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, gate, now, probe = values
            body = fixtures.selected_request("igdb")
            path = base.PATHS["igdb"]
            if fault in ("owner", "search_only"):
                config = replace(
                    gate.config,
                    **(
                        {"owner": UUID(int=2)}
                        if fault == "owner"
                        else {"mode": "search_only", "igdb_id": None}
                    ),
                )
                object.__setattr__(
                    memory.direct,
                    "controlled_research",
                    ControlledResearchAdmission(config, lambda: now[0]),
                )
            elif fault == "expired":
                now[0] = gate.config.ends_at
            elif fault == "id":
                body["igdb_id"] += 1
            elif fault == "title":
                body["selected_title"] = "Other"
            elif fault == "csrf":
                headers["X-GMI-CSRF"] = "invalid"
            elif fault == "origin":
                headers["Origin"] = "https://wrong.invalid"
            elif fault == "family":
                path, body = (
                    base.PATHS["wikidata"],
                    fixtures.selected_request("wikidata"),
                )
            response = await client.post(path, headers=headers, json=body)
            assert response.status_code != 200
            assert sources.calls == model.calls == probe.calls == []

    asyncio.run(run())

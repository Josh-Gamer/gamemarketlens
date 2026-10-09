"""Metadata BFF pipelines with fixture sources and raw fake model responses."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_controlled_research_api import controlled_client
    from test_metadata_research import configuration
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_controlled_research_api import controlled_client
    from tests.unit import test_bff_direct_research_runtime as fixtures
    from tests.unit.test_metadata_research import configuration


@asynccontextmanager
async def metadata_client(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[Any, ...]]:
    async with controlled_client(key, monkeypatch) as values:
        client, memory, sources, model, owner, headers, old, now, probe = values
        monkeypatch.setattr(fixtures, "TITLE", "Synthetic Quest")
        config = replace(
            configuration(),
            owner=owner,
            starts_at=old.config.starts_at,
            ends_at=old.config.ends_at,
        )
        gate = ControlledResearchAdmission(config, lambda: now[0])
        object.__setattr__(memory.direct, "controlled_research", gate)
        object.__setattr__(
            memory.direct,
            "_cost_admission",
            ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate),
        )
        yield client, memory, sources, model, owner, headers, gate, now, probe


def assert_provenance(export: dict[str, Any], family: str) -> None:
    report = export["report"] if family == "combined" else export
    # IGDB/Wikidata single-source wrappers also contain the nested report.
    report = report.get("report", report)
    sources = {source["source_id"]: source for source in report["source_records"]}
    facts = {fact["fact_id"]: fact for fact in report["structured_facts"]}
    assert sources and facts and report["report_claims"]
    for fact in facts.values():
        assert fact["source_references"]
        for ref in fact["source_references"]:
            assert ref["source_id"] in sources and ref["locator"]
    for audit in report["claim_evidence_audit"]:
        assert set(audit["resolved_fact_ids"]) <= facts.keys()
        assert set(audit["resolved_source_ids"]) <= sources.keys()
    for source in sources.values():
        assert source["canonical_url"] and source["retrieved_at"]
        if source["source_type"] == "wikidata_game_profile":
            assert "community" in source["attribution"].lower()
    unavailable = [
        section for section in report["sections"] if section["status"] != "available"
    ]
    assert unavailable and all(
        section["limitation"] and not section["claim_ids"] for section in unavailable
    )


@pytest.mark.parametrize("family", ["igdb", "wikidata", "combined"])
def test_metadata_search_generate_saved_bytes_and_same_scope(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, family: str
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, sources, model, owner, headers, gate, now, probe = values
            search = await client.post(
                base.PATHS["search"],
                headers=headers,
                json={"game_name": "Synthetic Quest", "language": "en"},
            )
            assert search.status_code == 200 and search.json()["data"]["matches"]
            assert model.requests == probe.calls == []
            initial = await client.post(
                base.PATHS[family],
                headers=headers,
                json=fixtures.selected_request(cast(Any, family)),
            )
            assert initial.status_code == 200, initial.text
            data = initial.json()["data"]
            assert_provenance(data["result"]["json_export"], family)
            capture = data["history_capture"]
            assert capture["status"] == "saved"
            parent_id = capture["report_id"]
            parent = memory.saved[(owner, parent_id)]
            assert (
                data["result"]["rendered_markdown"].encode()
                == parent.report_markdown_bytes
            )
            assert data["result"]["json_export"] == json.loads(parent.report_json_bytes)
            detail = await client.get(capture["detail_path"], headers=base.SAME_ORIGIN)
            assert detail.status_code == 200
            for kind, expected in (
                ("json", parent.report_json_bytes),
                ("markdown", parent.report_markdown_bytes),
            ):
                artifact = detail.json()["data"]["artifacts"][kind]
                downloaded = await client.get(
                    artifact["download_path"], headers=base.SAME_ORIGIN
                )
                assert downloaded.content == expected
                assert artifact["sha256"] == hashlib.sha256(expected).hexdigest()
            before_calls = len(model.requests)
            intent = await client.post(
                base.CREATE.replace("{report_id}", parent_id), headers=headers, json={}
            )
            assert intent.status_code == 200, intent.text
            child = await client.post(
                base.RUN,
                headers=headers,
                json={
                    "regeneration_intent_id": intent.json()["data"][
                        "regeneration_intent_id"
                    ]
                },
            )
            assert child.status_code == 200, child.text
            child_id = child.json()["data"]["history_capture"]["report_id"]
            stored = memory.saved[(owner, child_id)]
            assert (
                stored.report.parent_report_id
                == stored.report.root_report_id
                == parent_id
            )
            assert stored.report.generation_number == 1
            assert stored.scope_sha256 == parent.scope_sha256
            assert (
                stored.regeneration_descriptor_json
                == parent.regeneration_descriptor_json
            )
            assert len(model.requests) > before_calls
            assert (
                probe.calls.count("dispatch")
                == probe.calls.count("settle")
                == len(model.requests)
            )
            assert probe.calls.count("close") == 2

    asyncio.run(run())


def test_two_families_have_independent_parent_receipts_and_deleted_parent_stays_closed(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, _, model, owner, headers, _, _, _ = values
            entry_now = [100.0]
            assert memory.direct is not None
            memory.direct.admission._clock = lambda: entry_now[0]
            captures = []
            for family in ("wikidata", "combined"):
                response = await client.post(
                    base.PATHS[family],
                    headers=headers,
                    json=fixtures.selected_request(cast(Any, family)),
                )
                assert response.status_code == 200, response.text
                captures.append(response.json()["data"]["history_capture"])
            # Child publication is a later entry window; receipt clocks are unchanged.
            entry_now[0] += 60.0
            for capture in captures:
                intent = await client.post(
                    base.CREATE.replace("{report_id}", capture["report_id"]),
                    headers=headers,
                    json={},
                )
                assert intent.status_code == 200, intent.text
                child = await client.post(
                    base.RUN,
                    headers=headers,
                    json={
                        "regeneration_intent_id": intent.json()["data"][
                            "regeneration_intent_id"
                        ]
                    },
                )
                assert child.status_code == 200, child.text
            capture = captures[0]
            before = len(model.requests)
            deleted = await client.request(
                "DELETE", capture["detail_path"], headers=headers, json={}
            )
            assert deleted.status_code == 200
            denied = await client.post(
                base.CREATE.replace("{report_id}", capture["report_id"]),
                headers=headers,
                json={},
            )
            assert denied.status_code != 200 and len(model.requests) == before

    asyncio.run(run())


@pytest.mark.parametrize(
    "point,status",
    [
        ("operation", "save_unavailable"),
        ("commit", "commit_uncertain"),
        ("close", "committed_response_unavailable"),
        ("conflict", "conflict"),
    ],
)
@pytest.mark.parametrize("family", ["igdb", "wikidata", "combined"])
def test_metadata_capture_truthful(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    point: str,
    status: str,
    family: str,
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, _, model, owner, headers, gate, _, probe = values
            if point == "conflict":
                memory.publication_error = PersistenceConflictError()
            else:
                memory.fault = ("report_publish", point)
            response = await client.post(
                base.PATHS[family],
                headers=headers,
                json=fixtures.selected_request(cast(Any, family)),
            )
            if point == "operation":
                assert response.status_code == 503
                assert response.json()["data"] is None
                assert (
                    response.json()["errors"][0]["code"] == "report_result_unavailable"
                )
                assert "set-cookie" not in response.headers
            else:
                assert response.status_code == 200, response.text
                capture = response.json()["data"]["history_capture"]
                assert capture["status"] == status and capture["detail_path"] is None
            assert gate._parents == []
            assert probe.calls.count("settle") == len(model.requests)
            assert probe.calls.count("close") == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "failed,expected",
    [("wikidata", "igdb_partial"), ("igdb", "wikidata_partial"), ("both", None)],
)
def test_combined_partial_never_changes_family(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    failed: str,
    expected: str | None,
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, sources, model, owner, headers, _, _, probe = values
            sources.wikidata_unavailable = failed in ("wikidata", "both")
            original = sources.acquire

            async def acquire(
                identifier: int | str, title_or_language: str | None = None
            ) -> Any:
                if type(identifier) is int and failed in ("igdb", "both"):
                    await sources.observe("igdb")
                    raise IgdbGameProfileSourceError(
                        "source_timeout", "Synthetic timeout", 504
                    )
                return await original(identifier, title_or_language)

            monkeypatch.setattr(sources, "acquire", acquire)
            response = await client.post(
                base.PATHS["combined"],
                headers=headers,
                json=fixtures.selected_request("combined"),
            )
            if expected is None:
                assert (
                    response.status_code != 200
                    and model.requests == []
                    and not memory.saved
                )
            else:
                assert response.status_code == 200, response.text
                result = response.json()["data"]["result"]
                assert (
                    result["operation"]
                    == "research_report_igdb_wikidata_game_profile_run"
                )
                export = result["json_export"]
                assert export["source_coverage"]["publication_mode"] == expected
                assert export["source_coverage"]["collected_source_count"] == 1
                assert export["source_coverage"]["independent_triangulation"] is False
                assert (
                    export["selection_binding"]["fresh_cross_source_relation"]
                    == "relation_unverified"
                )
                assert_provenance(export, "combined")
                assert (
                    probe.calls.count("dispatch")
                    == probe.calls.count("settle")
                    == len(model.requests)
                )
            assert probe.calls.count("close") == 1

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["model", "usage", "response", "request"])
def test_model_failure_usage_and_response_budgets_remain_fail_closed(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, _, model, _, headers, _, _, probe = values
            create = model.create

            def failed(**kwargs: Any) -> Any:
                raw = create(**kwargs)
                if failure == "model":
                    raise RuntimeError("Synthetic provider failure")
                if failure == "usage":
                    raw["usage"]["input_tokens"] = True
                elif failure == "response":
                    raw["output"][0]["content"][0]["text"] = "x" * 1048577
                return raw

            monkeypatch.setattr(model, "create", failed)
            if failure == "request":
                from game_market_intel.api import bff_direct_research_runtime as runtime

                def over_budget(*args: Any, **kwargs: Any) -> None:
                    raise ValueError("Synthetic response limit")

                monkeypatch.setattr(runtime, "validate_capture_budgets", over_budget)
            response = await client.post(
                base.PATHS["wikidata"],
                headers=headers,
                json=fixtures.selected_request("wikidata"),
            )
            assert response.status_code != 200 and not memory.saved
            assert probe.calls.count("close") == 1

    asyncio.run(run())

"""Local feedback roots/children use real BFF, G10B and publication owners."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.services.steam_browser_handoff import (
    PAIRING_TTL_SECONDS,
)

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_steam_store_controlled_api import store_client
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_steam_store_controlled_api import store_client
    from tests.unit import test_bff_direct_research_runtime as fixtures


@asynccontextmanager
async def feedback_client(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    browser: bool = True,
) -> AsyncIterator[tuple[Any, ...]]:
    async with store_client(key, monkeypatch) as values:
        client, memory, sources, model, owner, headers, old, now, probe, state = values
        yield (*values[:6], None, now, probe, state)


def test_feedback_direct_browser_roots_children_and_claim_across_ttl(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        async with feedback_client(key, monkeypatch) as values:
            client, memory, sources, model, owner, headers, gate, _, probe, state = (
                values
            )
            entry_now = [100.0]
            assert memory.direct is not None
            memory.direct.admission._clock = lambda: entry_now[0]
            request = fixtures.selected_request("feedback")

            async def post(path: str, body: dict[str, Any]) -> httpx.Response:
                return cast(
                    httpx.Response, await client.post(path, headers=headers, json=body)
                )

            async def saved(response: httpx.Response, parent: str | None = None) -> str:
                assert response.status_code == 200, response.text
                data = response.json()["data"]
                assert data["history_capture"]["status"] == "saved"
                report_id = data["history_capture"]["report_id"]
                assert isinstance(report_id, str)
                stored = memory.saved[(owner, report_id)]
                assert stored.report.parent_report_id == parent
                assert stored.report.generation_number == int(parent is not None)
                detail = await client.get(
                    data["history_capture"]["detail_path"], headers=headers
                )
                assert detail.status_code == 200
                for kind, raw in (
                    ("json", stored.report_json_bytes),
                    ("markdown", stored.report_markdown_bytes),
                ):
                    artifact = detail.json()["data"]["artifacts"][kind]
                    downloaded = await client.get(
                        artifact["download_path"], headers=headers
                    )
                    assert downloaded.content == raw
                    assert b"PRIVATE-REVIEW-AUTHOR" not in raw
                    assert b"Synthetic sample describes" not in raw
                return report_id

            before = list(probe.calls)
            assert (
                await post(base.FEEDBACK, dict(request, handoff_stage="begin"))
            ).status_code == 409
            assert probe.calls == before and not model.calls and not sources.calls
            root = await saved(await post(base.PATHS["feedback"], request))
            assert model.calls == ["extraction", "selection"]
            assert (
                len([call for call in sources.calls if call.startswith("review:")]) == 4
            )
            intent = await post(base.CREATE.replace("{report_id}", root), {})
            assert intent.status_code == 200, intent.text
            intent_body = {
                "regeneration_intent_id": intent.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            await saved(await post(base.RUN, intent_body), root)
            assert (await post(base.RUN, intent_body)).status_code == 409

            # Advance only entry admission; the pairing-expiry exercise stays exact.
            entry_now[0] += 60.0
            state["case"] = "age"
            model_before = len(model.calls)
            age = await post(base.PATHS["feedback"], request)
            assert (
                age.status_code == 409
                and age.json()["errors"][0]["code"] == "source_age_gate_required"
            )
            assert len(model.calls) == model_before
            assert probe.calls[-4:] == ["reserve", "commit", "close", "commit"]
            assert (
                await post(base.STORE, dict(request, handoff_stage="begin"))
            ).status_code == 409
            paired = await post(base.FEEDBACK, dict(request, handoff_stage="begin"))
            assert paired.status_code == 200, paired.text
            original_commit = probe.commit

            def commit_then_expire_pairing() -> None:
                original_commit()
                if probe.calls[-2:] == ["reserve", "commit"]:
                    memory.monotonic += PAIRING_TTL_SECONDS + 1

            monkeypatch.setattr(probe, "commit", commit_then_expire_pairing)
            body = base.submit_body(paired.json()["data"], sources)
            arrivals = state["arrivals"]
            browser_root = await saved(await post(base.FEEDBACK, body))
            assert state["arrivals"] == arrivals
            assert (await post(base.FEEDBACK, body)).status_code == 409
            # Test consumed/old pairings beyond the prior entry-rate window as well.
            entry_now[0] += 60.0
            intent = await post(base.CREATE.replace("{report_id}", browser_root), {})
            assert intent.status_code == 200, intent.text
            paired2 = await post(
                base.REGEN_FEEDBACK,
                {
                    "handoff_stage": "begin",
                    "regeneration_intent_id": intent.json()["data"][
                        "regeneration_intent_id"
                    ],
                },
            )
            assert paired2.status_code == 200, paired2.text
            assert (
                paired2.json()["data"]["pairing_id"]
                != paired.json()["data"]["pairing_id"]
            )
            assert (await post(base.REGEN_FEEDBACK, body)).status_code == 409
            child = await saved(
                await post(
                    base.REGEN_FEEDBACK,
                    base.submit_body(paired2.json()["data"], sources),
                ),
                browser_root,
            )
            assert (
                memory.saved[(owner, child)].regeneration_descriptor_json
                == memory.saved[(owner, browser_root)].regeneration_descriptor_json
            )
            assert state["arrivals"] == arrivals
            assert probe.calls.count("reserve") == probe.calls.count("close") == 5
            assert probe.calls.count("dispatch") == probe.calls.count("settle") == 8
            assert model.calls == ["extraction", "selection"] * 4
            assert (
                len([call for call in sources.calls if call.startswith("review:")])
                == 16
            )

            denied_before = list(probe.calls), list(sources.calls)
            for denied_headers in (
                {**headers, "X-GMI-CSRF": "invalid"},
                {**headers, "Origin": "https://other.invalid"},
            ):
                response = await client.post(
                    base.PATHS["feedback"], headers=denied_headers, json=request
                )
                assert response.status_code == 403
            assert denied_before == (probe.calls, sources.calls)
            assert gate is None  # No retired startup profile is needed.

    asyncio.run(run())


@pytest.mark.parametrize("case", ["redirect", "429", "content"])
def test_feedback_rejects_false_age_gate(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    async def run() -> None:
        async with feedback_client(key, monkeypatch) as values:
            client, _, sources, model, _, headers, _, _, probe, state = values
            state["case"] = case
            request = fixtures.selected_request("feedback")
            failed = await client.post(
                base.PATHS["feedback"], headers=headers, json=request
            )
            assert failed.status_code != 200
            assert not model.calls and not any(
                call.startswith("review:") for call in sources.calls
            )
            assert probe.calls == ["reserve", "commit", "close", "commit"]
            before = list(sources.calls), list(probe.calls), state["arrivals"]
            begin = await client.post(
                base.FEEDBACK,
                headers=headers,
                json=dict(request, handoff_stage="begin"),
            )
            assert begin.status_code != 200
            assert before == (sources.calls, probe.calls, state["arrivals"])

    asyncio.run(run())

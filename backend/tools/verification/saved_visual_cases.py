"""Standard-entry negative and bounded failure cases on synthetic task PG."""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from pypdf import PdfReader
from sqlalchemy import text

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
)
from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.joint_report import (
    JointReportExport,
    render_joint_markdown,
)
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_identity import Identity
from tools.verification.saved_visual_pg import (
    app_inputs,
    ledger,
    login,
    receipt,
    seed,
    transports,
)


def configuration(owner, candidate):
    now = datetime.now(UTC).replace(microsecond=0)
    return SavedReportVisualConfiguration(
        "saved-report-visual-v1",
        uuid4(),
        owner,
        candidate.report_id,
        hashlib.sha256(candidate.report_json_bytes).hexdigest(),
        int(candidate.research_object.canonical_source_id),
        now - timedelta(seconds=1),
        now + timedelta(minutes=45),
        1,
        1,
        8388608,
        "private-owner",
        "synthetic:standard-entry-boundaries",
    )


def adopt(runtime, config, action="adopt"):
    document = (
        config.document()
        if action == "adopt"
        else {"admission_id": str(config.admission_id)}
    )
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(
            text("SELECT gmi.configure_saved_report_visual(:a,CAST(:d AS jsonb))"),
            {"a": action, "d": json.dumps(document)},
        )


async def denied_configurations(resources, candidate):
    config = configuration(resources[-1][0], candidate)
    now = datetime.now(UTC).replace(microsecond=0)
    variants = {
        "missing": None,
        "disabled": "disabled",
        "unadopted": config,
        "expired": replace(
            config,
            starts_at=now - timedelta(hours=1),
            ends_at=now - timedelta(seconds=1),
        ),
        "future": replace(
            config,
            starts_at=now + timedelta(minutes=1),
            ends_at=now + timedelta(minutes=45),
        ),
        "owner": replace(config, owner_user_id=resources[-1][1]),
        "report": replace(config, report_id="report-aaaaaaaaaaaa"),
        "hash": replace(config, canonical_sha256="b" * 64),
        "game": replace(config, game_id=1),
    }
    cookies = None
    for name, variant in variants.items():
        values = app_inputs(resources)
        if variant is not None:
            values[VISUAL_KEY] = (
                variant if isinstance(variant, str) else json.dumps(variant.document())
            )
        identity, scenario = Identity(), VisualScenario(game_id=config.game_id)
        with transports(identity, scenario):
            app = create_protected_app(values)
            identity.attach(app)
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app),
                    base_url=ORIGIN,
                    cookies=cookies,
                ) as client:
                    if cookies is None:
                        headers = await login(client, 931)
                        cookies = httpx.Cookies(client.cookies)
                    path = "/api/v1/reports/" + candidate.report_id
                    assert (await client.get(path, headers=headers)).status_code == 200
                    assert (
                        await client.post(
                            path + "/presentation", headers=headers, json={}
                        )
                    ).status_code == 404
                    if name == "missing":
                        result = await client.post(
                            path + "/pdf", headers=headers, json={}
                        )
                        assert result.status_code == 200
                        assert not PdfReader(io.BytesIO(result.content)).pages[0].images
                    assert not scenario.calls and values.image_reads == 0
        print("Zero image credentials/dispatch: " + name, flush=True)


class VariantScenario(VisualScenario):
    def wire(self, request):
        result = super().wire(request)
        if request.url.host == "api.igdb.com":
            if self.failure == "malformed":
                return httpx.Response(200, content=b"not-json")
            if self.failure in {"cover", "empty"}:
                value = result.json()[0]
                value.pop("artworks")
                value.pop("screenshots")
                if self.failure == "empty":
                    value.pop("cover")
                return httpx.Response(200, json=[value])
        return result


def variant_report(index, value):
    run_id = UUID(int=500 + index)
    report = value.report.model_copy(
        update={"report_id": "report-" + digest(str(run_id))[:12]}
    )
    value = value.model_copy(update={"report": report})
    markdown = render_joint_markdown(value)
    value = value.model_copy(
        update={
            "markdown": markdown,
            "report": report.model_copy(update={"markdown": markdown}),
        }
    )
    return JointReportExport.model_validate_json(value.model_dump_json()), run_id


async def failure_cases(resources, output, value):
    admin, runtime, _, _, _, _, owners = resources
    before = ledger(admin)
    for index, failure in enumerate(("cover", "empty", "404", "timeout", "malformed")):
        owner = owners[index % 2]
        variant, run_id = variant_report(index, value)
        candidate = seed(admin, owner, variant, run_id)
        config = configuration(owner, candidate)
        adopt(runtime, config)
        values = app_inputs(resources)
        values[VISUAL_KEY] = json.dumps(config.document())
        scenario = VariantScenario(failure=failure, game_id=config.game_id)
        identity = Identity()
        path = "/api/v1/reports/" + candidate.report_id
        with transports(identity, scenario):
            app = create_protected_app(values)
            identity.attach(app)
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as client:
                    headers = await login(client, 931 + index % 2)
                    result = await client.post(path + "/pdf", headers=headers, json={})
                    assert result.status_code == 200, (failure, result.status_code)
                    proof = receipt(result)
                    assert len(proof["images"]) == (1 if failure == "cover" else 0)
                    if failure in {"cover", "empty"}:
                        (output / (failure + ".pdf")).write_bytes(result.content)
                    result = await client.post(
                        path + "/presentation", headers=headers, json={}
                    )
                    assert result.status_code == (200 if failure == "cover" else 404)
                    web_proof = receipt(result)
                    assert web_proof["consumed"] is True
                    assert web_proof["requests"]["twitch_token"] == 1
                    assert web_proof["cleanup"] == "confirmed"
                    assert web_proof["stopped_after"] == (
                        "complete"
                        if failure in {"cover", "empty"}
                        else "metadata"
                        if failure == "malformed"
                        else "cdn"
                    )
                    if failure == "cover":
                        assert result.headers["x-gml-image-kind"] == "cover"
                    assert scenario.calls.count("token") == 2
                    assert scenario.calls.count("revoke") == 2
                    assert scenario.calls.count("cdn") <= 2
                    consumed_calls = list(scenario.calls)
                    cookies = httpx.Cookies(client.cookies)
            rebuilt = create_protected_app(values)
            async with rebuilt.router.lifespan_context(rebuilt):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(rebuilt),
                    base_url=ORIGIN,
                    cookies=cookies,
                ) as client:
                    assert (
                        await client.post(
                            path + "/presentation", headers=headers, json={}
                        )
                    ).status_code == 404
                    assert scenario.calls == consumed_calls
                    assert values.image_reads == 4
            adopt(runtime, config, "close")
        print("Failure/portrait and durable no-retry: " + failure, flush=True)
    assert ledger(admin) == before

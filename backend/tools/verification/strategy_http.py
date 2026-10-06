"""Actual protected HTTP, CSRF, immutable reads, PDF and removal over task PG."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC
from unittest.mock import patch

import httpx
from sqlalchemy import text

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.strategy_presentation import (
    StrategyPresentation,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import ISSUER, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.strategy_cases import prepare
from tools.verification.strategy_fixtures import request_for
from tools.verification.strategy_wire import Wire


async def verify(resources, output):
    admin, runtime, url, roles, receiver, checker, owners = resources
    _, retained, _, document = await asyncio.to_thread(prepare, resources)

    def clock():
        with admin.connect() as c:
            return c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/")]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                dict(
                    trial_id=str(document.trial_id),
                    owner_user_id=str(owners[0]),
                )
            ),
        }
    )
    config = load_bff_application_configuration(values)
    gateway = gateway_for(resources, NEW, absent_first=False)
    headers = []
    for owner, seed in zip(owners, (931, 932), strict=True):
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                dict(o=owner),
            )
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            await asyncio.to_thread(
                issue,
                runtime,
                owner,
                identity,
                seed,
                V2,
                revalidate=gateway.ensure,
                digest=token.session_digest,
            )
        headers.append(
            {
                "Origin": ORIGIN,
                "Sec-Fetch-Site": "same-origin",
                "Cookie": "__Host-gmi_session=" + token.wire_token,
            }
        )

    def deny(_request):
        raise AssertionError("Unexpected external HTTP request.")

    wires = []

    def model(_settings):
        wire = Wire(admin)
        wires.append(wire)
        return wire

    app = create_protected_app(
        values,
        factories=BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(deny),
            management_transport=lambda: httpx.MockTransport(deny),
            joint_transport=lambda _stream: httpx.MockTransport(deny),
            joint_synthetic=True,
            model_client=model,
            utc_clock=clock,
        ),
        controlled_account_activation=True,
    )
    wrapped = RenderFreeIngress(
        app,
        host=ORIGIN.removeprefix("https://"),
        research_mode="joint_trial",
        research_families=("joint_game_evidence",),
    )
    request = request_for(retained, clock())
    report = request.selections[0].report_id
    path = "/api/v1/reports/" + report + "/strategy"
    async with diagnostic_lifespan(app):
        startup_clients = len(wires)
        assert all(not wire.requests for wire in wires)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(wrapped),
            base_url=ORIGIN.replace("https:", "http:"),
        ) as client:
            for header in headers:
                auth = await client.get("/api/v1/session", headers=header)
                assert auth.status_code == 200 and auth.json()["data"]["authenticated"]
                header["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]
            original_path = "/api/v1/reports/" + report
            reopened = await client.get(original_path, headers=headers[0])
            assert reopened.status_code == 200, reopened.text
            assert reopened.json()["data"]["json_export"] == json.loads(retained[0])
            initial = await client.get(path, headers=headers[0])
            assert initial.status_code == 200, initial.text
            assert initial.json()["data"]["state"] == "not_requested"
            assert initial.json()["data"]["execution_available"] is True
            assert len(wires) == startup_clients and all(not w.requests for w in wires)
            other = await client.get(path, headers=headers[1])
            assert other.status_code == 404
            body = dict(request=request.model_dump(mode="json"), prior_attempt=None)
            no_csrf = {k: v for k, v in headers[0].items() if k != "X-GMI-CSRF"}
            denied = await client.post(path, json=body, headers=no_csrf)
            assert denied.status_code == 403 and all(not w.requests for w in wires)
            oversized = await client.post(
                path,
                content=b" " * 16385,
                headers={**headers[0], "Content-Type": "application/json"},
            )
            assert oversized.status_code == 413 and all(not w.requests for w in wires)
            generated = await client.post(path, json=body, headers=headers[0])
            assert generated.status_code == 200, generated.text
            result = generated.json()["data"]
            assert result["state"] == "completed" and result["analysis"] is not None
            reader = StrategyPresentation.model_validate_json(
                json.dumps(result["analysis"])
            )
            assert len(reader.figures) == 2 and len(reader.findings) == 2
            assert len(wires) == startup_clients + 1 and len(wires[-1].requests) == 2
            assert wires[-1].closed == 1
            read = await client.get(path, headers=headers[0])
            assert read.json() == generated.json()
            assert read.headers["Cache-Control"] == "no-store"
            duplicate = await client.post(path, json=body, headers=headers[0])
            assert duplicate.status_code == 503
            assert sum(len(w.requests) for w in wires) == 2
            assert (await client.get(path, headers=headers[0])).json() == read.json()
            pdf_path = "/api/v1/reports/" + report + "/pdf"
            for digest, status in (("invalid", 400), ("none", 503), ("0" * 64, 503)):
                rejected = await client.post(
                    pdf_path,
                    json={},
                    headers={**headers[0], "X-GML-Strategy-SHA256": digest},
                )
                assert rejected.status_code == status, rejected.text
            pdf = await client.post(
                pdf_path,
                json={},
                headers={
                    **headers[0],
                    "X-GML-Strategy-SHA256": reader.analysis_sha256,
                },
            )
            assert pdf.status_code == 200, pdf.text[:200]
            assert pdf.headers["X-GML-Strategy-SHA256"] == reader.analysis_sha256
            assert pdf.content.startswith(b"%PDF-")
            assert sum(len(w.requests) for w in wires) == 2
            (output / "http-strategy.json").write_bytes(generated.content)
            (output / "http-strategy.pdf").write_bytes(pdf.content)
            (output / "http-pdf-receipt.json").write_text(
                json.dumps(
                    dict(
                        bytes=len(pdf.content),
                        sha256=hashlib.sha256(pdf.content).hexdigest(),
                    )
                ),
                encoding="utf-8",
            )
            # Retire a comparator through the actual owner route. Every extension
            # depending on that original disappears; cost receipts survive.
            comparator = request.selections[1].report_id
            deleted = await client.request(
                "DELETE", "/api/v1/reports/" + comparator, json={}, headers=headers[0]
            )
            assert deleted.status_code == 200, deleted.text
            after = await client.get(path, headers=headers[0])
            assert after.status_code == 200 and after.json()["data"]["analysis"] is None
            with admin.connect() as c:
                assert (
                    c.scalar(text("SELECT count(*) FROM gmi.strategy_artifacts")) == 0
                )
                assert c.scalar(text("SELECT count(*) FROM gmi.strategy_attempts")) == 1
                assert (
                    c.scalar(
                        text(
                            "SELECT spent_units FROM "
                            "gmi.research_cost_control WHERE singleton=1"
                        )
                    )
                    == 880
                )
    print(
        "Protected strategic HTTP, CSRF, PDF and comparator retirement PASS", flush=True
    )

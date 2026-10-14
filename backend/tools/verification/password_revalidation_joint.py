"""Reuse the C17 HTTP/collector/PG acceptance with an expiring security lease."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from tests.unit.test_joint_game_evidence import scope
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures, JointSdkMock
from tools.verification.joint_pg_supplement import verify as supplement
from tools.verification.opencritic_pg_flow import GENERATE, values_for
from tools.verification.password_revalidation_cases import CONFIG, issue
from tools.verification.password_revalidation_http import configured_values


class MockModel:
    """Use the established wire assertions without constructing a provider SDK."""

    def __init__(self):
        self.requests = []
        self.background = True
        self.responses = self
        self.closed = False

    def create(self, **request):
        with httpx.Client(
            transport=httpx.MockTransport(self.wire),
            follow_redirects=False,
            trust_env=False,
        ) as client:
            response = client.post("https://api.openai.com/v1/responses", json=request)
            return response.json()

    def wire(self, request):
        return JointSdkMock.wire(self, request)

    def close(self):
        self.closed = True


def verify(
    admin,
    runtime,
    receiver,
    checker,
    gateway,
    owner,
    identity,
    seed,
    expire,
    handler,
    calls,
    passed,
    url,
    roles,
    output,
):
    fixture, model = JointFixtures(), MockModel()
    # PostgreSQL owns manifest admission time; avoid a host/DB clock race.
    with admin.connect() as connection:
        now = connection.execute(text("SELECT clock_timestamp()")).scalar_one()
    selected = scope(STREAMS, at=now)
    manifest = JointIdentityManifest(
        manifest_id=uuid4(),
        scope=selected,
        verified_at=now,
        expires_at=now + timedelta(hours=1),
    )
    grants = tuple(
        JointSourceGrant(
            grant_id=uuid4(),
            owner_user_id=owner,
            provider=provider,
            account_reference="not_applicable"
            if provider in {"wikidata", "steam"}
            else "joint-synthetic-account",
            window_reference=uuid4(),
            starts_at=now - timedelta(seconds=1),
            ends_at=now + timedelta(hours=1),
            scope_sha256=selected.sha256,
            request_limit=40,
            byte_limit=33554432,
            permission_snapshot=JointPermissionSnapshot(
                entitlement="public_no_account"
                if provider in {"wikidata", "steam"}
                else "prepaid_allowance",
                plan="not_applicable"
                if provider in {"wikidata", "steam"}
                else "joint-synthetic-plan",
                approval_reference="synthetic:independent-c17",
                incremental_spend_ceiling=0,
                overage_exposure=False,
                use_versions={
                    stream: "synthetic:use-v1"
                    for stream in STREAMS
                    if ("steam" if stream.startswith("steam_") else stream) == provider
                },
            ),
        )
        for provider in ("igdb", "wikidata", "steam", "opencritic", "itad")
    )
    with Session(runtime.operator_engine) as database:
        configure_joint_registry(
            database,
            JointRegistryConfiguration(
                owner_user_id=owner, manifest=manifest, grants=grants
            ),
        )
        database.commit()
    values = values_for(url, roles, receiver.url, "joint_selected")
    report_model = values["GMI_BFF_REPORT_MODEL"]
    values.update(configured_values(url, roles, receiver, checker))
    values["GMI_BFF_REPORT_MODEL"] = report_model
    values["GMI_BFF_RESEARCH_MODE"] = "joint_selected"
    values["GMI_BFF_IGDB_CLIENT_ID"] = "synthetic-client"
    values["GMI_BFF_IGDB_CLIENT_SECRET"] = "synthetic-secret"
    values["GMI_BFF_ITAD_API_KEY"] = ITAD_KEY
    values["GMI_BFF_RESEARCH_JOINT"] = json.dumps(
        {
            "owner": str(owner),
            "start": (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z"),
            "end": (now + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
            "policy": CURRENT_POLICY_VERSION,
            "joint": {
                "manifest_id": str(manifest.manifest_id),
                "scope": selected.model_dump(mode="json"),
                "configured_streams": list(STREAMS),
            },
        }
    )
    config = load_bff_application_configuration(values)
    assert config is not None
    token = ApplicationSessionTokenCodec(config.session_keys).issue()
    issue(
        runtime,
        owner,
        identity,
        seed,
        V2,
        revalidate=gateway.ensure,
        digest=token.session_digest,
    )
    elapsed = [0.0]
    expired = [False]
    gates = []
    output.mkdir()

    def deny(request):
        raise AssertionError("No real authentication request is allowed.")

    async def run():
        app = create_protected_app(
            values,
            factories=BffApplicationFactories(
                oidc_transport=lambda: httpx.MockTransport(deny),
                management_transport=lambda: httpx.MockTransport(handler),
                joint_transport=fixture.transport,
                joint_synthetic=True,
                model_client=lambda settings: model,
                utc_clock=lambda: datetime.now(UTC),
                monotonic_clock=lambda: elapsed[0],
            ),
            controlled_account_activation=True,
        )
        headers = {
            "Origin": CONFIG.target_origin,
            "Sec-Fetch-Site": "same-origin",
            "Cookie": "__Host-gmi_session=" + token.wire_token,
        }
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=CONFIG.target_origin
            ) as client:
                auth = await client.get("/api/v1/session", headers=headers)
                assert auth.status_code == 200
                headers["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

                async def post(path, body):
                    elapsed[0] += 61
                    supplement_input = body.get("steam_supplement", {})
                    handoff = supplement_input.get("handoff", {})
                    is_submit = handoff.get("handoff_stage") == "submit"
                    before = len(calls)
                    if is_submit and not expired[0]:
                        expire()
                        expired[0] = True
                    response = await client.post(path, headers=headers, json=body)
                    if response.status_code >= 400:
                        # Only safe envelope codes from this fictional verifier.
                        print(path, response.status_code, response.text, flush=True)
                    if is_submit and response.status_code == 200:
                        assert len(calls) > before
                        passed(
                            "c17_actual_submit_refreshes_expired_security_observation"
                        )
                    return response

                root = await post(
                    GENERATE,
                    {
                        "selection": {
                            "igdb_id": 1950,
                            "selected_title": "Clockwork Orchard",
                            "research_object_revision": 1,
                        }
                    },
                )
                if root.status_code != 200:
                    # This verifier contains only fictional, task-owned inputs.
                    print(root.status_code, root.text, flush=True)
                assert root.status_code == 200
                root_id = root.json()["data"]["history_capture"]["report_id"]
                detail = await client.get("/api/v1/reports/" + root_id, headers=headers)
                assert detail.status_code == 200
                originals = {}
                for kind, artifact in detail.json()["data"]["artifacts"].items():
                    download = await client.get(
                        artifact["download_path"], headers=headers
                    )
                    assert download.status_code == 200
                    originals["root:" + kind] = download.content
                from tools.verification.publication_pg_flow import verify as pdf

                await pdf(
                    client,
                    headers,
                    admin,
                    owner,
                    expire,
                    calls,
                    detail.json()["data"],
                    originals,
                    fixture,
                    model,
                    output,
                    passed,
                )
                await supplement(
                    admin,
                    client,
                    post,
                    headers,
                    fixture,
                    model,
                    root_id,
                    originals,
                    output,
                    gates,
                )
                assert expired[0]

    asyncio.run(run())
    for gate in gates:
        passed(gate)

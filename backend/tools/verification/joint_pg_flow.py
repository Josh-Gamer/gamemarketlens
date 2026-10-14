"""Joint root and child through actual protected HTTP, source collectors and PG."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy.orm import Session

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.research_session_policy import V1
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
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
from tools.verification import postgresql_foundation as pg
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_pg_flow import (
    GENERATE,
    RUN,
    configure,
    issue,
    ledger,
    values_for,
)
from tools.verification.password_revalidation_joint import MockModel
from tools.verification.password_session_scenarios import CONFIG


def run_joint_flow(
    admin: Any,
    runtime: Any,
    url: Any,
    roles: Any,
    output: Path,
    gates: list[str],
    *,
    c17: bool = False,
) -> None:
    import asyncio

    from tools.verification.offline_isolation import installed_offline_cli_guards

    suffix = uuid4().hex[:12]
    name, password = "gmi_joint_receiver_" + suffix, "synthetic-receiver-" + suffix
    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE ROLE {name} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
        )
        connection.exec_driver_sql(
            f"GRANT gmi_password_receiver_runtime TO {name} "
            "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
        )
    receiver = url.set(username=name, password=password)
    with installed_offline_cli_guards():
        asyncio.run(
            exercise_joint(admin, runtime, url, roles, receiver, output, gates, c17=c17)
        )


async def exercise_joint(
    admin: Any,
    runtime: Any,
    url: Any,
    roles: Any,
    receiver: Any,
    output: Path,
    gates: list[str],
    *,
    c17: bool = False,
    session_policy: str = V1,
) -> None:
    now = datetime.now(UTC)
    owner, identity = pg._seed_sign_in_identity(
        admin,
        seed=92,
        now=now - timedelta(hours=1),
    )
    configure(runtime, owner)
    fixture = JointFixtures()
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
                approval_reference="synthetic:joint-pg-flow",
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
    with Session(runtime.operator_engine) as session:
        configure_joint_registry(
            session,
            JointRegistryConfiguration(
                owner_user_id=owner,
                manifest=manifest,
                grants=grants,
            ),
        )
        session.commit()
    values = values_for(url, roles, receiver, "joint_selected")
    values.update(
        {
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
            "GMI_BFF_ITAD_API_KEY": ITAD_KEY,
            "GMI_BFF_RESEARCH_JOINT": json.dumps(
                {
                    "owner": str(owner),
                    "start": (now - timedelta(minutes=1))
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "end": (now + timedelta(minutes=30))
                    .isoformat()
                    .replace("+00:00", "Z"),
                    "policy": "r1-luna-6144-v1",
                    "joint": {
                        "manifest_id": str(manifest.manifest_id),
                        "scope": selected.model_dump(mode="json"),
                        "configured_streams": list(STREAMS),
                    },
                }
            ),
        }
    )
    # Use the current repository policy label without a separate fixture alias.
    from game_market_intel.research_reports.controlled_research import (
        CURRENT_POLICY_VERSION,
    )

    profile = json.loads(values["GMI_BFF_RESEARCH_JOINT"])
    profile["policy"] = CURRENT_POLICY_VERSION
    values["GMI_BFF_RESEARCH_JOINT"] = json.dumps(profile)
    values["GMI_BFF_RESEARCH_SESSION_POLICY"] = session_policy
    config = load_bff_application_configuration(values)
    assert config is not None
    token = ApplicationSessionTokenCodec(config.session_keys).issue()
    issue(
        runtime,
        owner,
        identity,
        92,
        token.session_digest,
        session_policy=session_policy,
    )
    headers = {
        "Origin": CONFIG.target_origin,
        "Sec-Fetch-Site": "same-origin",
        "Cookie": "__Host-gmi_session=" + token.wire_token,
    }
    records: dict[str, Any] = {}
    elapsed = [0.0]

    def deny(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unexpected synthetic authentication HTTP request")

    for action in ("root", "child"):
        # Reuse current wire assertions without violating SDK-construction isolation.
        model = MockModel()
        if action == "child":
            fixture.failures["wikidata"] = 503
        factories = BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(deny),
            joint_transport=fixture.transport,
            joint_synthetic=True,
            model_client=lambda _settings: model,
            utc_clock=lambda: datetime.now(UTC),
            monotonic_clock=lambda: elapsed[0],
        )
        app = protected_app.create_protected_app(
            values,
            factories=factories,
            controlled_account_activation=True,
        )
        inventory = sorted(
            (method.upper(), path)
            for path, methods in app.openapi()["paths"].items()
            for method in methods
        )
        (output / (action + "-routes.json")).write_text(
            json.dumps(inventory, indent=2) + "\n", encoding="utf-8"
        )
        assert ("POST", "/api/v1/sessions/revocation-intent") in inventory
        print("configured_joint_route_count=" + str(len(inventory)), flush=True)
        wrapped = RenderFreeIngress(
            app,
            host=CONFIG.target_origin.removeprefix("https://"),
            research_mode="joint_selected",
            research_families=("joint_game_evidence",),
        )
        before = ledger(admin)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(wrapped),
                base_url=CONFIG.target_origin.replace("https:", "http:"),
            ) as client:
                auth = await client.get("/api/v1/session", headers=headers)
                assert auth.status_code == 200 and auth.json()["data"]["authenticated"]
                headers["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

                async def post(path: str, body: dict[str, Any]) -> httpx.Response:
                    elapsed[0] += 61
                    return await client.post(path, headers=headers, json=body)

                if action == "root":
                    response = await post(
                        GENERATE,
                        {
                            "selection": {
                                "igdb_id": 1950,
                                "selected_title": "Clockwork Orchard",
                                "research_object_revision": 1,
                            }
                        },
                    )
                else:
                    intent = await post(
                        "/api/v1/reports/" + records["root"] + "/regeneration-intents",
                        {},
                    )
                    assert intent.status_code == 200, intent.text
                    response = await post(
                        RUN,
                        {
                            "regeneration_intent_id": intent.json()["data"][
                                "regeneration_intent_id"
                            ],
                        },
                    )
                assert response.status_code == 200, response.text
                data = response.json()["data"]
                assert data["history_capture"]["status"] == "saved", data
                rid = data["history_capture"]["report_id"]
                detail = await client.get(
                    data["history_capture"]["detail_path"],
                    headers=headers,
                )
                assert detail.status_code == 200, detail.text
                public = detail.json()["data"]
                exported = public["json_export"]
                assert exported == data["result"]["json_export"]
                assert len(exported["report"]["sections"]) == 14
                acquired = {
                    row["stream"]
                    for row in exported["outcomes"]
                    if row["disposition"] == "acquired"
                }
                assert acquired == set(STREAMS) - (
                    {"wikidata"} if action == "child" else set()
                ), exported["outcomes"]
                assert public["summary"]["report_family"] == "joint_game_evidence"
                assert public["summary"]["parent_report_id"] == (
                    records["root"] if action == "child" else None
                )
                assert exported["descriptor"]["scope"] == selected.model_dump(
                    mode="json",
                )
                for kind, artifact in public["artifacts"].items():
                    download = await client.get(
                        artifact["download_path"],
                        headers=headers,
                    )
                    assert download.status_code == 200
                    assert len(download.content) == artifact["byte_count"]
                    assert (
                        hashlib.sha256(download.content).hexdigest()
                        == artifact["sha256"]
                    )
                    assert b"PRIVATE-REVIEW-AUTHOR" not in download.content
                    assert b"EXCLUDED_CRITIC_RAW_SENTINEL" not in download.content
                    if kind == "json":
                        assert json.loads(download.content) == exported
                    else:
                        assert download.text == exported["markdown"]
                    (output / (action + "." + kind)).write_bytes(download.content)
                    records[action + ":" + kind] = download.content
                if action == "child":
                    original = await client.get(
                        "/api/v1/reports/" + records["root"],
                        headers=headers,
                    )
                    assert original.status_code == 200
                    for kind, artifact in original.json()["data"]["artifacts"].items():
                        download = await client.get(
                            artifact["download_path"],
                            headers=headers,
                        )
                        assert download.content == records["root:" + kind]
                records[action] = rid
                assert len(model.requests) == 2
                after = ledger(admin)
                assert after[0] > before[0] and after[1:3] == (0, 0)
                if action == "root" and c17:
                    from tools.verification.joint_pg_supplement import (
                        verify as verify_supplement,
                    )

                    records["supplement_deleted"] = await verify_supplement(
                        admin,
                        client,
                        post,
                        headers,
                        fixture,
                        model,
                        records["root"],
                        records,
                        output,
                        gates,
                    )
                if action == "child":
                    from tools.verification.joint_pg_capacity import verify

                    records["deleted"] = await verify(
                        admin,
                        client,
                        post,
                        headers,
                        fixture,
                        model,
                        records["root"],
                        selected.model_dump(mode="json"),
                        gates,
                    )
        assert model.closed
        gates.append(
            "joint_" + action + "_protected_PG_save_reopen_two_originals_isolated_wire"
        )
        print(gates[-1] + ": PASS", flush=True)
    (output / "joint_report_receipts.json").write_text(
        json.dumps(
            {
                "root": records["root"],
                "child": records["child"],
                "deleted": records["deleted"],
                "supplement_deleted": records.get("supplement_deleted"),
                "scope_sha256": selected.sha256,
                "mock_source_request_count": len(fixture.requests),
                "real_source_calls": 0,
                "real_model_calls": 0,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

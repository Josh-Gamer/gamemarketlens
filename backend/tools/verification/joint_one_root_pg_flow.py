"""Actual BFF/root/originals and durable duplicate fencing, on task-only PG."""

from __future__ import annotations

import asyncio
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationFactories
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_configuration import (
    ONE_ROOT_APPROVAL,
    ONE_ROOT_CRITIC_GRANT,
    ONE_ROOT_MANIFEST,
    ONE_ROOT_OPERATION,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_one_root_fixtures import (
    HollowKnightFixtures,
    hk_configuration,
    hk_scope,
)
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY
from tools.verification.opencritic_pg_flow import GENERATE, configure, ledger
from tools.verification.password_revalidation_cases import CONFIG, MANAGEMENT, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.password_revalidation_joint import MockModel


def exercise(
    admin,
    runtime,
    url,
    roles,
    receiver,
    checker,
    identity_row,
    scenario,
    output,
    passed,
):
    owner, identity, seed = identity_row
    now = datetime.now(UTC)
    selected = hk_scope(now=now)
    joint = hk_configuration(selected)
    manifest = JointIdentityManifest(
        manifest_id=ONE_ROOT_MANIFEST,
        scope=selected,
        verified_at=now - timedelta(seconds=1),
        expires_at=now + timedelta(minutes=30),
    )
    limits = {
        "igdb": (4, 279552),
        "wikidata": (2, 786432),
        "steam": (5, 3145728),
        "opencritic": (3, 786432),
        "itad": (3, 458752),
    }
    grants = tuple(
        JointSourceGrant(
            grant_id=ONE_ROOT_CRITIC_GRANT if provider == "opencritic" else uuid4(),
            owner_user_id=owner,
            provider=provider,
            account_reference="not_applicable"
            if provider in {"wikidata", "steam"}
            else "synthetic-account",
            window_reference=uuid4(),
            starts_at=now - timedelta(seconds=1),
            ends_at=now + timedelta(minutes=30),
            scope_sha256=selected.sha256,
            request_limit=limits[provider][0],
            byte_limit=limits[provider][1],
            permission_snapshot=JointPermissionSnapshot(
                entitlement="public_no_account"
                if provider in {"wikidata", "steam"}
                else "prepaid_allowance",
                plan="not_applicable"
                if provider in {"wikidata", "steam"}
                else "synthetic-plan",
                approval_reference=ONE_ROOT_APPROVAL,
                incremental_spend_ceiling=0,
                overage_exposure=False,
                use_versions={
                    use.stream: use.version
                    for use in selected.use_versions
                    if ("steam" if use.stream.startswith("steam_") else use.stream)
                    == provider
                },
            ),
        )
        for provider in limits
    )
    with Session(runtime.operator_engine) as database:
        configure_joint_registry(
            database,
            JointRegistryConfiguration(
                owner_user_id=owner, manifest=manifest, grants=grants
            ),
        )
        database.commit()
    # Large synthetic limits prove the UUID fence, not an incidental lack of funds.
    configure(runtime, None)
    configure(runtime, owner)
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_RESEARCH_MODE": "joint_selected",
            "GMI_BFF_REPORT_MODEL": current_cost_policy(synthetic=True).model,
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
            "GMI_BFF_OPENCRITIC_API_KEY": CRITIC_KEY,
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
                    "policy": CURRENT_POLICY_VERSION,
                    "joint": joint.model_dump(mode="json"),
                }
            ),
        }
    )
    configuration = load_bff_application_configuration(values)
    assert configuration is not None
    reset = (now - timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
    security_calls = []

    def handler(request):
        security_calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-joint-management",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                    "scope": "read:users",
                },
            )
        assert request.url.path == "/api/v2/users/auth0|independent-931"
        return httpx.Response(
            200,
            json={
                "user_id": "auth0|independent-931",
                "last_password_reset": reset,
                "identities": [
                    {
                        "provider": "auth0",
                        "connection": MANAGEMENT.connection,
                        "user_id": "independent-931",
                        "isSocial": False,
                    }
                ],
            },
        )

    gateway = PasswordRevalidationGateway(
        SecretStr(values["GMI_BFF_PASSWORD_REVALIDATION_DATABASE_URL"]),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(handler)),
    )
    token = ApplicationSessionTokenCodec(configuration.session_keys).issue()
    request, session = issue(
        runtime,
        owner,
        identity,
        seed,
        V2,
        revalidate=gateway.ensure,
        digest=token.session_digest,
    )
    proof = BusinessSessionAuthorization(
        owner,
        session.session_id,
        request.session_token_hash,
        session.absolute_expires_at,
        session.session_policy_version,
        session.idle_expires_at,
    )
    try:
        if scenario == "success":
            asyncio.run(
                http_flow(admin, values, handler, token, selected, output, passed)
            )
        else:
            cost_fence(runtime, owner, proof, gateway, values, scenario, passed)
        assert security_calls and "GET" in security_calls
        with admin.connect() as connection:
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.research_cost_operations "
                        "WHERE operation_id=:operation"
                    ),
                    {"operation": ONE_ROOT_OPERATION},
                )
                == 1
            )
        (output / "ledger.json").write_text(
            json.dumps({"ledger": ledger(admin)}, indent=2) + "\n", encoding="utf-8"
        )
    finally:
        gateway.close()


def cost_fence(runtime, owner, proof, gateway, values, scenario, passed):
    from game_market_intel.api.bff_joint_config import joint_configuration

    configuration = joint_configuration(values)
    policy = current_cost_policy(synthetic=True)
    barrier = Barrier(2)

    class LostCommitAcknowledgment(PostgresqlAuthenticatedPersistenceUnitOfWork):
        def commit(self):
            super().commit()
            raise RuntimeError("Synthetic commit acknowledgment lost.")

    def attempt(*, lose_ack=False, synchronize=False):
        controlled = ControlledResearchAdmission(
            configuration, lambda: datetime.now(UTC)
        )
        execution = controlled.select(
            owner,
            "joint_game_evidence",
            SelectedIgdbResearchReportRequest(
                igdb_id=14593,
                selected_title="Hollow Knight",
                research_object_revision=1,
            ),
        )
        unit_type = (
            LostCommitAcknowledgment
            if lose_ack
            else PostgresqlAuthenticatedPersistenceUnitOfWork
        )
        costs = ResearchCostAdmission(
            lambda bound_owner: unit_type(
                runtime.factories.authenticated,
                owner_user_id=bound_owner,
                revalidate=gateway.ensure,
            ),
            controlled=controlled,
        ).for_execution(execution)
        if synchronize:
            barrier.wait(timeout=10)
        with authorization_scope(proof):
            try:
                operation = costs.reserve(owner, policy.model)
            except ResearchCostUnavailable:
                return False
            assert operation.operation_id == ONE_ROOT_OPERATION
            costs.close(operation)
            return True

    if scenario == "concurrent":
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(attempt, synchronize=True) for _ in range(2)]
            assert sorted(future.result(timeout=30) for future in futures) == [
                False,
                True,
            ]
        passed("two_concurrent_reservations_exactly_one_winner")
    else:
        assert attempt(lose_ack=True) is False
        passed("lost_commit_acknowledgment_never_returns_executable_operation")
    assert attempt() is False
    assert attempt() is False
    passed("rebuilt_controlled_and_cost_owners_never_replace_or_reuse_operation")


async def http_flow(admin, values, handler, token, selected, output, passed):
    fixture = HollowKnightFixtures()
    models = []
    elapsed = [0.0]
    root = {}
    first_source_calls = None

    def model_client(settings):
        model = MockModel()
        models.append(model)
        return model

    def deny(request):
        raise AssertionError("Real OIDC is unavailable in this verifier.")

    for attempt in range(2):
        app = create_protected_app(
            values,
            factories=BffApplicationFactories(
                oidc_transport=lambda: httpx.MockTransport(deny),
                management_transport=lambda: httpx.MockTransport(handler),
                joint_transport=fixture.transport,
                joint_synthetic=True,
                model_client=model_client,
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
                elapsed[0] += 61
                response = await client.post(
                    GENERATE,
                    headers=headers,
                    json={
                        "selection": {
                            "igdb_id": 14593,
                            "selected_title": "Hollow Knight",
                            "research_object_revision": 1,
                        },
                    },
                )
                if attempt:
                    assert response.status_code == 503
                    assert len(fixture.requests) == first_source_calls
                    assert sum(len(model.requests) for model in models) == 2
                    passed("rebuilt_BFF_rejects_second_generate_before_any_provider")
                    continue
                assert response.status_code == 200
                first_source_calls = len(fixture.requests)
                assert first_source_calls <= 17
                data = response.json()["data"]
                assert data["history_capture"]["status"] == "saved"
                rid = data["history_capture"]["report_id"]
                detail = await client.get("/api/v1/reports/" + rid, headers=headers)
                assert detail.status_code == 200
                public = detail.json()["data"]
                exported = public["json_export"]
                assert exported == data["result"]["json_export"]
                assert public["summary"]["parent_report_id"] is None
                assert public["summary"]["root_report_id"] == rid
                assert public["summary"]["generation_number"] == 0
                assert exported["descriptor"]["scope"] == selected.model_dump(
                    mode="json"
                )
                assert {
                    row["stream"]
                    for row in exported["outcomes"]
                    if row["disposition"] == "acquired"
                } == set(STREAMS)
                assert (
                    exported["critic_evidence"]["projection"]["coverage"] == "partial"
                )
                assert len(exported["report"]["sections"]) == 14
                for kind, artifact in public["artifacts"].items():
                    response = await client.get(
                        artifact["download_path"], headers=headers
                    )
                    assert response.status_code == 200
                    assert len(response.content) == artifact["byte_count"]
                    assert (
                        hashlib.sha256(response.content).hexdigest()
                        == artifact["sha256"]
                    )
                    assert response.content.endswith(b"\n")
                    if kind == "json":
                        assert json.loads(response.content) == exported
                    else:
                        assert response.text == exported["markdown"]
                    root[kind] = artifact["sha256"]
                elapsed[0] += 61
                child = await client.post(
                    "/api/v1/reports/" + rid + "/regeneration-intents",
                    headers=headers,
                    json={},
                )
                assert child.status_code == 409
                assert child.json()["errors"][0]["code"] == "continuation_unavailable"
                assert len(fixture.requests) == first_source_calls
                assert sum(len(model.requests) for model in models) == 2
                passed(
                    "six_real_collectors_two_mock_stages_root_reopen_originals_child_denied"
                )
    spent, held, active, count = ledger(admin)
    assert spent > 0 and held == active == 0 and count == 1
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.automatic_reports")) == 1
        )
    (output / "original-hashes.json").write_text(
        json.dumps(root, indent=2) + "\n", encoding="utf-8"
    )
    passed("one_durable_operation_settled_and_closed_no_second_report")

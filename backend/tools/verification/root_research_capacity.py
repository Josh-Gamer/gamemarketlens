"""Three actual protected root requests over fresh restricted task PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from threading import Event, Lock
from unittest.mock import patch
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
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_trial_configuration import (
    NativeArmDocument,
    arm_research_trial,
)
from tests.unit.test_private_research_identity import Wiki
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.itad_fixtures import KEY
from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.password_revalidation_cases import ISSUER, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.private_visual_schedule_pg import verify as bootstrap
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH, TrialFixtures

BACKEND = Path(__file__).resolve().parents[2]


def prepare(resources):
    admin, runtime, url, roles, receiver, checker, owners = resources
    sources = []
    for provider in ("igdb", "wikidata", "steam", "opencritic", "itad"):
        public = provider in {"wikidata", "steam"}
        sources.append(
            dict(
                provider=provider,
                account_reference="not_applicable"
                if public
                else "synthetic:" + provider,
                permission_snapshot=dict(
                    entitlement="public_no_account" if public else "free_allowance",
                    plan="not_applicable" if public else "synthetic:free",
                    approval_reference="synthetic:root-capacity",
                    incremental_spend_ceiling=0,
                    overage_exposure=False,
                    use_versions={
                        stream: "synthetic:root-capacity"
                        for stream in STREAMS
                        if ("steam" if stream.startswith("steam_") else stream)
                        == provider
                    },
                ),
                request_limit=1000,
                byte_limit=100000000,
            )
        )
    document = NativeArmDocument.model_validate(
        dict(
            trial_id=uuid4(),
            owner_user_id=owners[0],
            sources=tuple(sources),
            use_versions=tuple(
                dict(
                    stream=stream,
                    version="synthetic:root-capacity",
                    storage=True,
                    model_text=True,
                    model_metrics=True,
                    display=True,
                    export=True,
                )
                for stream in STREAMS
            ),
        )
    )
    policy = current_cost_policy(synthetic=True)
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, policy, limit=2_000_000_000, concurrent=2, enabled=False
        )
        for owner in owners:
            configure_synthetic_cost(
                session,
                policy,
                limit=2_000_000_000,
                concurrent=2,
                enabled=False,
                owner=owner,
                owner_limit=2_000_000_000,
                owner_concurrent=1,
                eligible=False,
            )
        arm_research_trial(session, document)
        session.commit()
    end = datetime.now(UTC) - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials SET starts_at=:s,ends_at=:e,"
                "retention_until=:r WHERE trial_id=:t"
            ),
            dict(
                s=end - timedelta(days=1),
                e=end,
                r=end + timedelta(days=7),
                t=document.trial_id,
            ),
        )
    with runtime.operator_engine.begin() as c:
        for owner in owners:
            assert (
                c.scalar(
                    text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                    dict(t=document.trial_id, u=owner),
                )["outcome"]
                == "authorized"
            )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(
            CONFIGURE,
            dict(
                digest=digest,
                active=2,
                unresolved=3,
                held=2_000_000_000,
            ),
        )
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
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
            "GMI_BFF_IGDB_CLIENT_ID": "synthetic-client",
            "GMI_BFF_IGDB_CLIENT_SECRET": "synthetic-secret",
            "GMI_BFF_OPENCRITIC_API_KEY": "synthetic-critic-key",
            "GMI_BFF_ITAD_API_KEY": KEY,
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                dict(
                    version="private-research-v2",
                    trial_id=str(document.trial_id),
                    owner_user_id=str(owners[0]),
                )
            ),
        }
    )
    config = load_bff_application_configuration(values)
    gateway = gateway_for(resources, NEW, absent_first=False)
    headers = []
    for index, owner in enumerate(owners):
        seed = 931 + index
        with admin.begin() as c:
            identity = c.scalar(
                text(
                    "UPDATE gmi.external_identities SET subject=:s "
                    "WHERE user_id=:u RETURNING external_identity_id"
                ),
                dict(s="auth0|independent-" + str(seed), u=owner),
            )
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            issue(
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
    return values, headers


async def verify(resources, output):
    admin, *_ = resources
    values, headers = await asyncio.to_thread(prepare, resources)
    fixture, release, lock = TrialFixtures(), Event(), Lock()
    active = peak = 0
    operations = set()

    class BlockingModel(JointSdkMock):
        def create(self, **request):
            nonlocal active, peak
            metadata = request["metadata"]
            with lock:
                active += 1
                peak = max(peak, active)
                operations.add(metadata["gml_operation_id"])
            try:
                if not release.wait(25):
                    raise TimeoutError("Synthetic root release did not arrive.")
                result = super().create(**request)
                result["id"] = "resp_" + uuid4().hex
                result["metadata"] = metadata
                return result
            finally:
                with lock:
                    active -= 1

    model = BlockingModel(background=True)

    def deny(_request):
        raise AssertionError("Unexpected external or authentication IO.")

    factories = BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(deny),
        management_transport=lambda: httpx.MockTransport(deny),
        wikidata_identity=partial(Wiki, "igdb"),
        igdb_transport=lambda: HttpxIgdbIdentityTransport(
            transport=fixture.transport("igdb")
        ),
        joint_transport=fixture.transport,
        joint_synthetic=True,
        model_client=lambda _settings: model,
    )
    app = create_protected_app(
        values, factories=factories, controlled_account_activation=True
    )

    def counts():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT (SELECT active_count FROM gmi.research_cost_control),"
                        "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting'),"
                        "(SELECT held_units FROM gmi.research_cost_control)"
                    )
                ).one()
            )

    async with diagnostic_lifespan(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as client:
            for h in headers:
                auth = await client.get("/api/v1/session", headers=h)
                assert auth.status_code == 200 and auth.json()["data"]["authenticated"]
                h["X-GMI-CSRF"] = auth.json()["data"]["csrf_token"]

            async def post(path, body, index):
                with patch(
                    "game_market_intel.api.bff_direct_research_http."
                    "diagnostic_research_failure",
                    traceback.print_exception,
                ):
                    return await client.post(path, headers=headers[index], json=body)

            found = await asyncio.gather(
                *(
                    post(
                        SEARCH, {"game_name": "Clockwork Orchard", "language": "en"}, i
                    )
                    for i in range(3)
                )
            )
            assert [r.status_code for r in found] == [200, 200, 200], [
                r.text for r in found
            ]
            prepared = await asyncio.gather(
                *(
                    post(
                        PREPARE,
                        dict(
                            igdb_id=1950,
                            selected_title="Clockwork Orchard",
                            language="en",
                            wikidata_qid="Q42",
                        ),
                        i,
                    )
                    for i in range(3)
                )
            )
            assert [r.status_code for r in prepared] == [200, 200, 200], [
                r.text for r in prepared
            ]
            selections = [r.json()["data"]["selection"] for r in prepared]
            assert len({json.dumps(s, sort_keys=True) for s in selections}) == 3
            pending = [
                asyncio.create_task(post(GENERATE, {"selection": s}, i))
                for i, s in enumerate(selections)
            ]
            try:
                deadline = time.monotonic() + 15
                while counts()[:2] != (2, 1) or len(operations) != 2:
                    assert time.monotonic() < deadline, counts()
                    assert not any(t.done() for t in pending), [
                        t.result().text for t in pending if t.done()
                    ]
                    await asyncio.sleep(0.05)
                assert peak == 2
                with admin.begin() as c:
                    c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
                    c.exec_driver_sql(
                        "SELECT 1 FROM gmi.research_cost_control FOR UPDATE NOWAIT"
                    )
                reads = await asyncio.gather(
                    *(client.get("/api/v1/reports", headers=h) for h in headers)
                )
                assert [r.status_code for r in reads] == [200, 200, 200]
                release.set()
                replies = await asyncio.wait_for(asyncio.gather(*pending), 30)
                assert [r.status_code for r in replies] == [200, 200, 200], [
                    r.text for r in replies
                ]
                saved = []
                for index, reply in enumerate(replies):
                    capture = reply.json()["data"]["history_capture"]
                    assert capture["status"] == "saved"
                    saved.append(capture["report_id"])
                    path = "/api/v1/reports/" + saved[-1]
                    reopened = await client.get(path, headers=headers[index])
                    assert reopened.status_code == 200
                    foreign = await client.get(path, headers=headers[(index + 1) % 3])
                    assert foreign.status_code == 404
                assert len(set(saved)) == 3 and len(operations) == 3
                assert len(model.requests) == 6 and counts() == (0, 0, 0)
            finally:
                release.set()
                await asyncio.gather(*pending, return_exceptions=True)
    result = dict(
        simultaneous_searches=3,
        simultaneous_preparations=3,
        wikidata_binding_branch=True,
        successful_root_reports=3,
        maximum_model_overlap=peak,
        third_waited=True,
        saved_reopened=3,
        cross_owner_reads_denied=3,
        held_and_active_released=True,
        real_provider_calls=0,
        real_model_calls=0,
        production_sql=0,
        scope="local protected ASGI, six synthetic streams, restricted PostgreSQL",
        hosted_acceptance="NOT_TESTED",
    )
    (output / "root-results.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.root_research_capacity",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    args.output.mkdir(parents=True)
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        bootstrap(resources, args.output / "schema", catalog_only=True)
        asyncio.run(verify(resources, args.output))


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        if error.__context__ is not None:
            raise error.__context__ from error
        raise

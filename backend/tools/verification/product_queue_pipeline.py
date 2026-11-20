"""Protected queue HTTP/worker on SC39 or compatible SC43, no live providers."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import traceback
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import make_url, text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    REVISION as MODEL_CAPACITY_REVISION,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_model_capacity_catalog,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    CONTRACT as NEWS_CONTRACT,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    REVISION as NEWS_REVISION,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    admit_news_catalog,
)
from game_market_intel.storage.postgresql.product_queue_catalog import (
    CONTRACT,
    REVISION,
    admit_product_queue_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_pipeline_fixture import (
    Sources,
    activate,
    qualify_with_adoption,
)
from tools.verification.competition_pipeline_fixture import install
from tools.verification.daily_product_pipeline_setup import (
    configure_local_cost,
    mock_source_sockets,
    prepare,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.product_job_endpoint_cases import CONFIGURE
from tools.verification.product_queue_continuations import verify as continuations
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE, SEARCH

BACKEND = Path(__file__).resolve().parents[2]


def prepare_queue(
    resources,
    output,
    *,
    values_sink=None,
    capacity_accounts=None,
    model_capacity=False,
    news_product=False,
    commercial_product=False,
    official_web=False,
    verified_web_receipts=False,
    continuing_web=False,
    accounting_wait=False,
    wait_verification=False,
    news_recovery=False,
    strategic_wait=False,
    event_semantics=False,
    commercial_regeneration=False,
    root_wait=False,
    model_followup=False,
    wikidata_fixture=None,
):
    assert type(news_product) is bool and type(commercial_product) is bool
    assert type(official_web) is bool and (not official_web or commercial_product)
    assert type(verified_web_receipts) is bool
    assert not verified_web_receipts or official_web
    assert type(continuing_web) is bool and (not continuing_web or official_web)
    assert type(accounting_wait) is bool and (not accounting_wait or continuing_web)
    assert type(wait_verification) is bool and (
        not wait_verification or accounting_wait
    )
    assert type(news_recovery) is bool and (not news_recovery or wait_verification)
    assert type(strategic_wait) is bool and (not strategic_wait or news_recovery)
    assert type(event_semantics) is bool and (not event_semantics or strategic_wait)
    assert type(commercial_regeneration) is bool and (
        not commercial_regeneration or event_semantics
    )
    assert type(root_wait) is bool and (not root_wait or commercial_regeneration)
    assert not ((news_product or commercial_product) and model_capacity)
    install(resources, output)
    admin, runtime, url, roles, *_, owners = resources
    sources = Sources()
    app, headers, fixtures, observations, clients, _faults = prepare(
        resources,
        source_fixture=sources,
        discovery_wikidata=True,
        source_streams=("igdb", "wikidata", "steam_store", "itad"),
        session_policy=V3,
        browser_revalidation=wait_verification,
        all_accounts=True,
        product_queue=True,
        values_sink=values_sink,
        capacity_accounts=capacity_accounts,
        commercial_product=commercial_product,
        official_web=official_web,
        official_web_receipts=sources if verified_web_receipts else None,
        accounting_wait=accounting_wait,
        wikidata_fixture=wikidata_fixture,
    )
    activate(resources, continuing=True, ordinary=True, timing=True, semantic=True)

    def cost(enabled):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session,
                calibrated_cost_policy(),
                limit=10_000_000_000,
                concurrent=2,
                enabled=enabled,
            )
            session.commit()

    cost(False)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            if commercial_product:
                from game_market_intel.storage.postgresql import (
                    commercial_product_catalog as commercial,
                )

            if official_web:
                from game_market_intel.storage.postgresql import event_product_catalog

            if continuing_web:
                from game_market_intel.storage.postgresql import (
                    continuing_web_allowance_catalog as continuing,
                )

            if accounting_wait:
                from game_market_intel.storage.postgresql import (
                    official_web_wait_catalog as wait,
                )

            if wait_verification:
                from game_market_intel.storage.postgresql import (
                    wait_verification_catalog as refresh,
                )

            if news_recovery:
                from game_market_intel.storage.postgresql import (
                    news_recovery_catalog as recovery,
                )

            if strategic_wait:
                from game_market_intel.storage.postgresql import (
                    strategic_wait_catalog as strategic,
                )

            if event_semantics:
                from game_market_intel.storage.postgresql import (
                    event_semantic_catalog as semantic,
                )

            if commercial_regeneration:
                from game_market_intel.storage.postgresql import (
                    commercial_regeneration_catalog as regeneration,
                )

            if root_wait:
                from game_market_intel.storage.postgresql import root_wait_catalog

            if model_followup:
                from game_market_intel.storage.postgresql import model_followup_catalog

            revision = (
                model_followup_catalog.REVISION
                if model_followup
                else root_wait_catalog.REVISION
                if root_wait
                else regeneration.REVISION
                if commercial_regeneration
                else semantic.REVISION
                if event_semantics
                else strategic.REVISION
                if strategic_wait
                else recovery.REVISION
                if news_recovery
                else refresh.REVISION
                if wait_verification
                else wait.REVISION
                if accounting_wait
                else continuing.REVISION
                if continuing_web
                else event_product_catalog.REVISION
                if official_web
                else commercial.REVISION
                if commercial_product
                else NEWS_REVISION
                if news_product
                else MODEL_CAPACITY_REVISION
                if model_capacity
                else REVISION
            )
            pg._run_alembic(connection, "upgrade", revision)
            if model_followup:
                model_followup_catalog.admit_followup_catalog(connection)
            elif root_wait:
                root_wait_catalog.admit_root_wait_catalog(connection)
            elif commercial_regeneration:
                regeneration.admit_commercial_regeneration_catalog(connection)
            elif event_semantics:
                semantic.admit_event_semantic_catalog(connection)
            elif strategic_wait:
                strategic.admit_strategic_wait_catalog(connection)
            elif news_recovery:
                recovery.admit_news_recovery_catalog(connection)
            elif wait_verification:
                refresh.admit_wait_verification_catalog(connection)
            elif accounting_wait:
                wait.admit_web_wait_catalog(connection)
            elif continuing_web:
                continuing.admit_continuing_web_catalog(connection)
            elif official_web:
                event_product_catalog.admit_event_catalog(connection)
            elif commercial_product:
                commercial.admit_commercial_catalog(connection)
            elif news_product:
                admit_news_catalog(connection)
            elif model_capacity:
                admit_model_capacity_catalog(connection)
            else:
                admit_product_queue_catalog(connection)
    finally:
        migration.dispose()
    qualify_with_adoption(resources, enabled=True, admission_enabled=False)
    cost(True)
    control = dict(
        revision=2,
        accepting=True,
        claiming=False,
        maximum_nonterminal=20,
        maximum_progress=2,
        accepted_per_minute=20,
        accepted_per_owner_minute=3,
        wait_seconds=1800,
        lease_seconds=30,
        recovery_batch=10,
    )

    def configure():
        with runtime.operator_engine.begin() as connection:
            value = connection.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=control["revision"] - 1,
                    value=json.dumps(control),
                ),
            )
            assert value == control

    configure()

    def counts():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.daily_product_attempts),"
                        "(SELECT count(*) FROM gmi.automatic_research_plans) "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            ) + (len(observations),)

    return app, headers, fixtures, observations, clients, control, configure, counts


def prepare_reauthentication(resources, values, *, owner_index=0):
    """A fictional fresh session for the exact account used by the driver."""
    from game_market_intel.api.bff_application_config import (
        load_bff_application_configuration,
    )
    from game_market_intel.authentication.session_security import (
        ApplicationSessionTokenCodec,
    )
    from tools.verification.issuer_cutover_pg import NEW, gateway_for
    from tools.verification.password_revalidation_cases import issue

    admin, runtime, _url, _roles, *_, owners = resources
    assert owner_index in (0, 1)
    owner, seed = owners[owner_index], 931 + owner_index
    config = load_bff_application_configuration(values)
    assert config is not None
    token = ApplicationSessionTokenCodec(config.session_keys).issue()
    with admin.connect() as c:
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:o"
            ),
            dict(o=owner),
        )
    gateway = gateway_for(resources, NEW, absent_first=False)
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        issue(
            runtime,
            owner,
            identity,
            seed,
            V3,
            revalidate=gateway.ensure,
            digest=token.session_digest,
        )
    return {
        "Origin": ORIGIN,
        "Sec-Fetch-Site": "same-origin",
        "Cookie": "__Host-gmi_session=" + token.wire_token,
    }


def prepare_server_fixture(
    resources,
    output,
    *,
    capacity_accounts=None,
    model_capacity=False,
    model_slots=2,
    news_product=False,
    commercial_product=False,
):
    from tools.verification.issuer_cutover_pg import NEW

    assert not (news_product and commercial_product)
    source_type, activate = Sources, None
    if news_product:
        from tools.verification.c_product_pipeline_fixture import (
            NewsSources,
            activate_news,
        )

        source_type, activate = NewsSources, activate_news
    if commercial_product:
        from tools.verification.commercial_product_pipeline_fixture import (
            CommercialSources,
            activate_commercial,
        )

        source_type, activate = CommercialSources, activate_commercial
    if activate is not None:
        assert capacity_accounts is None and not model_capacity and model_slots == 2
    values = []
    with patch("tools.verification.product_queue_pipeline.Sources", source_type):
        _, headers, *_ = prepare_queue(
            resources,
            output,
            values_sink=values,
            capacity_accounts=capacity_accounts,
            model_capacity=model_capacity,
            news_product=news_product,
            commercial_product=commercial_product,
        )
    if activate is not None:
        activate(resources)
    if capacity_accounts is not None:
        from tools.verification.product_queue_load_fixture import add_accounts

        add_accounts(resources, values[0], headers, capacity_accounts)
    admin, runtime, url, _roles, *_, owners = resources
    suffix = url.database.removeprefix("gmi_g16w_")
    assert model_slots in (2, 4) and (model_slots == 2 or model_capacity)
    if model_slots == 4:
        from tools.verification.product_queue_load_fixture import (
            configure_model_candidate,
        )

        candidate = configure_model_candidate(
            admin, runtime.operator_engine, suffix, model_slots
        )
        with (output / "model-control.json").open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(candidate, indent=2) + "\n")
    assert len(values) == 1
    server_values = {
        key: make_url(value).set(port=5432).render_as_string(hide_password=False)
        if key.endswith("_DATABASE_URL")
        else value
        for key, value in values[0].items()
    }
    with admin.connect() as connection:
        password_profiles = [
            list(row)
            for row in connection.execute(
                text(
                    "SELECT i.subject,o.observation_kind,s.reset_text "
                    "FROM gmi.external_identities i "
                    "JOIN gmi.password_revalidation_observations o "
                    "ON o.external_identity_id=i.external_identity_id "
                    "LEFT JOIN gmi.owner_password_security s "
                    "ON s.owner_user_id=i.user_id "
                    "WHERE i.issuer=:issuer ORDER BY i.subject LIMIT 101"
                ),
                dict(issuer=NEW),
            )
        ]
    fixture = dict(
        scope="task-owned-offline-queue-server-v1",
        suffix=suffix,
        password_profiles=password_profiles,
        values=server_values,
        admin_url=url.set(port=5432).render_as_string(hide_password=False),
    )
    driver = dict(
        scope="task-owned-offline-queue-driver-v1",
        suffix=suffix,
        headers=headers,
        owners=[str(owner) for owner in owners],
        reauth_headers=prepare_reauthentication(
            resources, values[0], owner_index=1 if commercial_product else 0
        ),
        admin_url=admin.url.set(port=5432).render_as_string(hide_password=False),
        operator_url=runtime.operator_engine.url.set(port=5432).render_as_string(
            hide_password=False
        ),
    )
    for name, value in (
        ("server-fixture.json", fixture),
        ("driver-fixture.json", driver),
    ):
        with (output / name).open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2) + "\n")
    print("Fictional Linux server and driver fixtures prepared.", flush=True)


def verify(resources, output, *, news_product=False):
    admin, runtime, _url, _roles, *_, owners = resources
    app, headers, fixtures, observations, clients, control, configure, counts = (
        prepare_queue(resources, output, news_product=news_product)
    )
    results = []

    async def run():
        async with diagnostic_lifespan(app):
            with admin.connect() as connection:
                version = connection.scalar(
                    text("SELECT gmi.security_contract_version()")
                )
                assert version == (NEWS_CONTRACT if news_product else CONTRACT)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                for owner_headers in headers:
                    response = await client.get(
                        "/api/v1/session", headers=owner_headers
                    )
                    assert response.status_code == 200, response.status_code
                    owner_headers["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                # Retire fictional bootstrap reports through the normal owner API.
                for index, owner in enumerate(owners):
                    with admin.connect() as connection:
                        seeded = tuple(
                            connection.scalars(
                                text(
                                    "SELECT report_id FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:o "
                                    "AND lifecycle_state='active'"
                                ),
                                dict(o=owner),
                            )
                        )
                    for report in seeded:
                        deleted = await client.request(
                            "DELETE",
                            "/api/v1/reports/" + report,
                            headers=headers[index],
                            json={},
                        )
                        assert deleted.status_code == 200, deleted.status_code
                found = await client.post(
                    SEARCH,
                    headers=headers[1],
                    json=dict(game_name="Clockwork Orchard", language="en"),
                )
                assert found.status_code == 200, found.status_code
                prepared = await client.post(
                    PREPARE,
                    headers=headers[1],
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert prepared.status_code == 200, prepared.status_code
                body = dict(
                    selection=prepared.json()["data"]["selection"],
                    report_language="en",
                )
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                before = counts()
                accepted = await client.post(GENERATE, headers=owned, json=body)
                assert accepted.status_code == 202, accepted.json().get("errors")
                assert accepted.json()["data"]["state"] == "queued"
                assert counts() == before, (
                    "Acceptance must not start stages, plans or daily attempts."
                )
                replay = await client.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 202
                assert replay.json()["data"] == accepted.json()["data"]
                assert counts() == before
                foreign = await client.get(path, headers=headers[0])
                assert foreign.status_code == 404
                listing = await client.get(
                    "/api/v1/research-products", headers=headers[1]
                )
                assert listing.status_code == 200
                assert listing.json()["data"]["available"]
                assert [
                    row["request_id"] for row in listing.json()["data"]["jobs"]
                ] == [str(identity)]
                results.append(
                    "ordinary HTTP acceptance/replay/list; no inline work; "
                    "foreign task hidden"
                )
            # End the HTTP connection before starting the independent worker.
            control.update(revision=3, claiming=True)
            configure()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as reopened:
                seen = []
                async with asyncio.timeout(60):
                    while True:
                        response = await reopened.get(path, headers=headers[1])
                        assert response.status_code in (200, 202), response.status_code
                        job = response.json()["data"]
                        seen.append((job["state"], job["phase"]))
                        if response.status_code == 200:
                            break
                        await asyncio.sleep(1)
                assert job["state"] == "completed", (
                    job["state"],
                    seen[-10:],
                    observations,
                )
                report = job["report_id"]
                with admin.connect() as connection:
                    raw = connection.scalar(
                        text(
                            "SELECT state FROM gmi.daily_product_attempts "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    )
                    attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                    terminal = connection.execute(
                        text(
                            "SELECT command_content IS NULL,quote_content IS NULL,"
                            "credential_digest IS NULL,reservation_pending,"
                            "worker_id IS NULL FROM gmi.product_jobs "
                            "WHERE owner_user_id=:o AND request_id=:a"
                        ),
                        dict(o=owners[1], a=identity),
                    ).one()
                assert attempt.closed_at is not None and attempt.successful_report
                assert attempt.original is not None
                assert attempt.original.report_id == report and attempt.held_units == 0
                assert [stage.stage for stage in attempt.stages] == [
                    "extraction",
                    "synthesis",
                    "strategic_synthesis",
                    "strategic_review",
                    "language",
                ]
                assert all(stage.state == "settled" for stage in attempt.stages[:-1])
                assert attempt.stages[-1].state in {"settled", "native_language"}
                assert tuple(terminal) == (True, True, True, False, True)
                assert counts()[2] == 0 and counts()[3:5] == (
                    before[3] + 1,
                    before[4] + 1,
                )
                detail = await reopened.get(
                    "/api/v1/reports/" + report, headers=headers[1]
                )
                assert detail.status_code == 200, detail.status_code
                hidden = await reopened.get(
                    "/api/v1/reports/" + report, headers=headers[0]
                )
                assert hidden.status_code == 404
                finished_counts = counts()
                replay = await reopened.post(GENERATE, headers=owned, json=body)
                assert replay.status_code == 200 and replay.json()["data"] == job
                assert counts() == finished_counts
                results.append(
                    "disconnected ASGI client survives; worker saves full A/B; "
                    "one attempt; "
                    "released risk/slot; purged input; exact terminal replay"
                )
                strategy_before = await reopened.get(
                    "/api/v1/reports/" + report + "/strategy", headers=headers[1]
                )
                assert strategy_before.status_code == 200
                strategic = strategy_before.json()["data"]
                assert strategic["state"] == "completed"
                prior_strategy = strategic["attempt_id"]
                original_hash = attempt.original.content_sha256
            # Exercise the separately configured legacy saved-strategy entry.
            # Normal A/B above required no per-owner strategy enrollment.
            with admin.connect() as connection:
                raw_plan = connection.scalar(
                    text(
                        "SELECT plan FROM gmi.strategy_control WHERE owner_user_id=:o"
                    ),
                    dict(o=owners[0]),
                )
            extension_plan = StrategyPlan.model_validate_json(json.dumps(raw_plan))
            extension_plan = extension_plan.model_copy(
                update={"owner_user_id": owners[1]}
            )
            with runtime.operator_engine.begin() as connection:
                assert connection.scalar(
                    text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
                    dict(o=owners[1], p=extension_plan.model_dump_json()),
                )
            # Each standalone action receives its own product request. Internal
            # report stages above retained the original single product identity.
            for kind in ("translation", "strategy"):
                control.update(revision=control["revision"] + 1, claiming=False)
                configure()
                identity = uuid4()
                owned = dict(headers[1], **{"Idempotency-Key": str(identity)})
                path = "/api/v1/research-products/" + str(identity)
                endpoint = "/api/v1/reports/" + report + "/" + kind
                body = dict(mode="add", prior_attempt=None)
                if kind == "translation":
                    endpoint += "?language=zh-CN"
                else:
                    body = dict(
                        prior_attempt=prior_strategy,
                        request=dict(
                            purpose="Synthetic saved-report strategy",
                            platform="Windows",
                            region="US",
                            as_of=datetime.now(UTC).isoformat(),
                            selections=[
                                dict(
                                    report_id=report,
                                    original_sha256=original_hash,
                                    role="target",
                                    selection_reason="Synthetic target",
                                )
                            ],
                        ),
                    )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as submitter:
                    before_extension = counts()
                    accepted = await submitter.post(endpoint, headers=owned, json=body)
                    assert accepted.status_code == 202, accepted.json().get("errors")
                    assert accepted.json()["data"]["state"] == "queued"
                    assert counts() == before_extension
                control.update(revision=control["revision"] + 1, claiming=True)
                configure()
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as observer:
                    async with asyncio.timeout(60):
                        while True:
                            response = await observer.get(path, headers=headers[1])
                            assert response.status_code in (200, 202), (
                                response.status_code
                            )
                            extended = response.json()["data"]
                            if response.status_code == 200:
                                break
                            await asyncio.sleep(1)
                    assert extended["state"] == "completed", (
                        kind,
                        extended,
                        observations,
                    )
                    assert extended["report_id"] == report
                    with admin.connect() as connection:
                        raw = connection.scalar(
                            text(
                                "SELECT state FROM gmi.daily_product_attempts "
                                "WHERE owner_user_id=:o AND attempt_id=:a"
                            ),
                            dict(o=owners[1], a=identity),
                        )
                    extension = ProductAttempt.model_validate_json(json.dumps(raw))
                    assert extension.kind == kind and extension.result is not None
                    assert not extension.successful_report and extension.held_units == 0
                    assert all(stage.state == "settled" for stage in extension.stages)
                    assert counts()[2] == 0
                    assert counts()[3:5] == (
                        before_extension[3] + 1,
                        before_extension[4],
                    )
                    completed_counts = counts()
                    replay = await observer.post(endpoint, headers=owned, json=body)
                    assert replay.status_code == 200
                    assert replay.json()["data"] == extended
                    assert counts() == completed_counts
                    foreign = await observer.get(path, headers=headers[0])
                    assert foreign.status_code == 404
                results.append(
                    kind + " standalone acceptance/worker/completion/replay; "
                    "one separate attempt, no extra report success, owner isolation"
                )
            results.extend(
                await continuations(
                    resources,
                    app,
                    headers,
                    fixtures,
                    prepared.json()["data"]["selection"],
                    report,
                    counts,
                    control,
                    configure,
                )
            )

    operation = BffProductJobOperation.__call__
    command = CompetitionCollectionAccounting._command

    def observe_command(self, *args, **kwargs):
        try:
            return command(self, *args, **kwargs)
        except BaseException as error:
            frames = [
                (Path(f.filename).name, f.lineno, f.name)
                for f in traceback.extract_tb(error.__traceback__)
            ]
            print(
                json.dumps(
                    dict(
                        source_action=args[0], error=type(error).__name__, frames=frames
                    )
                ),
                flush=True,
            )
            raise

    async def observe_operation(self, claim, start, cancelled):
        try:
            return await operation(self, claim, start, cancelled)
        except BaseException as error:
            # Synthetic run only: record code locations, never task input/session.
            frames = [
                (Path(f.filename).name, f.lineno, f.name)
                for f in traceback.extract_tb(error.__traceback__)
            ]
            print(
                json.dumps(dict(error=type(error).__name__, frames=frames)), flush=True
            )
            raise

    with (
        mock_source_sockets(fixtures),
        patch.object(BffProductJobOperation, "__call__", observe_operation),
        patch.object(CompetitionCollectionAccounting, "_command", observe_command),
    ):
        asyncio.run(run())
    assert all(client.closed for client in clients)
    receipt = dict(
        scope="protected HTTP/PostgreSQL/owned worker; synthetic providers",
        security_contract=NEWS_CONTRACT if news_product else CONTRACT,
        c_execution_verified=False,
        cases=results,
        model_stages=observations,
        production_sql=0,
        live_provider_calls=0,
        os_restart_acceptance=False,
        load_acceptance=False,
        browser_acceptance=False,
    )
    (output / "product-queue-pipeline.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--server-fixture", action="store_true")
    parser.add_argument("--capacity-accounts", type=int, choices=(20, 50, 100))
    parser.add_argument("--model-capacity", action="store_true")
    parser.add_argument("--news-product", action="store_true")
    parser.add_argument("--commercial-product", action="store_true")
    parser.add_argument("--model-slots", type=int, choices=(2, 4), default=2)
    args = parser.parse_args()
    assert args.capacity_accounts is None or args.server_fixture
    assert not args.model_capacity or args.server_fixture
    assert args.model_slots == 2 or args.model_capacity
    assert not args.news_product or (
        args.capacity_accounts is None and not args.model_capacity
    )
    assert not args.commercial_product or (
        args.server_fixture
        and not args.news_product
        and args.capacity_accounts is None
        and not args.model_capacity
    )
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.product_queue_pipeline",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--server-fixture"] if args.server_fixture else []),
                *(["--model-capacity"] if args.model_capacity else []),
                *(["--news-product"] if args.news_product else []),
                *(["--commercial-product"] if args.commercial_product else []),
                "--model-slots",
                str(args.model_slots),
                *(
                    ["--capacity-accounts", str(args.capacity_accounts)]
                    if args.capacity_accounts is not None
                    else []
                ),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=900 if args.capacity_accounts is not None else 240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        if args.server_fixture:
            prepare_server_fixture(
                resources,
                args.output,
                capacity_accounts=args.capacity_accounts,
                model_capacity=args.model_capacity,
                model_slots=args.model_slots,
                news_product=args.news_product,
                commercial_product=args.commercial_product,
            )
        else:
            verify(resources, args.output, news_product=args.news_product)


if __name__ == "__main__":
    main()

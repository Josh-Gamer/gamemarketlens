"""R4 metadata acceptance on a new labelled task-only PostgreSQL 18 instance.

No supplied DSN, .env, production service, real provider, or account console.
Initialization writes and tested business operations are recorded separately.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import socket
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

import httpx
from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    current_cost_policy,
)
from game_market_intel.services import research_reports
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    DISABLEMENT_CATALOG_SHA256,
    admit_disablement_catalog,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_cost_catalog import (
    DISABLEMENT_COST_CATALOG_SHA256,
    admit_cost_catalog,
)
from tests.integration.test_metadata_research_api import assert_provenance
from tools.verification import postgresql_foundation as pg
from tools.verification.metadata_research_sources import (
    MetadataTransport,
    metadata_model,
)
from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    installed_offline_cli_guards,
)
from tools.verification.research_cost_runtime import inputs_for

PATHS = {
    "igdb": "/api/v1/research-reports/igdb-game-profile",
    "wikidata": "/api/v1/research-reports/wikidata-game-profile",
    "combined": "/api/v1/research-reports/igdb-wikidata-game-profile",
}
SEARCH = "/api/v1/game-identities/matches/resolve"
RUN = "/api/v1/research-reports/regeneration-intents/run"


def verify(container: str, output: Path) -> None:
    raw = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    label_raw, running_raw, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(label_raw), json.loads(ports_raw)
    task = UUID(labels["gmi.task"])
    suffix = task.hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r4-metadata"
    assert container == "gmi-r4-metadata-" + suffix and json.loads(running_raw) is True
    bindings = ports["5432/tcp"]
    assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
    assert not output.exists()
    output.mkdir()
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-r4-" + suffix,
        host="127.0.0.1",
        port=int(bindings[0]["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5"},
    )
    admin = pg.create_postgresql_engine(url)
    with admin.connect() as c:
        pg._assert_task_cluster_ownership(c, url, suffix)
        pg._assert_initial_database_empty(c)
        version = pg._read_server_version(c)
        assert pg.is_supported_server_version(version)
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    evidence: dict[str, Any] = {
        "phase": "Phase 6G - R4 metadata source enablement",
        "server_version_num": version,
        "revision": "r4ad0015",
        "gates": [],
        "production_operations": 0,
        "real_source_calls": 0,
        "real_model_calls": 0,
        "fixture_writes": {
            "migration_upgrade": 0,
            "owners": 0,
            "sessions": 0,
            "session_hash_bindings": 0,
            "cost_configuration": 0,
        },
        "business": {
            "reports": 0,
            "model_dispatches": 0,
            "downloads": 0,
            "regenerations": 0,
        },
    }

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(name + ": PASS", flush=True)

    def ledger() -> tuple[int, int, int, int]:
        with admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            count = c.execute(
                text("SELECT count(*) FROM gmi.research_cost_operations")
            ).scalar_one()
            return int(row[0]), int(row[1]), int(row[2]), int(count)

    def catalogs() -> None:
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            admit_application_database(engine, cast(Any, category))
        with runtime.operator_engine.connect() as c:
            admit_cost_catalog(c)
            admit_disablement_catalog(c)
        evidence["cost_catalog"] = DISABLEMENT_COST_CATALOG_SHA256
        evidence["disablement_catalog"] = DISABLEMENT_CATALOG_SHA256

    def configure(owner: UUID | None, policy: Any = None) -> None:
        with Session(runtime.operator_engine) as session:
            if owner is None:
                configure_synthetic_cost(
                    session,
                    policy or current_cost_policy(synthetic=True),
                    limit=100_000_000_000,
                    concurrent=4,
                    enabled=True,
                )
            else:
                session.execute(
                    text(
                        "SELECT gmi.configure_research_cost("
                        "NULL,0,1,false,:owner,100000000000,4,true)"
                    ),
                    {"owner": owner},
                )
            session.commit()
        evidence["fixture_writes"]["cost_configuration"] += 1

    async def exercise_game(index: int, title: str, igdb_id: int, qid: str) -> None:
        now = [datetime.now(UTC)]
        elapsed = [0.0]
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=22000 + index, now=now[0] - timedelta(minutes=2)
        )
        session_id, _ = pg._seed_sign_in_session(
            admin,
            user_id=owner,
            now=now[0] - timedelta(minutes=1),
            token_seed=22000 + index,
        )
        evidence["fixture_writes"]["owners"] += 1
        evidence["fixture_writes"]["sessions"] += 1
        configure(owner)
        values = inputs_for(url, roles)
        values["GMI_BFF_REPORT_MODEL"] = "gpt-6-luna"
        profile = {
            "owner": str(owner),
            "start": (now[0] - timedelta(seconds=1)).isoformat().replace("+00:00", "Z"),
            "end": (now[0] + timedelta(minutes=59)).isoformat().replace("+00:00", "Z"),
            "policy": CURRENT_POLICY_VERSION,
            "query": title,
            "language": "en",
            "families": list(PATHS),
            "igdb": {"id": str(igdb_id), "title": title},
            "wikidata": {"qid": qid, "title": title},
        }
        values.update(
            GMI_BFF_RESEARCH_MODE="metadata_selected",
            GMI_BFF_RESEARCH_METADATA=json.dumps(profile),
        )
        config = load_bff_application_configuration(values)
        assert config is not None
        issued = ApplicationSessionTokenCodec(config.session_keys).issue()
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET session_token_hash=:hash "
                    "WHERE session_id=:session"
                ),
                {"hash": issued.session_digest, "session": session_id},
            )
        evidence["fixture_writes"]["session_hash_bindings"] += 1
        transport, model = MetadataTransport(title, igdb_id, qid), metadata_model()
        owners: list[BffApplicationResources] = []

        def observe(*args: Any) -> BffApplicationResources:
            resource = BffApplicationResources(*args)
            owners.append(resource)
            return resource

        def deny_oidc(request: httpx.Request) -> httpx.Response:
            raise AssertionError(
                "No provider authentication in synthetic PG acceptance"
            )

        factories = BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(deny_oidc),
            igdb_transport=lambda: transport,
            wikidata_identity=lambda: transport,
            wikidata_profile=lambda: transport,
            steam_transport=lambda: cast(Any, transport),
            reviews_transport=lambda: cast(Any, transport),
            model_client=lambda settings: model,
            utc_clock=lambda: now[0],
            monotonic_clock=lambda: elapsed[0],
        )
        with patch.object(protected_app, "BffApplicationResources", observe):
            app = protected_app.create_protected_app(
                values, factories=factories, controlled_account_activation=True
            )
        assert len(owners) == 1
        origin = values["GMI_BFF_EXPECTED_ORIGIN"]
        wrapped = RenderFreeIngress(
            app,
            host=origin.removeprefix("https://"),
            research_mode="metadata_selected",
            research_families=tuple(PATHS),
        )
        headers = {
            "Origin": origin,
            "Sec-Fetch-Site": "same-origin",
            "Cookie": "__Host-gmi_session=" + issued.wire_token,
        }
        before_start = ledger()
        from game_market_intel.api import bff_direct_research_http

        original_failure = bff_direct_research_http._service_failure

        def observe_failure(error: Exception) -> Any:
            locations = []
            trace = error.__traceback__
            while trace is not None:
                locations.append(
                    [Path(trace.tb_frame.f_code.co_filename).name, trace.tb_lineno]
                )
                trace = trace.tb_next
            evidence["last_service_failure"] = {
                "fixture": transport.failure,
                "type": type(error).__name__,
                "locations": locations,
            }
            return original_failure(error)

        with (
            patch.object(
                research_reports, "datetime", SimpleNamespace(now=lambda tz: now[0])
            ),
            patch.object(bff_direct_research_http, "_service_failure", observe_failure),
        ):
            async with app.router.lifespan_context(app):
                assert (
                    ledger() == before_start
                    and transport.sources.calls == model.requests == []
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(wrapped),
                    base_url=origin.replace("https:", "http:"),
                ) as client:
                    session = await client.get("/api/v1/session", headers=headers)
                    assert (
                        session.status_code == 200
                        and session.json()["data"]["authenticated"] is True
                    )
                    headers["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                    result = await client.post(
                        SEARCH,
                        headers=headers,
                        json={"game_name": title, "language": "en"},
                    )
                    assert (
                        result.status_code == 200 and result.json()["data"]["matches"]
                    )
                    assert model.requests == [] and ledger() == before_start
                    captures: dict[str, dict[str, Any]] = {}

                    async def generate(
                        family: str, *, strong: bool = False
                    ) -> httpx.Response:
                        # Separate synthetic rate buckets without moving session UTC
                        # beyond the database's unchanged five-minute clock bound.
                        elapsed[0] += 61.0
                        now[0] += timedelta(seconds=1)
                        return await client.post(
                            PATHS[family],
                            headers=headers,
                            json=transport.selected(family, strong=strong),
                        )

                    async def saved(
                        response: httpx.Response, family: str
                    ) -> dict[str, Any]:
                        assert response.status_code == 200, response.text
                        data = response.json()["data"]
                        assert_provenance(data["result"]["json_export"], family)
                        capture = data["history_capture"]
                        assert capture["status"] == "saved"
                        evidence["business"]["reports"] += 1
                        with admin.connect() as c:
                            row = c.execute(
                                text(
                                    "SELECT metadata_version,lineage_version,"
                                    "regeneration_descriptor,operation,report_family "
                                    "FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:owner AND report_id=:report"
                                ),
                                {"owner": owner, "report": capture["report_id"]},
                            ).one()
                        assert (
                            row[0] == row[1] == 2
                            and row[2]["operation"]
                            == row[3]
                            == data["result"]["operation"]
                        )
                        assert row[2]["report_family"] == row[4]
                        detail = await client.get(
                            capture["detail_path"], headers=headers
                        )
                        assert detail.status_code == 200
                        for kind in ("json", "markdown"):
                            artifact = detail.json()["data"]["artifacts"][kind]
                            download = await client.get(
                                artifact["download_path"], headers=headers
                            )
                            with admin.connect() as c:
                                content, count, digest = c.execute(
                                    text(
                                        "SELECT content,byte_count,sha256 "
                                        "FROM gmi.automatic_report_artifacts "
                                        "WHERE owner_user_id=:owner "
                                        "AND report_id=:report AND artifact_kind=:kind"
                                    ),
                                    {
                                        "owner": owner,
                                        "report": capture["report_id"],
                                        "kind": kind,
                                    },
                                ).one()
                            assert (
                                download.status_code == 200
                                and download.content == bytes(content)
                            )
                            assert (
                                len(download.content) == count
                                and hashlib.sha256(download.content).hexdigest()
                                == digest
                                == artifact["sha256"]
                            )
                            if kind == "markdown":
                                assert (
                                    download.content
                                    == data["result"]["rendered_markdown"].encode()
                                )
                            else:
                                assert (
                                    json.loads(download.content)
                                    == data["result"]["json_export"]
                                )
                            evidence["business"]["downloads"] += 1
                        return capture

                    for family in PATHS:
                        captures[family] = await saved(await generate(family), family)
                    for family in ("wikidata", "combined"):
                        parent = captures[family]["report_id"]
                        intent = await client.post(
                            f"/api/v1/reports/{parent}/regeneration-intents",
                            headers=headers,
                            json={},
                        )
                        assert intent.status_code == 200, intent.text
                        body = {
                            "regeneration_intent_id": intent.json()["data"][
                                "regeneration_intent_id"
                            ]
                        }
                        now[0] += timedelta(seconds=1)
                        child = await saved(
                            await client.post(RUN, headers=headers, json=body), family
                        )
                        with admin.connect() as c:
                            row = c.execute(
                                text(
                                    "SELECT parent_report_id,root_report_id,"
                                    "generation_number FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:owner AND report_id=:report"
                                ),
                                {"owner": owner, "report": child["report_id"]},
                            ).one()
                        assert tuple(row) == (parent, parent, 1)
                        assert (
                            await client.post(RUN, headers=headers, json=body)
                        ).status_code == 409
                        evidence["business"]["regenerations"] += 1
                    listing = await client.get("/api/v1/reports", headers=headers)
                    assert (
                        listing.status_code == 200
                        and len(listing.json()["data"]["reports"]) == 5
                    )
                    passed(
                        f"game_{index}_three_families_raw_bytes_two_parent_regeneration"
                    )
                    if index == 1:
                        from tools.verification.metadata_research_boundaries import (
                            boundaries,
                        )

                        await boundaries(
                            client,
                            headers,
                            owners[0]._direct,
                            owner,
                            transport,
                            model,
                            ledger,
                            admin,
                            evidence,
                            captures["wikidata"]["report_id"],
                        )
                        passed(
                            "closed_wrong_owner_disabled_profile_and_cross_permit_denied"
                        )
                        # Denied identities/families precede source and model IO.
                        before = (
                            len(transport.sources.calls),
                            len(model.requests),
                            ledger(),
                        )
                        for family in PATHS:
                            body = transport.selected(family)
                            if family == "igdb":
                                body["igdb_id"] += 1
                            elif family == "wikidata":
                                body["wikidata_qid"] = "Q9999"
                            else:
                                body["member_source_references"][0][
                                    "provider_record_id"
                                ] = "Q9999"
                            assert (
                                await client.post(
                                    PATHS[family], headers=headers, json=body
                                )
                            ).status_code != 200
                        for path in (
                            "igdb-steam-store-profile",
                            "igdb-steam-store-player-feedback",
                            "igdb-steam-store-profile/user-page",
                            "igdb-steam-store-player-feedback/user-page",
                        ):
                            assert (
                                await client.post(
                                    "/api/v1/research-reports/" + path,
                                    headers=headers,
                                    content=b"unread invalid body",
                                )
                            ).status_code == 503
                        assert before == (
                            len(transport.sources.calls),
                            len(model.requests),
                            ledger(),
                        )
                        passed(
                            "unapproved_identity_and_steam_no_source_model_cost_writes"
                        )
                        for failure, family, expected in (
                            ("igdb_429", "igdb", None),
                            ("igdb_invalid", "igdb", None),
                            ("igdb_id", "igdb", None),
                            ("wikidata_429", "wikidata", None),
                            ("wikidata_invalid", "wikidata", None),
                            ("wikidata_id", "wikidata", None),
                            ("igdb_timeout", "combined", "wikidata_partial"),
                            ("wikidata_timeout", "combined", "igdb_partial"),
                            ("both", "combined", None),
                            ("relation", "combined", None),
                        ):
                            transport.failure = failure
                            calls = len(model.requests)
                            response = await generate(
                                family, strong=failure == "relation"
                            )
                            if expected is None:
                                assert (
                                    response.status_code != 200
                                    and len(model.requests) == calls
                                ), (failure, response.status_code)
                            else:
                                await saved(response, family)
                                export = response.json()["data"]["result"][
                                    "json_export"
                                ]
                                assert (
                                    export["source_coverage"]["publication_mode"]
                                    == expected
                                )
                                assert (
                                    export["selection_binding"][
                                        "fresh_cross_source_relation"
                                    ]
                                    == "relation_unverified"
                                )
                        transport.failure = ""
                        transport.related = True
                        response = await generate("combined", strong=True)
                        await saved(response, "combined")
                        export = response.json()["data"]["result"]["json_export"]
                        assert (
                            export["conflict_groups"]
                            and export["selection_binding"][
                                "fresh_cross_source_relation"
                            ]
                            == "revalidated"
                        )
                        transport.related = False
                        transport.optional_text = False
                        calls = len(model.requests)
                        await saved(await generate("wikidata"), "wikidata")
                        evidence["optional_wikidata_actual_model_stages"] = [
                            item["max_output_tokens"] for item in model.requests[calls:]
                        ]
                        transport.optional_text = True
                        passed(
                            "raw_transports_failures_partials_conflicts_and_optional_extraction"
                        )
                        # Latest-five evicts old parents; retained memory cannot
                        # resurrect them.
                        parent = captures["igdb"]["report_id"]
                        assert (
                            await client.post(
                                f"/api/v1/reports/{parent}/regeneration-intents",
                                headers=headers,
                                json={},
                            )
                        ).status_code != 200
                        direct = owners[0]._direct
                        assert (
                            direct is not None
                            and direct.controlled_research is not None
                        )
                        assert len(direct.controlled_research._parents) == 5
                        latest = await saved(await generate("wikidata"), "wikidata")
                        assert (
                            await client.post(
                                f"/api/v1/reports/{latest['report_id']}/regeneration-intents",
                                headers=headers,
                                json={},
                            )
                        ).status_code != 200
                        assert (
                            await client.request(
                                "DELETE",
                                latest["detail_path"],
                                headers=headers,
                                json={},
                            )
                        ).status_code == 200
                        assert (
                            await client.get(latest["detail_path"], headers=headers)
                        ).status_code != 200
                        assert (
                            await client.post(
                                f"/api/v1/reports/{latest['report_id']}/regeneration-intents",
                                headers=headers,
                                json={},
                            )
                        ).status_code != 200
                        passed(
                            "retention_capacity_and_deletion_fail_closed_without_revising_saved"
                        )
                        previous = ledger()
                        # Fault injection belongs to this synthetic admin fixture.
                        # The real operator function intentionally forbids replacing
                        # an existing policy; do not weaken that frozen contract.
                        with admin.begin() as c:
                            c.execute(
                                text(
                                    "UPDATE gmi.research_cost_control SET policy="
                                    "CAST(:policy AS jsonb) WHERE singleton=1"
                                ),
                                {
                                    "policy": current_cost_policy(synthetic=True)
                                    .model_copy(update={"version": "unknown-snapshot"})
                                    .model_dump_json()
                                },
                            )
                        evidence["fixture_writes"]["policy_fault_injection"] = 1
                        before = (len(transport.sources.calls), len(model.requests))
                        assert (await generate("wikidata")).status_code != 200
                        assert (
                            before
                            == (len(transport.sources.calls), len(model.requests))
                            and ledger() == previous
                        )
                        with admin.begin() as c:
                            c.execute(
                                text(
                                    "UPDATE gmi.research_cost_control SET policy="
                                    "CAST(:policy AS jsonb) WHERE singleton=1"
                                ),
                                {
                                    "policy": current_cost_policy(
                                        synthetic=True
                                    ).model_dump_json()
                                },
                            )
                        evidence["fixture_writes"]["policy_fault_restore"] = 1
                        configure(None)
                        assert ledger() == previous
                        passed("unknown_exact_policy_rejected_without_resetting_ledger")
                        # Expiry after dispatch still settles known usage and closes.
                        model.on_call = lambda: now.__setitem__(
                            0, datetime.fromisoformat(profile["end"])
                        )
                        before = ledger()
                        calls = len(model.requests)
                        response = await generate("igdb")
                        assert (
                            response.status_code != 200
                            and len(model.requests) == calls + 1
                        )
                        after = ledger()
                        assert after[0] == before[0] + 43700 and after[1:3] == (0, 0)
                        before = (
                            len(transport.sources.calls),
                            len(model.requests),
                            ledger(),
                        )
                        assert (await generate("wikidata")).status_code != 200
                        assert before == (
                            len(transport.sources.calls),
                            len(model.requests),
                            ledger(),
                        )
                        passed(
                            "expiry_blocks_new_dispatch_but_known_settlement_and_close_finish"
                        )
                    if index == 2:
                        original_create = model.create

                        def invalid_usage(**kwargs: Any) -> dict[str, Any]:
                            raw = original_create(**kwargs)
                            raw["usage"]["input_tokens"] = True
                            return raw

                        model.create = invalid_usage
                        before = ledger()
                        response = await generate("wikidata")
                        assert response.status_code == 503
                        assert (
                            response.json()["errors"][0]["code"]
                            == "research_attempt_uncertain"
                        )
                        unknown = ledger()
                        assert (
                            unknown[0] == before[0]
                            and unknown[1] > 0
                            and unknown[2] == 1
                        )
                        configure(None)
                        assert ledger() == unknown
                        evidence["unknown_ledger"] = unknown
                        passed(
                            "invalid_raw_usage_holds_unknown_no_refund_on_reconfiguration"
                        )
                    evidence["business"]["model_dispatches"] += len(model.requests)
        if index == 1:
            assert ledger()[1:3] == (0, 0)
        else:
            before = (len(transport.sources.calls), len(model.requests), ledger())
            closed_values = dict(values, GMI_BFF_RESEARCH_MODE="closed")
            closed_values["GMI_BFF_RESEARCH_OWNER"] = "ignored-residual-owner"
            with patch.object(protected_app, "BffApplicationResources", observe):
                closed_app = protected_app.create_protected_app(
                    closed_values,
                    factories=factories,
                    controlled_account_activation=True,
                )
            async with closed_app.router.lifespan_context(closed_app):
                assert owners[-1]._controlled is not None
                assert owners[-1]._controlled.config.mode == "closed"
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(
                        RenderFreeIngress(
                            closed_app,
                            host=origin.removeprefix("https://"),
                        )
                    ),
                    base_url=origin.replace("https:", "http:"),
                ) as client:
                    for path in (SEARCH, *PATHS.values(), RUN):
                        response = await client.post(
                            path, headers=headers, content=b"unread"
                        )
                        assert response.status_code == 503
                assert before == (
                    len(transport.sources.calls),
                    len(model.requests),
                    ledger(),
                )
            passed(
                "closed_restart_residual_configuration_no_source_seed_or_unknown_refund"
            )

    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r4ad0015")
        evidence["fixture_writes"]["migration_upgrade"] = 1
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        catalogs()
        with admin.connect() as c:
            assert (
                c.execute(
                    text("SELECT count(*) FROM gmi.research_cost_control")
                ).scalar_one()
                == 0
            )
        passed("r4ad0015_three_admissions_unchanged_complete_catalogs_no_cost_seed")
        configure(None)
        with installed_offline_cli_guards():
            try:
                socket.create_connection(("api.igdb.com", 443))
            except OfflineIsolationViolation:
                pass
            else:
                raise AssertionError("Outbound guard inactive")
            asyncio.run(exercise_game(1, "Synthetic Quest", 1942, "Q42"))
            asyncio.run(exercise_game(2, "Synthetic Horizon", 9876, "Q99"))
        catalogs()
        evidence["final_ledger"] = ledger()
        passed("final_catalogs_preserved_and_outbound_guard_active")
    except Exception as failure:
        # The application deliberately redacts lifecycle errors. Preserve only
        # verifier-owned locations and safe assertion details for synthetic QA.
        cause = failure
        while cause.__context__ is not None:
            cause = cause.__context__
        locations = []
        trace = cause.__traceback__
        while trace is not None:
            if (
                Path(trace.tb_frame.f_code.co_filename).resolve()
                == Path(__file__).resolve()
            ):
                locations.append(trace.tb_lineno)
            trace = trace.tb_next
        evidence["failure"] = {
            "type": type(cause).__name__,
            "verifier_lines": locations,
            "assertion": str(cause)[:500]
            if isinstance(cause, AssertionError)
            else None,
        }
        (output / "failure.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(evidence["failure"]), flush=True)
        raise
    finally:
        migration.dispose()
        runtime.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    verify(args.container, args.output)

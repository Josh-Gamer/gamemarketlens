"""Minimal saved-parent acceptance on one labelled disposable PostgreSQL 18."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import socket
import subprocess
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch
from uuid import UUID

import httpx
from sqlalchemy import URL, text
from sqlalchemy.orm import Session

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.services import research_reports
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tests.unit.test_itad_report import profile_inputs, selected
from tools.verification import postgresql_foundation as pg
from tools.verification.itad_fixtures import NOW, ItadFixture
from tools.verification.metadata_research_sources import metadata_model
from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    installed_offline_cli_guards,
)
from tools.verification.research_cost_runtime import inputs_for

DIRECT = "/api/v1/research-reports/available-sources"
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
    labels_raw, running, ports_raw = raw.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r4-saved-parent"
    assert container == "gmi-r4-parent-" + suffix and json.loads(running) is True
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
    with admin.connect() as connection:
        pg._assert_task_cluster_ownership(connection, url, suffix)
        pg._assert_initial_database_empty(connection)
        version = pg._read_server_version(connection)
        assert pg.is_supported_server_version(version)
    roles = pg._new_task_role_state(suffix)
    pg._provision_task_roles(admin, roles)
    pg._configure_schema_owner_database_create(admin, roles)
    pg._configure_migration_bootstrap_privileges(admin, roles, enabled=True)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    runtime = pg._build_role_specific_runtime(url, roles)
    gates: list[str] = []
    now, elapsed = [NOW], [0.0]
    records: dict[str, Any] = {}
    resources: list[BffApplicationResources] = []
    fixture, model = ItadFixture(), metadata_model()

    def passed(name: str) -> None:
        gates.append(name)
        (output / "evidence.json").write_text(
            json.dumps(
                {
                    "phase": "R4 Explicit Saved-Parent Reauthorization",
                    "schema": "r4it0016",
                    "server_version": version,
                    "gates": gates,
                    "real_provider_calls": 0,
                    "production_sql": 0,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(name + ": PASS", flush=True)

    def ledger() -> tuple[int, int, int, int]:
        with admin.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT spent_units,held_units,active_count "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            count = connection.execute(
                text("SELECT count(*) FROM gmi.research_cost_operations")
            ).scalar_one()
        return int(row[0]), int(row[1]), int(row[2]), int(count)

    def original() -> tuple[Any, ...]:
        with admin.connect() as connection:
            parameters = {"root": records["root"]}
            row = connection.execute(
                text(
                    "SELECT to_jsonb(r)::text FROM gmi.automatic_reports r "
                    "WHERE report_id=:root"
                ),
                parameters,
            ).scalar_one()
            artifacts = tuple(
                connection.execute(
                    text(
                        "SELECT artifact_kind,content,byte_count,sha256 "
                        "FROM gmi.automatic_report_artifacts WHERE report_id=:root "
                        "ORDER BY artifact_kind"
                    ),
                    parameters,
                )
            )
        return row, artifacts

    def resource_owner(*args: Any) -> BffApplicationResources:
        resource = BffApplicationResources(*args)
        resources.append(resource)
        return resource

    def deny(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unexpected external authentication")

    factories = BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(deny),
        itad_transport=lambda: httpx.MockTransport(fixture.handle),
        igdb_transport=lambda: fixture,
        wikidata_identity=lambda: fixture,
        wikidata_profile=lambda: fixture,
        model_client=lambda settings: model,
        utc_clock=lambda: now[0],
        monotonic_clock=lambda: elapsed[0],
    )

    async def boot(owner: UUID, action: str) -> None:
        fixture.sources = type(fixture.sources)()
        session_id, _ = pg._seed_sign_in_session(
            admin,
            user_id=owner,
            now=now[0] - timedelta(seconds=1),
            token_seed=31000 + len(resources),
        )
        values = inputs_for(url, roles)
        values.update(profile_inputs())
        profile = json.loads(values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"])
        profile.update(
            owner=str(owner),
            start=(now[0] - timedelta(seconds=1)).isoformat().replace("+00:00", "Z"),
            end=(now[0] + timedelta(minutes=59)).isoformat().replace("+00:00", "Z"),
        )
        if action not in ("root", "unconfigured"):
            profile["saved_parent"] = records["grant"]
        values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"] = json.dumps(profile)
        config = load_bff_application_configuration(values)
        assert config is not None
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.application_sessions SET session_token_hash=:hash "
                    "WHERE session_id=:session"
                ),
                {"hash": token.session_digest, "session": session_id},
            )
        with patch.object(protected_app, "BffApplicationResources", resource_owner):
            app = protected_app.create_protected_app(values, factories=factories)
        assert sum(len(methods) for methods in app.openapi()["paths"].values()) == 28
        assert not protected_app.create_protected_app({}).routes
        origin = values["GMI_BFF_EXPECTED_ORIGIN"]
        wrapped = RenderFreeIngress(
            app,
            host=origin.removeprefix("https://"),
            research_mode="itad_price_selected",
            research_families=("igdb_itad_price_snapshot",),
        )
        before = ledger(), len(fixture.requests), len(model.requests)
        with patch.object(
            research_reports, "datetime", SimpleNamespace(now=lambda tz: now[0])
        ):
            async with app.router.lifespan_context(app):
                gate = resources[-1]._controlled
                assert gate is not None and not gate._parents
                assert before == (ledger(), len(fixture.requests), len(model.requests))
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(wrapped),
                    base_url=origin.replace("https:", "http:"),
                    headers={
                        "Origin": origin,
                        "Sec-Fetch-Site": "same-origin",
                        "Cookie": "__Host-gmi_session=" + token.wire_token,
                    },
                ) as client:
                    session = await client.get("/api/v1/session")
                    assert session.status_code == 200
                    assert session.json()["data"]["authenticated"]
                    client.headers["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]

                    async def post(path: str, body: dict[str, Any]) -> httpx.Response:
                        elapsed[0] += 61
                        now[0] += timedelta(seconds=1)
                        return await client.post(path, json=body)

                    async def saved(response: httpx.Response) -> dict[str, Any]:
                        assert response.status_code == 200, response.text
                        capture = response.json()["data"]["history_capture"]
                        assert capture["status"] == "saved", capture
                        detail = await client.get(capture["detail_path"])
                        assert detail.status_code == 200
                        result: dict[str, Any] = detail.json()["data"]
                        for kind, artifact in result["artifacts"].items():
                            download = await client.get(artifact["download_path"])
                            assert download.status_code == 200
                            assert len(download.content) == artifact["byte_count"]
                            assert (
                                hashlib.sha256(download.content).hexdigest()
                                == artifact["sha256"]
                            )
                            records[capture["report_id"] + ":" + kind] = (
                                download.content
                            )
                        return result

                    if action == "root":
                        result = await saved(
                            await post(DIRECT, {"selection": selected().model_dump()})
                        )
                        root = result["summary"]["report_id"]
                        records.update(root=root, parent=result)
                        with admin.connect() as connection:
                            scope = connection.execute(
                                text(
                                    "SELECT scope_sha256 FROM gmi.automatic_reports "
                                    "WHERE report_id=:root"
                                ),
                                {"root": root},
                            ).scalar_one()
                        records["grant"] = {
                            "report_id": root,
                            "scope_sha256": scope,
                            "json_sha256": result["artifacts"]["json"]["sha256"],
                            "markdown_sha256": result["artifacts"]["markdown"][
                                "sha256"
                            ],
                        }
                        response = await post(
                            "/api/v1/reports/" + root + "/regeneration-intents", {}
                        )
                        assert response.status_code == 200
                        records["old_intent"] = response.json()["data"][
                            "regeneration_intent_id"
                        ]
                        assert len(gate._parents) == 1
                    else:
                        root = records["root"]
                        path = "/api/v1/reports/" + root + "/regeneration-intents"
                        if action == "deleted":
                            deleted = await client.request(
                                "DELETE", "/api/v1/reports/" + root, json={}
                            )
                            assert deleted.status_code == 200, deleted.text
                        read = await client.get("/api/v1/reports/" + root)
                        if action in ("child", "unconfigured"):
                            assert read.json()["data"] == records["parent"]
                        replay = await post(
                            RUN, {"regeneration_intent_id": records["old_intent"]}
                        )
                        assert replay.status_code == 409
                        created = await post(path, {})
                        if action == "child":
                            assert created.status_code == 200, created.text
                            body = {
                                "regeneration_intent_id": created.json()["data"][
                                    "regeneration_intent_id"
                                ]
                            }
                            child = await saved(await post(RUN, body))
                            summary = child["summary"]
                            assert summary["generation_number"] == 1
                            assert (
                                summary["root_report_id"]
                                == summary["parent_report_id"]
                                == root
                            )
                            assert (
                                summary["report_family"] == "igdb_itad_price_snapshot"
                            )
                            child_id = summary["report_id"]
                            with admin.connect() as connection:
                                scope, descriptor = connection.execute(
                                    text(
                                        "SELECT scope_sha256,regeneration_descriptor "
                                        "FROM gmi.automatic_reports WHERE report_id=:id"
                                    ),
                                    {"id": child_id},
                                ).one()
                                parent_descriptor = connection.execute(
                                    text(
                                        "SELECT regeneration_descriptor "
                                        "FROM gmi.automatic_reports WHERE report_id=:id"
                                    ),
                                    {"id": root},
                                ).scalar_one()
                            assert scope == records["grant"]["scope_sha256"]
                            assert descriptor == parent_descriptor
                            assert (
                                records[root + ":json"] != records[child_id + ":json"]
                            )
                            records["child"] = child_id
                            assert (await post(RUN, body)).status_code == 409
                            assert (await post(path, {})).status_code == 409
                            assert not gate._parents
                        else:
                            assert created.status_code != 200
                            assert before == (
                                ledger(),
                                len(fixture.requests),
                                len(model.requests),
                            )
                            return
                    assert len(fixture.requests) == before[1] + 3
                    assert len(model.requests) == before[2] + 2
                    assert ledger()[0] > before[0][0]
                    assert ledger()[1:3] == (0, 0)
                    assert ledger()[3] == before[0][3] + 1

    try:
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r4it0016")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=31001, now=NOW - timedelta(minutes=2)
        )
        other, _ = pg._seed_sign_in_identity(
            admin, seed=31002, now=NOW - timedelta(minutes=2)
        )
        with Session(runtime.operator_engine) as session:
            configure_synthetic_cost(
                session,
                current_cost_policy(synthetic=True),
                limit=100_000_000_000,
                concurrent=4,
                enabled=True,
            )
            session.execute(
                text(
                    "SELECT gmi.configure_research_cost("
                    "NULL,0,1,false,:owner,100000000000,4,true)"
                ),
                {"owner": owner},
            )
            session.commit()
        with installed_offline_cli_guards():
            try:
                socket.create_connection(("api.isthereanydeal.com", 443))
            except OfflineIsolationViolation:
                pass
            else:
                raise AssertionError("Outbound guard inactive")
            asyncio.run(boot(owner, "root"))
            old = original()
            passed("synthetic_root_published_and_settled")
            now[0] += timedelta(hours=2)
            elapsed[0] += 7200
            asyncio.run(boot(owner, "unconfigured"))
            asyncio.run(boot(other, "other_owner"))
            assert original() == old
            passed("new_graph_no_grant_and_wrong_owner_deny_without_work")
            # Remove one task-owned artifact, commit, prove the real reader refuses
            # incomplete originals, then restore its exact original bytes and hashes.
            with admin.begin() as connection:
                artifact = (
                    connection.execute(
                        text(
                            "DELETE FROM gmi.automatic_report_artifacts "
                            "WHERE report_id=:root AND artifact_kind='markdown' "
                            "RETURNING *"
                        ),
                        {"root": records["root"]},
                    )
                    .mappings()
                    .one()
                )
                restore = dict(artifact)
            try:
                asyncio.run(boot(owner, "missing_original"))
            finally:
                from game_market_intel.storage.postgresql.report_history_models import (
                    AutomaticReportArtifactRow,
                )

                with Session(admin) as session:
                    session.add(AutomaticReportArtifactRow(**restore))
                    session.commit()
            assert original() == old
            passed("missing_original_denied_and_parent_exactly_restored")
            asyncio.run(boot(owner, "child"))
            assert original() == old
            passed("fresh_window_child_lineage_artifacts_scope_and_cost")
            asyncio.run(boot(owner, "deleted"))
            passed("deleted_parent_denied_without_cost_or_source_work")
    finally:
        runtime.dispose()
        migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    verify(arguments.container, arguments.output)

"""Bounded R4 ITAD acceptance using a fresh labelled synthetic PostgreSQL 18."""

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
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.services import research_reports
from game_market_intel.storage.postgresql.report_family_catalog import (
    admit_report_family_catalog,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tests.unit.test_itad_report import profile_inputs
from tools.verification import postgresql_foundation as pg
from tools.verification.itad_fixtures import KEY, NOW, ItadFixture
from tools.verification.itad_pg_export import export_and_constraints
from tools.verification.metadata_research_sources import metadata_model
from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    installed_offline_cli_guards,
)
from tools.verification.research_cost_runtime import inputs_for

DIRECT = "/api/v1/research-reports/igdb-itad-price-snapshot"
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
    task = UUID(labels["gmi.task"])
    suffix = task.hex[:12]
    assert labels["gmi.slice"] == "phase-6g-r4-itad"
    assert container == "gmi-r4-itad-" + suffix and json.loads(running) is True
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
        "phase": "Phase 6G — R4 ITAD",
        "server_version": version,
        "gates": [],
        "real_source_calls": 0,
        "production_sql": 0,
    }
    # Task-only recovery material, not a repository credential or product artifact.
    import pickle

    (output / "synthetic_roles.pickle").write_bytes(pickle.dumps(roles))

    def passed(name: str) -> None:
        evidence["gates"].append(name)
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        print(name + ": PASS", flush=True)

    def migrate(action: str, revision: str) -> None:
        with migration.connect() as c:
            pg._run_alembic(c, action, revision)

    def catalogs(revision: str) -> None:
        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("pre_auth", runtime.pre_auth_engine),
            ("auth", runtime.auth_engine),
        ):
            assert admit_application_database(engine, cast(Any, category)) == revision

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

    def originals() -> list[Any]:
        with admin.connect() as c:
            return list(
                c.execute(
                    text(
                        "SELECT to_jsonb(r)::text FROM gmi.automatic_reports r "
                        "ORDER BY owner_user_id,report_id"
                    )
                )
            ) + list(
                c.execute(
                    text(
                        "SELECT owner_user_id,report_id,artifact_kind,content,"
                        "byte_count,sha256 FROM gmi.automatic_report_artifacts "
                        "ORDER BY owner_user_id,report_id,artifact_kind"
                    )
                )
            )

    def configure(owner: UUID | None) -> None:
        with Session(runtime.operator_engine) as session:
            if owner is None:
                configure_synthetic_cost(
                    session,
                    current_cost_policy(synthetic=True),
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

    now, elapsed = [NOW], [0.0]
    records: dict[str, Any] = {}
    fixture, model = ItadFixture(), metadata_model()
    receipts: list[str] = []
    resources: list[BffApplicationResources] = []

    def resource_owner(*args: Any) -> BffApplicationResources:
        resource = BffApplicationResources(*args)
        resource._observation = BffResearchObservation(receipts.append)
        resources.append(resource)
        return resource

    def deny(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Unexpected external authentication")

    factories = BffApplicationFactories(
        oidc_transport=lambda: httpx.MockTransport(deny),
        # Only the transport is injected; default composition retains its real hook.
        itad_transport=lambda: httpx.MockTransport(fixture.handle),
        igdb_transport=lambda: fixture,
        wikidata_identity=lambda: fixture,
        wikidata_profile=lambda: fixture,
        model_client=lambda settings: model,
        utc_clock=lambda: now[0],
        monotonic_clock=lambda: elapsed[0],
    )

    async def exercise(
        owner: UUID, session_id: UUID, mode: str, *, action: str
    ) -> None:
        # Each application boot owns new loop-bound synthetic source state.
        fixture.sources = type(fixture.sources)()
        values = inputs_for(url, roles)
        values.update(profile_inputs())
        profile = json.loads(values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"])
        profile["owner"] = str(owner)
        profile["start"] = (
            (NOW - timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
        )
        profile["end"] = (
            (NOW + timedelta(minutes=59)).isoformat().replace("+00:00", "Z")
        )
        values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"] = json.dumps(profile)
        values["GMI_BFF_RESEARCH_MODE"] = mode
        if action == "missing_key":
            del values["GMI_BFF_ITAD_API_KEY"]
        config = load_bff_application_configuration(values)
        assert config is not None
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET session_token_hash=:hash "
                    "WHERE session_id=:session"
                ),
                {"hash": token.session_digest, "session": session_id},
            )
        with patch.object(protected_app, "BffApplicationResources", resource_owner):
            app = protected_app.create_protected_app(
                values, factories=factories, controlled_account_activation=True
            )
        origin = values["GMI_BFF_EXPECTED_ORIGIN"]
        wrapped = RenderFreeIngress(
            app,
            host=origin.removeprefix("https://"),
            research_mode=mode,
            research_families=() if mode == "closed" else ("igdb_itad_price_snapshot",),
        )
        headers = {
            "Origin": origin,
            "Sec-Fetch-Site": "same-origin",
            "Cookie": "__Host-gmi_session=" + token.wire_token,
        }
        before = (
            ledger(),
            len(fixture.requests),
            len(model.requests),
            len(fixture.queries),
        )
        with (
            patch.object(
                httpx,
                "AsyncHTTPTransport",
                lambda **kwargs: httpx.MockTransport(fixture.handle),
            ),
            patch.object(
                research_reports, "datetime", SimpleNamespace(now=lambda tz: now[0])
            ),
        ):
            async with app.router.lifespan_context(app):
                assert before == (
                    ledger(),
                    len(fixture.requests),
                    len(model.requests),
                    len(fixture.queries),
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(wrapped),
                    base_url=origin.replace("https:", "http:"),
                ) as client:
                    session = await client.get("/api/v1/session", headers=headers)
                    assert (
                        session.status_code == 200
                        and session.json()["data"]["authenticated"]
                    )
                    headers["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
                    listing = await client.get("/api/v1/reports", headers=headers)
                    assert listing.status_code == 200

                    async def post(path: str, body: dict[str, Any]) -> httpx.Response:
                        elapsed[0] += 61
                        now[0] += timedelta(seconds=1)
                        return await client.post(path, headers=headers, json=body)

                    request = {
                        "igdb_id": 1942,
                        "selected_title": "Synthetic Quest",
                        "research_object_revision": 1,
                    }
                    if action in ("closed", "old_enabled", "missing_key"):
                        assert (await post(DIRECT, request)).status_code == 503
                        assert before == (
                            ledger(),
                            len(fixture.requests),
                            len(model.requests),
                            len(fixture.queries),
                        )
                        for row in listing.json()["data"]["reports"]:
                            detail = await client.get(
                                "/api/v1/reports/" + row["report_id"], headers=headers
                            )
                            assert detail.status_code == 200
                            for artifact in detail.json()["data"]["artifacts"].values():
                                read = await client.get(
                                    artifact["download_path"], headers=headers
                                )
                                assert read.status_code == 200
                                assert len(read.content) == artifact["byte_count"]
                                assert (
                                    hashlib.sha256(read.content).hexdigest()
                                    == artifact["sha256"]
                                )
                        return
                    if action == "isolation":
                        assert all(
                            r["report_family"] != "igdb_itad_price_snapshot"
                            for r in listing.json()["data"]["reports"]
                        )
                        assert (
                            await client.get(
                                "/api/v1/reports/" + records["root"], headers=headers
                            )
                        ).status_code == 404
                        return

                    async def saved(
                        response: httpx.Response, parent: str | None = None
                    ) -> str:
                        assert response.status_code == 200, response.text
                        data = response.json()["data"]
                        assert data["history_capture"]["status"] == "saved", data[
                            "history_capture"
                        ]
                        rid = data["history_capture"]["report_id"]
                        before_reads = len(fixture.requests)
                        detail = await client.get(
                            data["history_capture"]["detail_path"], headers=headers
                        )
                        assert detail.status_code == 200, detail.text
                        public = detail.json()["data"]
                        assert public["json_export"] == data["result"]["json_export"]
                        assert public["summary"]["parent_report_id"] == parent
                        for kind, artifact in public["artifacts"].items():
                            download = await client.get(
                                artifact["download_path"], headers=headers
                            )
                            assert download.status_code == 200
                            assert b"89.123456789012" in download.content
                            assert len(download.content) == artifact["byte_count"]
                            assert (
                                hashlib.sha256(download.content).hexdigest()
                                == artifact["sha256"]
                            )
                            records[rid + ":" + kind] = download.content
                        assert len(fixture.requests) == before_reads
                        records[rid] = public
                        return rid

                    if action == "root_child":
                        root = await saved(await post(DIRECT, request))
                        records["root"] = root
                        intent = await post(
                            "/api/v1/reports/" + root + "/regeneration-intents", {}
                        )
                        assert intent.status_code == 200, intent.text
                        child = await saved(
                            await post(
                                RUN,
                                {
                                    "regeneration_intent_id": intent.json()["data"][
                                        "regeneration_intent_id"
                                    ]
                                },
                            ),
                            root,
                        )
                        records["child"] = child
                        assert child != root and len(fixture.requests) == before[1] + 6
                        assert len(model.requests) == before[2] + 4
                        assert len(fixture.queries) == before[3] + 2
                        assert ledger()[0] > before[0][0] and ledger()[1:3] == (0, 0)
                        assert (
                            records[root]["json_export"]["price_evidence"]["source"][
                                "projection"
                            ]["binding"]
                            == records[child]["json_export"]["price_evidence"][
                                "source"
                            ]["projection"]["binding"]
                        )
                        assert (
                            records[root]["json_export"]["price_evidence"]["source"][
                                "projection"
                            ]["retrieved_at"]
                            != records[child]["json_export"]["price_evidence"][
                                "source"
                            ]["projection"]["retrieved_at"]
                        )
                        for kind in ("json", "markdown"):
                            reread = await client.get(
                                records[root]["artifacts"][kind]["download_path"],
                                headers=headers,
                            )
                            assert reread.content == records[root + ":" + kind]
                        exhausted = (
                            ledger(),
                            len(fixture.requests),
                            len(model.requests),
                            len(fixture.queries),
                        )
                        assert (await post(DIRECT, request)).status_code == 503
                        assert exhausted == (
                            ledger(),
                            len(fixture.requests),
                            len(model.requests),
                            len(fixture.queries),
                        )
                    elif action == "unknown":
                        original = model.create

                        def unknown(**kwargs: Any) -> dict[str, Any]:
                            raw = original(**kwargs)
                            raw["usage"]["input_tokens"] = True
                            return raw

                        with patch.object(model, "create", unknown):
                            failed = await post(DIRECT, request)
                        assert failed.status_code == 503, failed.text
                        assert (
                            failed.json()["errors"][0]["code"]
                            == "research_attempt_uncertain"
                        )
                        assert ledger()[0] == before[0][0]
                        assert ledger()[1] > 0 and ledger()[2] == 1
                        assert len(model.requests) == before[2] + 1
                        assert len(fixture.requests) == before[1] + 3
                        retained = ledger()
                        configure(None)
                        assert ledger() == retained
                        assert not (
                            await client.get("/api/v1/reports", headers=headers)
                        ).json()["data"]["reports"]
                    elif action in ("full",):
                        assert len(listing.json()["data"]["reports"]) == 5
                        assert (await post(DIRECT, request)).status_code == 409
                        assert before == (
                            ledger(),
                            len(fixture.requests),
                            len(model.requests),
                            len(fixture.queries),
                        )
                    elif action == "late_conflict":

                        def fill() -> None:
                            if len(model.requests) == before[2] + 1:
                                publisher.publish(owner, pg._publication_request(995))

                        model.on_call = fill
                        response = await post(DIRECT, request)
                        model.on_call = None
                        assert response.status_code == 200, response.text
                        data = response.json()["data"]
                        assert data["history_capture"]["status"] == "conflict"
                        assert b"89.123456789012" in response.content
                        assert ledger()[0] > before[0][0] and ledger()[1:3] == (0, 0)
                        assert len(model.requests) == before[2] + 2

    try:
        migrate("upgrade", "r4ad0015")
        pg._configure_migration_bootstrap_privileges(admin, roles, enabled=False)
        catalogs("r4ad0015")
        configure(None)
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=29001, now=NOW - timedelta(minutes=2)
        )
        other, _ = pg._seed_sign_in_identity(
            admin, seed=29002, now=NOW - timedelta(minutes=2)
        )
        session_a, _ = pg._seed_sign_in_session(
            admin, user_id=owner, now=NOW - timedelta(minutes=1), token_seed=29001
        )
        session_b, _ = pg._seed_sign_in_session(
            admin, user_id=other, now=NOW - timedelta(minutes=1), token_seed=29002
        )
        configure(owner)
        configure(other)
        publisher = pg._publication_service(runtime.factories.authenticated, NOW)
        publisher.publish(owner, pg._publication_request(990))
        old = originals()
        with installed_offline_cli_guards():
            try:
                socket.create_connection(("api.isthereanydeal.com", 443))
            except OfflineIsolationViolation:
                pass
            else:
                raise AssertionError("Outbound guard inactive")
            asyncio.run(exercise(owner, session_a, "closed", action="closed"))
            asyncio.run(
                exercise(owner, session_a, "itad_price_selected", action="old_enabled")
            )
        assert originals() == old
        passed("A_old_schema_closed_auth_history_artifacts_and_itad_before_work_denial")
        migrate("upgrade", "r4it0016")
        catalogs("r4it0016")
        assert originals() == old
        migrate("downgrade", "r4ad0015")
        catalogs("r4ad0015")
        assert originals() == old
        migrate("upgrade", "r4it0016")
        catalogs("r4it0016")
        passed(
            "migration_old_bytes_lineage_retention_preserved_empty_family_safe_rollback"
        )
        with installed_offline_cli_guards():
            asyncio.run(exercise(owner, session_a, "closed", action="closed"))
            asyncio.run(
                exercise(owner, session_a, "itad_price_selected", action="missing_key")
            )
            passed("B_new_schema_closed_and_missing_key_no_itad_work")
            asyncio.run(
                exercise(owner, session_a, "itad_price_selected", action="root_child")
            )
            passed(
                "C_default_factory_httpx_hook_root_child_save_reopen_exact_artifacts_settlement"
            )
            asyncio.run(
                exercise(other, session_b, "itad_price_selected", action="isolation")
            )
            passed("owner_isolation")
            publisher.publish(owner, pg._publication_request(994))
            asyncio.run(
                exercise(
                    owner, session_a, "itad_price_selected", action="late_conflict"
                )
            )
            asyncio.run(
                exercise(owner, session_a, "itad_price_selected", action="full")
            )
            passed("capacity_before_reserve_sources_models_and_late_conflict_settles")
        unchanged = originals()
        try:
            migrate("downgrade", "r4ad0015")
        except Exception:
            pass
        else:
            raise AssertionError("Unsafe downgrade accepted")
        catalogs("r4it0016")
        assert originals() == unchanged
        passed("E_new_family_rows_block_downgrade_without_mutation")
        with migration.connect() as c:
            tx = c.begin()
            c.execute(text("SET LOCAL ROLE gmi_schema_owner"))
            c.execute(
                text(
                    "ALTER TABLE gmi.automatic_reports DROP CONSTRAINT "
                    "ck_automatic_reports_public_contract"
                )
            )
            try:
                admit_report_family_catalog(c, "r4it0016")
            except ValueError:
                pass
            else:
                raise AssertionError("Partial catalog accepted")
            tx.rollback()
        with runtime.authenticated_engine.connect() as c:
            try:
                admit_report_family_catalog(c, "unknown")
            except ValueError:
                pass
            else:
                raise AssertionError("Unknown catalog accepted")
        catalogs("r4it0016")
        passed("D_unknown_partial_catalog_rejected_exact_profiles_restored")
        for gate in export_and_constraints(
            admin, url, roles, runtime, owner, other, output
        ):
            passed(gate)
        with installed_offline_cli_guards():
            asyncio.run(
                exercise(other, session_b, "itad_price_selected", action="unknown")
            )
        passed("unknown_retained_without_refund_ledger_reset_or_pseudo_saved")
        attempts: list[Any] = [
            json.loads(line)
            for line in receipts
            if '"http_attempt"' in line and '"itad.' in line
        ]
        assert len(attempts) == len(fixture.requests) == 12
        assert all(
            KEY not in line and "affiliate=" not in line and "https://" not in line
            for line in receipts
        )
        evidence["itad_attempts"] = len(attempts)
        evidence["final_ledger"] = ledger()
        passed("safe_attempt_observation_matches_mock_arrivals_not_supplier_billing")
    except Exception as failure:
        evidence["failure_type"] = type(failure).__name__
        cause = failure
        while cause.__context__ is not None:
            cause = cause.__context__
        evidence["cause_type"] = type(cause).__name__
        evidence["assertion"] = (
            str(cause)[:2000] if isinstance(cause, AssertionError) else None
        )
        evidence["cause_locations"] = []
        trace = cause.__traceback__
        while trace:
            evidence["cause_locations"].append(
                [Path(trace.tb_frame.f_code.co_filename).name, trace.tb_lineno]
            )
            trace = trace.tb_next
        print(
            json.dumps(
                {
                    key: evidence[key]
                    for key in ("cause_type", "assertion", "cause_locations")
                }
            ),
            flush=True,
        )
        (output / "safe_receipts.json").write_text(
            json.dumps(receipts), encoding="utf-8"
        )
        (output / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        raise
    finally:
        runtime.dispose()
        migration.dispose()
        admin.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    verify(args.container, args.output)

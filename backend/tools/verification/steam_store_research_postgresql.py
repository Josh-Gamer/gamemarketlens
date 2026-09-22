"""R4 Store acceptance on a new labelled task-only PostgreSQL 18 instance.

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
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    current_cost_policy,
)
from game_market_intel.services import research_reports
from game_market_intel.services.steam_browser_handoff import PAIRING_TTL_SECONDS
from game_market_intel.sources.steam_user_reviews import HttpxSteamUserReviewsTransport
from game_market_intel.storage.postgresql.account_disablement_catalog import (
    DISABLEMENT_CATALOG_SHA256,
    admit_disablement_catalog,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_cost_catalog import (
    DISABLEMENT_COST_CATALOG_SHA256,
    admit_cost_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.metadata_research_sources import metadata_model
from tools.verification.offline_isolation import (
    OfflineIsolationViolation,
    installed_offline_cli_guards,
)
from tools.verification.research_cost_runtime import inputs_for
from tools.verification.steam_store_fixtures import StoreFixture

DIRECT = "/api/v1/research-reports/igdb-steam-store-profile"
BROWSER = DIRECT + "/user-page"
REGEN_BROWSER = (
    "/api/v1/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"
)
RUN = "/api/v1/research-reports/regeneration-intents/run"


def verify(container: str, output: Path, *, feedback: bool = False) -> None:
    # Reuse the accepted verifier for exactly one of the two isolated profiles.
    family = "feedback" if feedback else "steam"
    mode = "steam_feedback_selected" if feedback else "steam_store_selected"
    configuration_key = (
        "GMI_BFF_RESEARCH_STEAM_FEEDBACK"
        if feedback
        else "GMI_BFF_RESEARCH_STEAM_STORE"
    )
    DIRECT = (
        "/api/v1/research-reports/igdb-steam-store-player-feedback"
        if feedback
        else "/api/v1/research-reports/igdb-steam-store-profile"
    )
    BROWSER = DIRECT + "/user-page"
    REGEN_BROWSER = BROWSER.replace(
        "/research-reports/", "/research-reports/regeneration-intents/"
    )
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
    slice_name = "phase-6g-r4-steam-feedback" if feedback else "phase-6g-r4-steam-store"
    prefix = "gmi-r4-feedback-" if feedback else "gmi-r4-steam-"
    assert labels["gmi.slice"] == slice_name
    assert container == prefix + suffix and json.loads(running_raw) is True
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
        "phase": "Phase 6G - R4 " + ("bilingual Reviews" if feedback else "Store"),
        "profile": mode,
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

    async def exercise_game(index: int, title: str, igdb_id: int, app_id: int) -> None:
        now, elapsed = [datetime(2020, 1, 1, tzinfo=UTC)], [0.0]
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=23000 + index, now=now[0] - timedelta(minutes=2)
        )
        session_id, _ = pg._seed_sign_in_session(
            admin,
            user_id=owner,
            now=now[0] - timedelta(minutes=1),
            token_seed=23000 + index,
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
            "families": [family, family + "_browser"],
            "igdb": {"id": str(igdb_id), "title": title},
            "steam": {"app_id": str(app_id), "title": title},
        }
        values["GMI_BFF_RESEARCH_MODE"] = mode
        values[configuration_key] = json.dumps(profile)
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
        fixture, model = StoreFixture(title, igdb_id, app_id), metadata_model()
        owners: list[BffApplicationResources] = []
        receipts: list[str] = []

        def observe(*args: Any) -> BffApplicationResources:
            resource = BffApplicationResources(*args)
            resource._observation = BffResearchObservation(receipts.append)
            owners.append(resource)
            return resource

        def deny_oidc(request: httpx.Request) -> httpx.Response:
            raise AssertionError("No provider authentication in task PG")

        factories = BffApplicationFactories(
            oidc_transport=lambda: httpx.MockTransport(deny_oidc),
            igdb_transport=lambda: fixture,
            wikidata_identity=lambda: fixture,
            wikidata_profile=lambda: fixture,
            reviews_transport=(
                HttpxSteamUserReviewsTransport
                if feedback
                else lambda: cast(Any, fixture)
            ),
            model_client=lambda settings: model,
            utc_clock=lambda: now[0],
            monotonic_clock=lambda: elapsed[0],
        )
        with patch.object(protected_app, "BffApplicationResources", observe):
            app = protected_app.create_protected_app(
                values, factories=factories, controlled_account_activation=True
            )
        origin = values["GMI_BFF_EXPECTED_ORIGIN"]
        wrapped = RenderFreeIngress(
            app,
            host=origin.removeprefix("https://"),
            research_mode=mode,
            research_families=(family, family + "_browser"),
        )
        headers = {
            "Origin": origin,
            "Sec-Fetch-Site": "same-origin",
            "Cookie": "__Host-gmi_session=" + issued.wire_token,
        }
        start_ledger = ledger()
        with (
            patch.object(
                research_reports, "datetime", SimpleNamespace(now=lambda tz: now[0])
            ),
            patch.object(
                httpx,
                "AsyncHTTPTransport",
                lambda **kwargs: httpx.MockTransport(fixture.wire),
            ),
        ):
            async with app.router.lifespan_context(app):
                assert (
                    ledger() == start_ledger
                    and not model.requests
                    and fixture.arrivals == 0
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
                    headers.update({"X-GMI-CSRF": session.json()["data"]["csrf_token"]})
                    if index == 2:
                        own_history = await client.get(
                            "/api/v1/reports", headers=headers
                        )
                        assert own_history.status_code == 200
                        assert own_history.json()["data"]["reports"] == []
                        passed("second_owner_rls_excludes_first_owner_saved_history")

                    async def post(
                        path: str, body: dict[str, Any], tick: bool = True
                    ) -> httpx.Response:
                        if tick:
                            elapsed[0] += 61
                            now[0] += timedelta(seconds=1)
                        return await client.post(path, headers=headers, json=body)

                    async def saved(
                        response: httpx.Response, parent: str | None = None
                    ) -> str:
                        assert response.status_code == 200, response.text
                        data = response.json()["data"]
                        capture = data["history_capture"]
                        assert capture["status"] == "saved"
                        report = capture["report_id"]
                        with admin.connect() as c:
                            row = c.execute(
                                text(
                                    "SELECT metadata_version,lineage_version,"
                                    "regeneration_descriptor,operation,report_family,"
                                    "parent_report_id,root_report_id,generation_number "
                                    "FROM gmi.automatic_reports "
                                    "WHERE owner_user_id=:owner AND report_id=:report"
                                ),
                                {"owner": owner, "report": report},
                            ).one()
                        assert row[0] == row[1] == 2
                        assert (
                            row[2]["operation"] == row[3] == data["result"]["operation"]
                        )
                        assert row[2]["report_family"] == row[4]
                        if parent:
                            assert tuple(row[5:]) == (parent, parent, 1)
                        else:
                            assert tuple(row[5:]) == (None, report, 0)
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
                                    {"owner": owner, "report": report, "kind": kind},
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
                            assert (
                                b"<!DOCTYPE" not in download.content
                                and b"pairing_token" not in download.content
                            )
                            if kind == "json":
                                assert (
                                    json.loads(download.content)
                                    == data["result"]["json_export"]
                                )
                            else:
                                assert (
                                    download.content
                                    == data["result"]["rendered_markdown"].encode()
                                )
                            evidence["business"]["downloads"] += 1
                        evidence["business"]["reports"] += 1
                        return report

                    request = fixture.selected_store()
                    begin = dict(request, handoff_stage="begin")
                    before = ledger()
                    assert (await post(BROWSER, begin)).status_code == 409
                    assert (
                        ledger() == before
                        and fixture.arrivals == 0
                        and not model.requests
                    )
                    root = await saved(await post(DIRECT, request))
                    create = await post(
                        f"/api/v1/reports/{root}/regeneration-intents", {}
                    )
                    assert create.status_code == 200, create.text
                    intent = {
                        "regeneration_intent_id": create.json()["data"][
                            "regeneration_intent_id"
                        ]
                    }
                    await saved(await post(RUN, intent), root)
                    evidence["business"]["regenerations"] += 1
                    assert (await post(RUN, intent)).status_code == 409
                    fixture.case = "age"
                    calls, before = len(model.requests), ledger()
                    age = await post(DIRECT, request)
                    assert (
                        age.status_code == 409
                        and age.json()["errors"][0]["code"]
                        == "source_age_gate_required"
                    )
                    assert (
                        len(model.requests) == calls
                        and ledger()[:3] == before[:3]
                        and ledger()[3] == before[3] + 1
                    )
                    paired = await post(BROWSER, begin)
                    assert paired.status_code == 200, paired.text
                    assert ledger()[:3] == before[:3] and len(model.requests) == calls
                    body = fixture.submission(paired.json()["data"])
                    arrivals = fixture.arrivals
                    browser_root = await saved(await post(BROWSER, body))
                    assert fixture.arrivals == arrivals
                    assert (await post(BROWSER, body)).status_code == 409
                    create = await post(
                        f"/api/v1/reports/{browser_root}/regeneration-intents", {}
                    )
                    assert create.status_code == 200, create.text
                    intent2 = {
                        "regeneration_intent_id": create.json()["data"][
                            "regeneration_intent_id"
                        ]
                    }
                    assert (await post(RUN, intent2, False)).status_code == 409
                    paired2 = await post(
                        REGEN_BROWSER, dict(intent2, handoff_stage="begin")
                    )
                    assert paired2.status_code == 200, paired2.text
                    assert (
                        paired2.json()["data"]["pairing_id"]
                        != paired.json()["data"]["pairing_id"]
                    )
                    assert (await post(REGEN_BROWSER, body, False)).status_code == 409
                    await saved(
                        await post(
                            REGEN_BROWSER, fixture.submission(paired2.json()["data"])
                        ),
                        browser_root,
                    )
                    assert fixture.arrivals == arrivals
                    evidence["business"]["regenerations"] += 1
                    passed(
                        f"game_{index}_direct_browser_roots_children_original_bytes_real_ledger"
                    )

                    async def pairing() -> dict[str, Any]:
                        # Invalid input may leave its unclaimed pairing alive.
                        elapsed[0] += PAIRING_TTL_SECONDS + 1
                        fixture.case = "age"
                        gate = await post(DIRECT, request)
                        assert gate.status_code == 409, gate.text
                        issued_pair = await post(BROWSER, begin)
                        assert issued_pair.status_code == 200, issued_pair.text
                        return issued_pair.json()["data"]

                    if index == 1:
                        for case in ("429", "503", "redirect", "content", "timeout"):
                            fixture.case = case
                            before, calls = ledger(), len(model.requests)
                            failure = await post(DIRECT, request)
                            assert (
                                failure.status_code != 200
                                and failure.json()["errors"][0]["code"]
                                != "source_age_gate_required"
                            )
                            assert (
                                ledger()[:3] == before[:3]
                                and len(model.requests) == calls
                            )
                            assert (await post(BROWSER, begin)).status_code == 409
                        passed(
                            "actual_store_classification_never_grants_from_other_failures"
                        )
                        for field, bad in (
                            ("steam_app_id", app_id + 1),
                            ("steam_expected_title", "Other"),
                            ("selected_title", "Other"),
                            ("page_html", "<script>attack()</script>"),
                            ("page_html", "x" * 32769),
                        ):
                            issue = await pairing()
                            invalid = dict(fixture.submission(issue), **{field: bad})
                            before, calls, arrivals = (
                                ledger(),
                                len(model.requests),
                                fixture.arrivals,
                            )
                            rejected = await post(BROWSER, invalid)
                            assert rejected.status_code != 200
                            assert (
                                ledger()[:3] == before[:3]
                                and len(model.requests) == calls
                                and fixture.arrivals == arrivals
                            )
                        issue = await pairing()
                        cancel = dict(
                            request,
                            handoff_stage="cancel",
                            cancel_reason="user_cancelled",
                            **{
                                name: issue[name]
                                for name in (
                                    "pairing_id",
                                    "pairing_token",
                                    "bridge_nonce",
                                )
                            },
                        )
                        before, calls = ledger(), len(model.requests)
                        assert (await post(BROWSER, cancel)).status_code == 200
                        assert ledger() == before and len(model.requests) == calls
                        assert (
                            await post(BROWSER, fixture.submission(issue))
                        ).status_code == 409
                        issue = await pairing()
                        elapsed[0] += PAIRING_TTL_SECONDS + 1
                        before = ledger()
                        assert (
                            await post(BROWSER, fixture.submission(issue))
                        ).status_code == 409
                        assert ledger() == before
                        passed(
                            "invalid_capsule_composite_replay_expiry_and_explicit_cancel"
                        )

                        # Concurrent resubmission cannot pass admission
                        # while the claimed flow awaits fake IGDB.
                        issue = await pairing()
                        fixture.sources.source_wait = asyncio.Event()
                        fixture.sources.source_started.clear()
                        direct_for_claim = owners[0]._direct
                        assert direct_for_claim is not None
                        registry = direct_for_claim.continuations
                        assert registry is not None
                        original_claim = registry.claim_submission

                        def claim_then_expire(*args: Any) -> Any:
                            flow = original_claim(*args)
                            elapsed[0] += PAIRING_TTL_SECONDS + 1
                            return flow

                        with patch.object(
                            registry, "claim_submission", claim_then_expire
                        ):
                            pending = asyncio.create_task(
                                post(BROWSER, fixture.submission(issue))
                            )
                            await asyncio.wait_for(
                                fixture.sources.source_started.wait(), 5
                            )
                        try:
                            before = len(model.requests)
                            duplicate = await post(
                                BROWSER, fixture.submission(issue), False
                            )
                            assert (
                                duplicate.status_code == 429
                                and len(model.requests) == before
                            )
                        finally:
                            fixture.sources.source_wait.set()
                        await saved(await pending)
                        fixture.sources.source_wait = None
                        passed("single_claim_concurrent_duplicate_submit")

                        # Exact owner before source or SQL admission.
                        direct = owners[0]._direct
                        assert (
                            direct is not None
                            and direct.controlled_research is not None
                        )
                        from game_market_intel.research_reports.cost_policy import (
                            ResearchCostUnavailable,
                        )
                        from game_market_intel.services import (
                            selected_igdb_steam_research_report as store_service,
                        )

                        selected = store_service.SelectedIgdbSteamResearchReportRequest(
                            **request
                        )
                        before = ledger(), len(model.requests), fixture.arrivals
                        try:
                            await direct.generate(
                                cast(Any, family), selected, owner=UUID(int=99)
                            )
                        except ResearchCostUnavailable:
                            pass
                        else:
                            raise AssertionError("Wrong owner admitted")
                        assert before == (
                            ledger(),
                            len(model.requests),
                            fixture.arrivals,
                        )
                        other_path = (
                            "/api/v1/research-reports/igdb-steam-store-profile"
                            if feedback
                            else (
                                "/api/v1/research-reports/"
                                "igdb-steam-store-player-feedback"
                            )
                        )
                        for path in (
                            other_path,
                            other_path + "/user-page",
                            "/api/v1/research-reports/igdb-game-profile",
                        ):
                            assert (await post(path, request)).status_code == 503
                        with admin.begin() as c:
                            c.execute(
                                text(
                                    "UPDATE gmi.users SET status='disabled' "
                                    "WHERE user_id=:owner"
                                ),
                                {"owner": owner},
                            )
                        assert (await post(DIRECT, request)).status_code != 200
                        with admin.begin() as c:
                            c.execute(
                                text(
                                    "UPDATE gmi.users SET status='active' "
                                    "WHERE user_id=:owner"
                                ),
                                {"owner": owner},
                            )
                        assert before == (
                            ledger(),
                            len(model.requests),
                            fixture.arrivals,
                        )
                        passed(
                            "wrong_owner_disabled_user_and_closed_families_no_effects"
                        )

                        from tools.verification.steam_store_boundaries import (
                            store_boundaries,
                        )

                        await store_boundaries(
                            client,
                            headers,
                            direct,
                            owner,
                            fixture,
                            model,
                            ledger,
                            post,
                            saved,
                            browser_root,
                            evidence,
                            feedback=feedback,
                        )
                        passed(
                            "cross_permit_profile_restart_capacity_eviction_deletion"
                        )
                        model.on_call = lambda: now.__setitem__(
                            0, datetime.fromisoformat(profile["end"])
                        )
                        before, calls = ledger(), len(model.requests)
                        response = await post(DIRECT, request)
                        assert (
                            response.status_code != 200
                            and len(model.requests) == calls + 1
                        )
                        assert ledger()[0] == before[0] + 43700 and ledger()[1:3] == (
                            0,
                            0,
                        )
                        before, arrivals = ledger(), fixture.arrivals
                        assert (await post(DIRECT, request)).status_code != 200
                        assert ledger() == before and fixture.arrivals == arrivals
                        passed(
                            "expired_window_blocks_next_dispatch_known_settlement_close_remain"
                        )
                    else:
                        fixture.case = "ok"
                        original = model.create

                        def unknown(**kwargs: Any) -> dict[str, Any]:
                            raw = original(**kwargs)
                            raw["usage"]["input_tokens"] = True
                            return raw

                        model.create = unknown
                        before = ledger()
                        failed = await post(DIRECT, request)
                        assert (
                            failed.status_code == 503
                            and failed.json()["errors"][0]["code"]
                            == "research_attempt_uncertain"
                        )
                        assert (
                            ledger()[0] == before[0]
                            and ledger()[1] > 0
                            and ledger()[2] == 1
                        )
                        before = ledger()
                        configure(None)
                        assert ledger() == before
                        passed("unknown_retained_no_refund_or_ledger_reset")
                    attempts = [
                        json.loads(line)
                        for line in receipts
                        if json.loads(line).get("category") == "steam.store.page"
                    ]
                    assert len(attempts) == fixture.arrivals
                    assert all(
                        "https://" not in json.dumps(item)
                        and str(app_id) not in json.dumps(item)
                        for item in attempts
                    )
                    review_attempts = [
                        json.loads(line)["category"]
                        for line in receipts
                        if json.loads(line).get("event") == "http_attempt"
                        and json.loads(line)
                        .get("category", "")
                        .startswith("steam.reviews.")
                    ]
                    assert review_attempts == fixture.review_arrivals
                    assert bool(review_attempts) is feedback
                    assert all(
                        "PRIVATE-REVIEW-AUTHOR" not in json.dumps(item)
                        and "PRIVATE-RECOMMENDATION" not in json.dumps(item)
                        for item in model.requests
                    )
                    evidence.setdefault("reviews_attempts", []).append(
                        {
                            "game": index,
                            "mock_arrivals": len(fixture.review_arrivals),
                            "safe_attempts": len(review_attempts),
                            "categories": sorted(set(review_attempts)),
                        }
                    )
                    dispatches = len(model.requests)
                    evidence["business"]["model_dispatches"] += dispatches
                    evidence.setdefault("store_attempts", []).append(
                        {
                            "game": index,
                            "mock_arrivals": fixture.arrivals,
                            "safe_attempts": len(attempts),
                        }
                    )
                    passed(
                        f"game_{index}_default_factory_request_hook_independent_arrivals"
                    )
        if index == 2:
            before = ledger(), len(model.requests), fixture.arrivals
            closed_values = dict(values, GMI_BFF_RESEARCH_MODE="closed")
            with patch.object(protected_app, "BffApplicationResources", observe):
                closed = protected_app.create_protected_app(
                    closed_values,
                    factories=factories,
                    controlled_account_activation=True,
                )
            async with closed.router.lifespan_context(closed):
                assert (
                    owners[-1]._controlled is not None
                    and owners[-1]._controlled.config.mode == "closed"
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(
                        RenderFreeIngress(closed, host=origin.removeprefix("https://"))
                    ),
                    base_url=origin.replace("https:", "http:"),
                ) as client:
                    for path in (DIRECT, BROWSER, REGEN_BROWSER, RUN):
                        assert (
                            await client.post(path, headers=headers, content=b"unread")
                        ).status_code == 503
            assert before == (ledger(), len(model.requests), fixture.arrivals)
            passed(
                "closed_restart_residual_config_no_network_seed_migration_or_unknown_release"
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
            asyncio.run(exercise_game(1, "Synthetic Quest", 1942, 1145360))
            asyncio.run(exercise_game(2, "Synthetic Horizon", 9876, 765432))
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
    parser.add_argument("--feedback", action="store_true")
    args = parser.parse_args()
    verify(args.container, args.output, feedback=args.feedback)

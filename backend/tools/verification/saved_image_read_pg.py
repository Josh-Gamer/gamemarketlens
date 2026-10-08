"""Restricted saved-image reader adoption and protected HTTP; synthetic only."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.storage.postgresql import saved_image_read_catalog as catalog
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.finite_model_risk_pg import verify as bootstrap
from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.native_identity_http import verify as verify_http
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.provider_entry_parity_http import ParityFixtures
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_profiles import verify as profiles
from tools.verification.saved_visual_pg import receipt

BACKEND = Path(__file__).resolve().parents[2]


def adoption(resources, output, capture):
    admin, runtime, url, roles, receiver, checker, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        before = snapshot_data(admin)
        if capture:
            # Explicit fixture-only catalog discovery; never a runtime allowlist.
            with migration.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
                c.exec_driver_sql(
                    "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                c.execute(text(catalog.DDL))
                c.exec_driver_sql(
                    f"REVOKE ALL ON FUNCTION gmi.{catalog.SIGNATURE} FROM PUBLIC"
                )
                c.exec_driver_sql(
                    f"GRANT EXECUTE ON FUNCTION gmi.{catalog.SIGNATURE} "
                    "TO gmi_authenticated_runtime"
                )
                c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
                c.exec_driver_sql(
                    "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
                )
        else:
            with migration.connect() as c:
                tx = c.begin()
                catalog.install(c)
                tx.rollback()
            assert snapshot_data(admin) == before
            with admin.connect() as c:
                assert (
                    c.scalar(
                        text("SELECT to_regprocedure(:name)"),
                        {"name": "gmi." + catalog.SIGNATURE},
                    )
                    is None
                )
            with migration.begin() as c:
                catalog.install(c)
            with migration.begin() as c:
                catalog.install(c)
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            observed = catalog.snapshot(c)
        (output / "saved-image-catalog.json").write_text(
            json.dumps(observed, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps({"saved_image_catalog_sha256": catalog_fingerprint(observed)}),
            flush=True,
        )
        if capture:
            return
        profiles(resources, "gml-security-v18-finite-risk")
        for engine in (
            runtime.auth_engine,
            runtime.pre_auth_engine,
            runtime.operator_engine,
            receiver,
            checker,
            migration,
        ):
            try:
                with engine.connect() as c:
                    c.execute(
                        text(
                            "SELECT * FROM gmi.read_saved_report_image("
                            "NULL,NULL,NULL,NULL,NULL,NULL)"
                        )
                    )
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
            else:
                raise AssertionError("Unexpected saved image execution privilege")
        with admin.connect() as c:
            c.exec_driver_sql(
                f"GRANT EXECUTE ON FUNCTION gmi.{catalog.SIGNATURE} TO PUBLIC"
            )
            try:
                catalog.admit(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded image privileges admitted")
            c.rollback()
    finally:
        migration.dispose()


async def images(
    admin, runtime, client, post, headers, saved, scenario, trial, *, report_indices
):
    def snapshot():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT admission_id,owner_user_id,report_id,"
                    "configuration,claims,closed,"
                    "md5(web_cache),md5(pdf_cache) "
                    "FROM gmi.saved_report_visual_admissions ORDER BY admission_id"
                )
            ).all()

    results = []
    for index in (0, 1):
        report = saved[index][report_indices[index]]
        path = "/api/v1/reports/" + report + "/presentation"
        before, calls = snapshot(), tuple(scenario.calls)
        missing = await post(path + "?read=saved", {}, index)
        assert (
            missing.status_code == 404
            and missing.json()["errors"][0]["code"] == "image_not_saved"
        )
        assert snapshot() == before and tuple(scenario.calls) == calls
        first = await post(path, {}, index)
        assert first.status_code == 200 and receipt(first)["consumed"]
        before, calls = snapshot(), tuple(scenario.calls)
        for query in ("?read=saved", "?read=saved&view=thumbnail"):
            response = await post(path + query, {}, index)
            assert response.status_code == 200, (
                response.status_code,
                response.text[:100],
            )
            proof = receipt(response)
            assert (
                proof["cache_reused"]
                and not proof["consumed"]
                and not proof["requests"]
            )
            assert len(response.headers["x-gml-image-report-sha256"]) == 64
            foreign = await post(path + query, {}, 1 - index)
            assert (
                foreign.status_code == 404
                and foreign.json()["errors"][0]["code"] == "report_not_found"
            )
        assert snapshot() == before and tuple(scenario.calls) == calls
        with admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT admission_id,owner_user_id,web_cache,configuration,"
                    "display_ends_at,starts_at,ends_at "
                    "FROM gmi.saved_report_visual_admissions WHERE report_id=:r"
                ),
                {"r": report},
            ).one()
        key = {"a": row[0]}
        for assignment, expected, code in (
            ("web_cache=NULL", 404, "image_not_saved"),
            ("web_cache=decode('000102','hex')", 502, "image_invalid"),
            (
                "starts_at=statement_timestamp()-interval '2 hours',"
                "ends_at=statement_timestamp()-interval '1 hour',"
                "display_ends_at=statement_timestamp()-interval '1 second'",
                410,
                "image_expired",
            ),
            (
                "configuration=jsonb_set(configuration,'{canonical_sha256}',to_jsonb(repeat('f',64)))",
                409,
                "image_changed",
            ),
            ("closed=true", 409, "image_denied"),
        ):
            # Synthetic faults preserve and restore every modified field.
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.saved_report_visual_admissions SET "
                        + assignment
                        + " WHERE admission_id=:a"
                    ),
                    key,
                )
            faulty = snapshot()
            response = await post(path + "?read=saved", {}, index)
            assert response.status_code == expected, (code, response.status_code)
            assert response.json()["errors"][0]["code"] == code
            assert snapshot() == faulty and tuple(scenario.calls) == calls
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.saved_report_visual_admissions "
                        "SET web_cache=:bytes,"
                        "configuration=CAST(:config AS jsonb),display_ends_at=:expiry,"
                        "starts_at=:start,ends_at=:end,closed=false "
                        "WHERE admission_id=:a"
                    ),
                    {
                        **key,
                        "bytes": row[2],
                        "config": json.dumps(row[3]),
                        "expiry": row[4],
                        "start": row[5],
                        "end": row[6],
                    },
                )
            recovered = await post(path + "?read=saved", {}, index)
            assert recovered.status_code == 200
        assert snapshot() == before and tuple(scenario.calls) == calls
        # No admission-row write lock is needed by saved-only reads.
        with admin.begin() as blocker:
            blocker.execute(
                text(
                    "SELECT 1 FROM gmi.saved_report_visual_admissions "
                    "WHERE admission_id=:a FOR UPDATE"
                ),
                key,
            )
            assert (await post(path + "?read=saved", {}, index)).status_code == 200
        results.append(
            {"owner": index, "saved_only": True, "finite_fault_recovery": True}
        )
    # The independent PDF first acquisition is bounded; its repeat is cached.
    report = saved[0][report_indices[0]]
    first_pdf = await post("/api/v1/reports/" + report + "/pdf", {})
    assert first_pdf.status_code == 200 and receipt(first_pdf)["consumed"]
    calls, before = tuple(scenario.calls), snapshot()
    cached_pdf = await post("/api/v1/reports/" + report + "/pdf", {})
    assert cached_pdf.status_code == 200 and receipt(cached_pdf)["cache_reused"]
    assert not receipt(cached_pdf)["requests"]
    assert tuple(scenario.calls) == calls and snapshot() == before
    print(
        json.dumps(
            {
                "saved_image_cases": results,
                "pdf_independent_cache": True,
                "real_provider_calls": 0,
                "production_sql": 0,
            }
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.saved_image_read_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--capture"] if args.capture else []),
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=300,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        bootstrap(resources, args.output / "predecessor", catalog_only=True)
        adoption(resources, args.output, args.capture)
        if args.capture:
            return
        with Session(resources[1].operator_engine) as session:
            configure_synthetic_cost(
                session,
                current_cost_policy(synthetic=True),
                limit=1000,
                concurrent=1,
                enabled=False,
            )
            session.commit()
        with resources[1].operator_engine.begin() as c:
            digest = c.scalar(
                text(
                    "SELECT encode(sha256(convert_to(coalesce("
                    "(SELECT to_jsonb(t)::text "
                    "FROM gmi.model_risk_control t WHERE singleton=1),"
                    "'null'),'UTF8')),'hex')"
                )
            )
            c.execute(
                text("SELECT gmi.configure_model_risk(:digest,true,1,3,10000000000)"),
                {"digest": digest},
            )
        with (
            patch(
                "tools.verification.native_identity_http.JointSdkMock",
                partial(JointSdkMock, background=True),
            ),
            patch(
                "tools.verification.native_identity_http.TrialFixtures", ParityFixtures
            ),
            patch("tools.verification.native_visual_http.verify_visuals", images),
        ):
            asyncio.run(verify_http(resources, visuals=True))


if __name__ == "__main__":
    main()

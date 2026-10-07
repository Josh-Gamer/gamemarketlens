"""Bounded current-schema cached-image contention reproduction; synthetic only."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from collections import Counter
from functools import partial
from pathlib import Path
from time import monotonic, sleep
from typing import Any
from unittest.mock import patch

from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
    FINITE_RISK_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tools.verification.finite_model_risk_pg import verify as bootstrap
from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.native_identity_http import verify as verify_http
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


async def probe(
    admin: Any,
    runtime: Any,
    client: Any,
    post: Any,
    headers: Any,
    saved: Any,
    scenario: Any,
    trial: Any,
    *,
    report_indices: Any,
    output: Path,
    candidate: bool,
) -> None:
    # Prepare both independent owners through the actual protected image route.
    # This probe does not invoke the old manual-cleanup fixture: SC17 now owns
    # automatic expiry, so its exact manual-deletion count is no longer stable.
    for index in (0, 1):
        selected = saved[index][report_indices[index]]
        path = "/api/v1/reports/" + selected + "/presentation"
        calls_before = tuple(scenario.calls)
        denied = await post(path, {}, 1 - index)
        assert denied.status_code == 404
        assert tuple(scenario.calls) == calls_before
        first = await post(path, {}, index)
        assert first.status_code == 200, first.status_code
        assert not receipt(first)["cache_reused"]
        calls_before = tuple(scenario.calls)
        reused = await post(path, {}, index)
        assert reused.status_code == 200 and receipt(reused)["cache_reused"]
        assert tuple(scenario.calls) == calls_before
    report = saved[1][report_indices[1]]
    path = "/api/v1/reports/" + report + "/presentation"
    with admin.connect() as connection:
        owner = connection.scalar(
            text(
                "SELECT owner_user_id FROM gmi.saved_report_visual_admissions "
                "WHERE report_id=:report"
            ),
            {"report": report},
        )

    def snapshot() -> Any:
        with admin.connect() as connection:
            return connection.execute(
                text(
                    "SELECT admission_id,configuration,claims,closed,"
                    "md5(web_cache),md5(pdf_cache) "
                    "FROM gmi.saved_report_visual_admissions ORDER BY admission_id"
                )
            ).all()

    before = snapshot()
    calls = tuple(scenario.calls)
    queries: Counter[str] = Counter()

    def observe(
        _connection: Any,
        _cursor: Any,
        statement: str,
        _parameters: Any,
        _context: Any,
        _many: Any,
    ) -> None:
        # Classify SQL shape only; never retain SQL parameters or report content.
        labels = (
            "password_business_guard",
            "private_report_visual",
            "saved_report_visual_cache",
            "automatic_reports",
            "automatic_report_artifacts",
        )
        label = next((name for name in labels if name in statement), "other")
        queries[label] += 1

    event.listen(Engine, "before_cursor_execute", observe)
    started = monotonic()
    try:
        baseline = await post(path, {}, 1)
    finally:
        event.remove(Engine, "before_cursor_execute", observe)
    assert baseline.status_code == 200, baseline.status_code
    result: dict[str, Any] = {
        "schema": FINITE_RISK_SECURITY_CONTRACT,
        "baseline_status": baseline.status_code,
        "baseline_elapsed_ms": round((monotonic() - started) * 1000),
        "baseline_sql_statements": dict(queries),
        "held_locks": [],
        "real_provider_calls": 0,
        "production_sql": 0,
    }
    for name, statement, parameters in (
        (
            "owner_read_share",
            "SELECT 1 FROM gmi.users WHERE user_id=:owner FOR SHARE",
            {"owner": owner},
        ),
        (
            "same_image_admission_read_share",
            "SELECT 1 FROM gmi.saved_report_visual_admissions "
            "WHERE report_id=:report FOR SHARE",
            {"report": report},
        ),
    ):
        with admin.begin() as blocker:
            blocker.execute(text(statement), parameters)
            started = monotonic()
            response = await post(path, {}, 1)
            elapsed = round((monotonic() - started) * 1000)
        assert response.status_code == 503, (name, response.status_code)
        codes = [error["code"] for error in response.json().get("errors", [])]
        result["held_locks"].append(
            {
                "lock": name,
                "status": response.status_code,
                "elapsed_ms": elapsed,
                "error_codes": codes,
            }
        )
        recovered = await post(path, {}, 1)
        assert recovered.status_code == 200, (name, recovered.status_code)
    from tools.verification.report_list_contention import probe_library

    result["library_overlap"] = await probe_library(
        client, post, headers, path, candidate=candidate
    )
    if candidate:
        from tools.verification.report_extension_contention import probe_extensions

        result["extension_overlap"] = await probe_extensions(
            admin, owner, client, post, headers, path
        )
        from game_market_intel.storage.report_history_snapshot import (
            StoredAutomaticReportSnapshot,
        )

        original_validate = StoredAutomaticReportSnapshot.validate
        unlocked_validations = 0

        def validate_unlocked(item: StoredAutomaticReportSnapshot) -> Any:
            nonlocal unlocked_validations
            # Independent connection proves neither account nor session locks
            # remain while the canonical validator runs. No rows are changed.
            with admin.begin() as connection:
                for statement in (
                    "SELECT 1 FROM gmi.users WHERE user_id=:owner FOR UPDATE NOWAIT",
                    "SELECT 1 FROM gmi.application_sessions "
                    "WHERE user_id=:owner FOR UPDATE NOWAIT",
                ):
                    connection.execute(text(statement), {"owner": owner})
            unlocked_validations += 1
            return original_validate(item)

        with patch.object(StoredAutomaticReportSnapshot, "validate", validate_unlocked):
            unlocked = await post(path, {}, 1)
        assert unlocked.status_code == 200, unlocked.status_code
        assert unlocked_validations >= 6
        result["validations_with_independent_exclusive_lock"] = unlocked_validations
        started = monotonic()
        parallel = await asyncio.gather(*(post(path, {}, 1) for _ in range(4)))
        statuses = [response.status_code for response in parallel]
        assert statuses == [200] * 4, statuses
        result["same_owner_parallel_statuses"] = statuses
        result["same_owner_parallel_elapsed_ms"] = round((monotonic() - started) * 1000)

        def slow_validation(item: StoredAutomaticReportSnapshot) -> Any:
            # Deliberately exceeds the unchanged 250ms visual lock timeout.
            # This is injected test delay, never claimed as observed CPU cost.
            sleep(0.35)
            return original_validate(item)

        with patch.object(StoredAutomaticReportSnapshot, "validate", slow_validation):
            delayed = await asyncio.gather(*(post(path, {}, 1) for _ in range(4)))
        delayed_statuses = [response.status_code for response in delayed]
        assert delayed_statuses == [200] * 4, delayed_statuses
        result["injected_validation_delay_ms"] = 350
        result["delayed_validation_parallel_statuses"] = delayed_statuses
        with runtime.operator_engine.begin() as connection:
            connection.execute(
                text("SELECT gmi.configure_private_research('revoke',:trial,:owner)"),
                {"trial": trial, "owner": owner},
            )
        try:
            denied = await post(path, {}, 1)
            assert denied.status_code == 404, denied.status_code
        finally:
            with runtime.operator_engine.begin() as connection:
                connection.execute(
                    text(
                        "SELECT gmi.configure_private_research('grant',:trial,:owner)"
                    ),
                    {"trial": trial, "owner": owner},
                )
        assert (await post(path, {}, 1)).status_code == 200
        result["membership_revocation_denied_and_regrant_reuses_cache"] = True
    assert snapshot() == before
    assert tuple(scenario.calls) == calls
    result["unchanged_grants_claims_cache"] = True
    result["new_image_requests_during_probes"] = 0
    (output / "contention.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.visual_read_contention_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                *(["--candidate"] if args.candidate else []),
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
        profiles(resources, FINITE_RISK_SECURITY_CONTRACT)
        with Session(resources[1].operator_engine) as session:
            configure_synthetic_cost(
                session,
                current_cost_policy(synthetic=True),
                limit=1000,
                concurrent=1,
                enabled=False,
            )
            session.commit()
        with resources[1].operator_engine.begin() as connection:
            digest = connection.scalar(
                text(
                    "SELECT encode(sha256(convert_to(coalesce("
                    "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                    "WHERE singleton=1),'null'),'UTF8')),'hex')"
                )
            )
            connection.execute(
                # Local synthetic requests retain the full production-sized
                # reservation. This fixture never calls an external provider.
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
            patch(
                "tools.verification.native_visual_http.verify_visuals",
                partial(probe, output=args.output, candidate=args.candidate),
            ),
        ):
            asyncio.run(verify_http(resources, visuals=True))


if __name__ == "__main__":
    main()

"""Dedicated synthetic PG: exact expiry cleanup and separate readback only."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.visual_cache_schema import (
    upgrade_visual_cache_schema,
)
from game_market_intel.storage.postgresql.visual_retry_schema import (
    upgrade_visual_retry_schema,
)
from game_market_intel.storage.postgresql.visual_schema import _install_visual_schema_v1
from tools.saved_visual_cleanup_protocol import CleanupOrder, SavedVisualCleanup
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.publication_fixtures import canonical
from tools.verification.r6_browser_database import database
from tools.verification.saved_visual_cases import adopt, configuration
from tools.verification.saved_visual_pg import ledger, seed

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output):
    admin, runtime, url, roles, _, _, owners = resources
    migration = create_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration")),
        poolclass=NullPool,
        hide_parameters=True,
    )
    operator = create_engine(
        runtime.operator_engine.url, poolclass=NullPool, hide_parameters=True
    )
    try:
        with migration.begin() as connection:
            _install_visual_schema_v1(connection)
            upgrade_visual_retry_schema(connection)
        with migration.connect() as connection:
            pg._run_alembic(connection, "upgrade", "r6sc0028")
        with migration.begin() as connection:
            upgrade_visual_cache_schema(connection)
        value = JointReportExport.model_validate_json(canonical("rich-artwork"))
        candidates = [seed(admin, owner, value) for owner in owners]
        now = datetime.now(UTC).replace(microsecond=0)
        configs = [
            replace(
                configuration(owner, candidate),
                version="saved-report-visual-v2",
                ends_at=now + timedelta(seconds=10),
                display_ends_at=now + timedelta(seconds=11 if index == 0 else 90),
            )
            for index, (owner, candidate) in enumerate(zip(owners, candidates))
        ]
        for config in configs:
            adopt(runtime, config)
            with admin.begin() as connection:
                # Synthetic bytes only; this test owns deletion, not image decoding.
                connection.execute(
                    text(
                        "UPDATE gmi.saved_report_visual_admissions "
                        "SET web_cache=:web,pdf_cache=:pdf,"
                        "claims=CAST(:claims AS jsonb) WHERE admission_id=:id"
                    ),
                    {
                        "id": config.admission_id,
                        "web": b"synthetic-web",
                        "pdf": b"synthetic-pdf",
                        "claims": json.dumps(
                            {"web": {"used": True}, "pdf": {"used": True}}
                        ),
                    },
                )

        def snapshot(config):
            with admin.connect() as connection:
                return tuple(
                    connection.execute(
                        text(
                            "SELECT configuration,claims,closed,web_cache,pdf_cache "
                            "FROM gmi.saved_report_visual_admissions "
                            "WHERE admission_id=:id"
                        ),
                        {"id": config.admission_id},
                    ).one()
                )

        def originals():
            with admin.connect() as connection:
                return (
                    tuple(connection.execute(pg._REPORT_TABLE.select()).all()),
                    tuple(connection.execute(pg._ARTIFACT_TABLE.select()).all()),
                )

        original_bytes = originals()
        target, sentinel = configs
        # Retain the other owner's exact cache throughout this cleanup.
        before, other_before, ledger_before = (
            snapshot(target),
            snapshot(sentinel),
            ledger(admin),
        )
        order = CleanupOrder(
            target,
            target.release_ends_at,
            target.release_ends_at + timedelta(minutes=5),
        )
        service = SavedVisualCleanup(migration, operator)
        early = service.run(order, "close")
        assert early["outcome"] == "outside_window"
        assert early["mutation_attempts"] == 0
        # The SQL dispatch guard also rejects a premature call independently.
        assert service.close(order, url.database) is False
        assert snapshot(target) == before and snapshot(sentinel) == other_before
        remaining = (target.release_ends_at - datetime.now(UTC)).total_seconds()
        if remaining > 0:
            time.sleep(remaining + 0.1)
        mismatch = service.run(
            replace(order, config=replace(target, owner_user_id=owners[1])), "close"
        )
        assert mismatch["outcome"] == "target_or_window_mismatch"
        assert mismatch["mutation_attempts"] == 0
        absent = service.run(
            replace(order, config=replace(target, admission_id=owners[0])), "close"
        )
        assert absent["outcome"] == "unavailable"
        assert absent["mutation_attempts"] == 0
        result = service.run(order, "close")
        assert result["verified_cleared"] is True, result
        assert result["transaction"] == "commit_confirmed"
        assert result["mutation_attempts"] == 1 and result["claims_unchanged"] is True
        after = snapshot(target)
        assert after[:2] == before[:2] and after[2:] == (True, None, None)
        assert snapshot(sentinel) == other_before and ledger(admin) == ledger_before
        assert originals() == original_bytes
        repeated = SavedVisualCleanup(migration, operator).run(order, "close")
        assert repeated["verified_cleared"] is True
        assert repeated["mutation_attempts"] == 0
        inspected = SavedVisualCleanup(migration, operator).run(order, "readback")
        assert inspected["verified_cleared"] is True
        assert inspected["mutation_attempts"] == 0
        (output / "synthetic-cleanup-receipt.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(
            "PASS: real PG cutoff guards, wrong/absent target, exact close, "
            "fresh-connection readback, claims/config/other-owner/ledger unchanged, "
            "reconstruction and readback-only zero writes; providers=0.",
            flush=True,
        )
    finally:
        migration.dispose()
        operator.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    assert args.output.is_absolute()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.verification.saved_visual_cleanup_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        verify(resources, args.output)


if __name__ == "__main__":
    main()

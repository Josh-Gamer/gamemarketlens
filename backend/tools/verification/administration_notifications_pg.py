"""Bounded offline SC29 preparation and notification component acceptance."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from game_market_intel.storage.postgresql.account_restoration_catalog import (
    REVISION as PREDECESSOR,
)
from game_market_intel.storage.postgresql.account_restoration_catalog import (
    admit_restoration_catalog,
)
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    notification_snapshot,
)
from game_market_intel.storage.postgresql.administration_notification_upgrade import (
    install,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, mode):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", PREDECESSOR)
        if mode == "runtime":
            from tools.verification.administration_notification_runtime import (
                verify as runtime,
            )

            result = runtime(resources, migration, proofs)
            (output / "notification-result.json").write_text(
                json.dumps(result, indent=2) + "\n", encoding="utf-8"
            )
            print(json.dumps(result), flush=True)
            return
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_restoration_catalog(c)
        assert snapshot_data(admin) == before
        elevated = None
        historical = None
        if mode in {"components", "edges"}:
            from tools.verification.administration_identity_cases import (
                verify as identity,
            )

            elevated = identity(resources, proofs)
            if mode == "edges":
                from tools.verification.administration_notification_edges import (
                    historical_before,
                )

                historical = historical_before(resources, elevated[0])
        before_install = snapshot_data(admin)
        with migration.begin() as c:
            install(c)
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k in before_install} == before_install
        with admin.connect() as c:
            snapshot = notification_snapshot(c)
            counts = {
                k: len(v) for k, v in snapshot["catalog"].items() if isinstance(v, list)
            }
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == (
                "gml-security-v29-administration-notifications"
            )
        result = dict(
            scope="isolated preparation; NOT final migration or runtime acceptance",
            fingerprint=catalog_fingerprint(snapshot),
            counts=counts,
            relations=len(snapshot["relations"]),
            triggers=len(snapshot["triggers"]),
            rollback_preserves_predecessor=True,
            live_provider_calls=0,
        )
        (output / "notification-capture.json").write_text(
            json.dumps(dict(result=result, snapshot=snapshot), indent=2) + "\n",
            encoding="utf-8",
        )
        if mode in {"components", "edges"}:
            from tools.verification.administration_notification_cases import (
                verify as cases,
            )

            assert elevated is not None
            if mode == "edges":
                from tools.verification.administration_notification_edges import (
                    historical_after,
                )
                from tools.verification.administration_notification_edges import (
                    verify as edges,
                )

                assert historical is not None
                historical_after(resources, elevated[0], historical)
            result.update(cases(resources, elevated, proofs[2]))
            if mode == "edges":
                result.update(edges(resources, elevated, proofs[2]))
            result["scope"] = "isolated component acceptance; final migration pending"
        (output / "notification-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--mode", choices=("prepare", "components", "edges", "runtime"), required=True
    )
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.administration_notifications_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--mode",
                args.mode,
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
            check=False,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert args.output.is_absolute() and not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        verify(resources, args.output, args.mode)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        chain = []
        current = error
        while current is not None and len(chain) < 5:
            trace = current.__traceback__
            frames = []
            while trace is not None:
                code = trace.tb_frame.f_code
                frames.append(
                    [Path(code.co_filename).name, code.co_name, trace.tb_lineno]
                )
                trace = trace.tb_next
            chain.append(
                dict(
                    failure=type(current).__name__,
                    sqlstate=getattr(getattr(current, "orig", None), "sqlstate", None),
                    frames=frames,
                )
            )
            current = current.__cause__ or current.__context__
        print(json.dumps(dict(failure_chain=chain)), flush=True)
        raise SystemExit(1) from None

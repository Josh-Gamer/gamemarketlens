"""Bounded personal-risk component proof on a fresh labelled PostgreSQL 18.6.

Fixture writes below use the isolated owner only, with strict product objects.
This is not application startup, a final SC26 migration or live acceptance.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductExecutionBinding,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.public_product_configuration import (
    PUBLIC_COOLDOWN,
    PUBLIC_DAILY_LIMITS,
)
from game_market_intel.public_product_cooldown import ProductCooldown, product_cooldown
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.storage.postgresql.public_product_risk_upgrade import install
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from tests.unit.test_daily_product_usage import attempt
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.daily_product_policy_cases import configure
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]
READ = text("SELECT statement_timestamp(),gmi.public_product_cooldown(:owner)")
UPDATE = text(
    "UPDATE gmi.daily_product_attempts SET revision=revision+1,"
    "state=CAST(:state AS jsonb),updated_at=clock_timestamp() "
    "WHERE owner_user_id=:owner AND attempt_id=:id"
)


def insert(c, item):
    usage = DailyUsage.from_attempts(item.owner_user_id, item.window, (item,))
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
            "VALUES(:owner,:day,CAST(:usage AS jsonb)) ON CONFLICT DO NOTHING"
        ),
        dict(
            owner=item.owner_user_id, day=item.window.day, usage=usage.model_dump_json()
        ),
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_attempts"
            "(owner_user_id,attempt_id,day,revision,state,created_at,updated_at) "
            "VALUES(:owner,:id,:day,1,CAST(:state AS jsonb),:created,:updated)"
        ),
        dict(
            owner=item.owner_user_id,
            id=item.attempt_id,
            day=item.window.day,
            state=item.model_dump_json(),
            created=item.created_at,
            updated=item.closed_at,
        ),
    )


def update(c, item):
    assert (
        c.execute(
            UPDATE,
            dict(
                owner=item.owner_user_id,
                id=item.attempt_id,
                state=item.model_dump_json(),
            ),
        ).rowcount
        == 1
    )


def compare(admin, owner, items):
    with admin.connect() as c:
        now, raw = c.execute(READ, {"owner": owner}).one()
    expected = product_cooldown(
        AccountProductPolicy(owner, False), items, PUBLIC_COOLDOWN, now=now
    )
    actual = (
        None if raw is None else ProductCooldown.model_validate_json(json.dumps(raw))
    )
    assert actual == expected
    return actual


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, receiver, checker, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
            admit_session_idle60_catalog(c)
        now = datetime.now(UTC)
        groups = []
        for index, owner in enumerate(owners):
            values = []
            for n in range(3):
                closed = now - timedelta(minutes=10 - n, hours=4 if index == 2 else 0)
                value = attempt(
                    7000 + index * 10 + n,
                    owner=owner,
                    now=closed - timedelta(seconds=1),
                )
                if index == 1:
                    binding = ProductExecutionBinding(
                        kind="research",
                        request=ModelRequestBinding(
                            operation_id=value.attempt_id,
                            stage="extraction",
                            model="synthetic-model",
                            request_sha256="a" * 64,
                        ),
                    )
                    value = value.claim_bound(binding, value.created_at)
                else:
                    value = value.dispatch("extraction", value.created_at)
                values.append(value.fail_after_fencing(closed))
            groups.append(values)
        with admin.begin() as c:
            for values in groups:
                for value in values:
                    insert(c, value)
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_session_idle60_catalog(c)
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            install(c)
        after = snapshot_data(admin)
        assert {
            k: v for k, v in after.items() if k != "product_personal_risk"
        } == before
        assert len(after["product_personal_risk"]) == 9
        assert sum(item["pending"] for item in after["product_personal_risk"]) == 6
        with admin.connect() as c:
            assert c.execute(READ, {"owner": owners[0]}).one()[1] is None
        for key, bad in (
            ("successful_reports", 6),
            ("paid_attempts", 9),
            ("risk_units", 11_000_000_000),
        ):
            altered = {**PUBLIC_DAILY_LIMITS.model_dump(), key: bad}
            try:
                configure(runtime.operator_engine, altered)
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "P0001"
            else:
                raise AssertionError("Approved version accepted different parameters.")
        configure(runtime.operator_engine, PUBLIC_DAILY_LIMITS.model_dump())
        first = compare(admin, owners[0], groups[0])
        assert first is not None and first.qualifying_products == 3
        assert compare(admin, owners[0], groups[0]) == first
        assert compare(admin, owners[1], groups[1]) is None
        assert compare(admin, owners[2], groups[2]) is None

        denied = 0
        for engine in (
            runtime.authenticated_engine,
            runtime.auth_engine,
            runtime.pre_auth_engine,
            runtime.operator_engine,
            receiver,
            checker,
        ):
            for sql in (
                "SELECT gmi.public_product_cooldown(:owner)",
                "SELECT * FROM gmi.product_personal_risk WHERE owner_user_id=:owner",
            ):
                try:
                    with engine.connect() as c:
                        c.execute(text(sql), {"owner": owners[0]}).all()
                except DBAPIError as error:
                    assert getattr(error.orig, "sqlstate", None) == "42501"
                    denied += 1
                else:
                    raise AssertionError(
                        "A runtime principal read internal risk directly."
                    )

        # One owner's uncommitted fee evidence must not block another owner's
        # projection/read. A one-second SQL timeout bounds this lock-isolation case.
        settled = groups[0][2].reconcile("extraction", 2, datetime.now(UTC))
        other = groups[1][2]
        confirmed = other.confirm_invocation(
            other.stages[0].execution, datetime.now(UTC)
        )
        with admin.begin() as writer:
            update(writer, settled)
            with admin.begin() as independent:
                independent.execute(text("SET LOCAL statement_timeout='1s'"))
                update(independent, confirmed)
                independent.execute(READ, {"owner": owners[1]}).one()
            # Readers observe the committed old projection without waiting.
            assert compare(admin, owners[0], groups[0]) == first
        groups[0][2] = settled
        groups[1][2] = confirmed
        assert compare(admin, owners[0], groups[0]) is None
        assert compare(admin, owners[1], groups[1]) is None
        with admin.begin() as c:
            for i in (0, 1):
                item = groups[1][i]
                groups[1][i] = item.confirm_invocation(
                    item.stages[0].execution, datetime.now(UTC)
                )
                update(c, groups[1][i])
        late = compare(admin, owners[1], groups[1])
        assert late is not None
        assert late.triggered_at == groups[1][2].closed_at
        assert late.recovers_at == late.triggered_at + timedelta(hours=3)

        # Repeated updates cannot move immutable closure or create a second row.
        item = groups[1][2]
        with admin.begin() as c:
            update(c, item)
        assert compare(admin, owners[1], groups[1]) == late
        with admin.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM gmi.product_personal_risk")) == 9
            assert c.scalar(
                text(
                    "SELECT bool_and(relrowsecurity AND relforcerowsecurity) "
                    "FROM pg_class WHERE oid='gmi.product_personal_risk'::regclass"
                )
            )
        result = dict(
            scope="isolated personal-risk component; final migration/startup pending",
            rollback=True,
            predecessor_data_preserved=True,
            backfill_rows=9,
            runtime_permission_denials=denied,
            cross_owner_lock_isolation=True,
            sql_matches_domain=True,
            unknown_fee_and_expiry_retained=True,
            production_sql=0,
            live_provider_calls=0,
        )
        output.mkdir(parents=True, exist_ok=True)
        (output / "public-risk-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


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
                "tools.verification.public_product_risk_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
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
        verify(resources, args.output)


if __name__ == "__main__":
    main()

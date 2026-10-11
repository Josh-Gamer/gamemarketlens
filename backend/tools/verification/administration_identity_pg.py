"""Bounded administration identity proof on fresh labelled PostgreSQL 18.6.

No production identity, provider calls, grants or public parameters are adopted.
Grants and revocations use the controlled migration-only interface. The complete
management application, final catalog and production adoption remain separate.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.storage.postgresql import (
    administration_admission_upgrade,
    administration_allowance_schema,
    administration_allowance_upgrade,
    administration_incident_schema,
    administration_incident_upgrade,
    administration_recovery_schema,
    administration_recovery_upgrade,
    public_product_risk_schema,
    public_product_risk_upgrade,
)
from game_market_intel.storage.postgresql.administration_identity_schema import (
    TABLES,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import install
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from game_market_intel.storage.postgresql.session_idle60_transition_sql import CONTRACT
from tools.verification import administration_admission_cases as admissions
from tools.verification import administration_allowance_cases as allowances
from tools.verification import administration_attention_cases as attention
from tools.verification import administration_attention_http_cases as attention_http
from tools.verification import (
    administration_attention_summary_cases as attention_summary,
)
from tools.verification import administration_backfill_cases as historical
from tools.verification import administration_grant_cases as grants
from tools.verification import administration_http_cases as http_cases
from tools.verification import administration_identity_cases as cases
from tools.verification import administration_incident_cases as incidents
from tools.verification import administration_incident_read_cases as incident_reads
from tools.verification import administration_operation_state_cases as operation_states
from tools.verification import administration_principal_cases as principals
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
COMPONENT_TABLES = (
    *TABLES,
    grants.TABLE,
    *administration_allowance_schema.TABLES,
    *administration_incident_schema.TABLES,
    *administration_recovery_schema.TABLES,
    public_product_risk_schema.TABLE,
)
GUARD = text("SELECT (gmi.administration_guard(:owner,:capability)).user_id")


def permissions(resources):
    _, runtime, _, _, receiver, checker, owners = resources
    denied = 0
    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        commands = [f"SELECT * FROM gmi.{name}" for name in COMPONENT_TABLES]
        commands.extend(
            (
                "SELECT gmi.administration_identity(:owner)",
                "SELECT gmi.administration_guard(:owner,'observe')",
                "SELECT gmi.administration_record(:request,:owner,'access_read','{}')",
                "SELECT gmi.administration_allowance_state(:owner)",
                "SELECT gmi.administration_allowance_lock(:owner,:owner,'observe')",
                "SELECT gmi.read_administration_allowance(:owner,:owner,:request)",
                "SELECT gmi.read_administration_incidents(:owner,NULL,NULL)",
                "SELECT gmi.read_administration_incident(:owner,:request,0,NULL)",
                "SELECT gmi.read_administration_incident_state(:owner,:request)",
                "SELECT gmi.read_administration_incident_admission(:owner,:request)",
                "SELECT gmi.administration_attention_state(:request,clock_timestamp())",
                "SELECT * FROM gmi.administration_attention_states"
                "(NULL,clock_timestamp())",
                "SELECT gmi.read_administration_attention_summary(:owner)",
                "SELECT gmi.read_administration_incident_attention(:owner,:request)",
                "SELECT gmi.acknowledge_administration_attention"
                "(:owner,:request,1,0,:request)",
                # Even the dedicated runtime needs a validated session proof.
                "SELECT gmi.read_administration_access(:owner,:request)",
            )
        )
        for command in commands:
            with engine.connect() as c:
                try:
                    c.execute(
                        text(command), dict(owner=owners[0], request=uuid4())
                    ).all()
                except DBAPIError as error:
                    assert error.orig.sqlstate == "42501", error.orig.sqlstate
                    denied += 1
                else:
                    raise AssertionError(
                        "Unbound runtime obtained administration access."
                    )
    return denied


def assurance_boundaries(admin, proof):
    for capability in ("observe", "adjust_allowance", "manual_recovery"):
        with admin.begin() as c:
            c.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
            assert (
                cases.invoke(
                    c, proof, GUARD, dict(owner=proof.owner, capability=capability)
                )
                == proof.owner
            )
    # Synthetic timestamp boundary, not a real five-minute provider delay.
    for age, observation_allowed, mutation_allowed in (
        (299, True, True),
        (300, True, False),
        (301, True, False),
    ):
        with admin.connect() as c:
            tx = c.begin()
            c.execute(
                text(
                    "UPDATE gmi.administration_assurances "
                    "SET authenticated_at=clock_timestamp()-make_interval(secs=>:age) "
                    "WHERE session_id=:session"
                ),
                dict(age=age, session=proof.session),
            )
            c.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
            try:
                assert (
                    cases.invoke(
                        c, proof, GUARD, dict(owner=proof.owner, capability="observe")
                    )
                    == proof.owner
                    and observation_allowed
                )
                parameters = dict(owner=proof.owner, capability="adjust_allowance")
                if mutation_allowed:
                    assert cases.invoke(c, proof, GUARD, parameters) == proof.owner
                else:
                    cases.refused(c, proof, GUARD, parameters)
            finally:
                if tx.is_active:
                    tx.rollback()


def revocation_race(resources, proofs, migration):
    admin, runtime, *_ = resources
    first, second = proofs
    started, worker_pid = Event(), []
    revoke_values = grants.parameters(
        admin, first.owner, expected=1, capabilities=[], reason="revoke"
    )

    def revoke():
        with migration.begin() as c:
            c.execute(text("SET LOCAL lock_timeout='8s'"))
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            c.execute(text("SET LOCAL ROLE gmi_schema_owner"))
            worker_pid.append(c.scalar(text("SELECT pg_backend_pid()")))
            started.set()
            result = c.scalar(grants.CONFIGURE, revoke_values)
            assert result["next_revision"] == 2
        return True

    with ThreadPoolExecutor(max_workers=1) as pool:
        with authorization_scope(first), Session(runtime.operator_engine) as held:
            held.execute(text("SET LOCAL statement_timeout='10s'"))
            bind_transaction_authorization(held, first.owner)
            assert held.scalar(cases.ACCESS, dict(owner=first.owner, request=uuid4()))[
                "reauthenticated"
            ]
            holder_pid = held.scalar(text("SELECT pg_backend_pid()"))
            pending = pool.submit(revoke)
            assert started.wait(3), "Revocation worker did not start."
            with admin.connect() as observer:
                until = monotonic() + 3
                while not observer.scalar(
                    text("SELECT :holder=ANY(pg_blocking_pids(:worker))"),
                    dict(holder=holder_pid, worker=worker_pid[0]),
                ):
                    assert monotonic() < until, "Expected owner lock not observed."
                    sleep(0.01)
            # Prove independence while the original lock remains held. This is
            # lock isolation with a bounded guard, not an absolute latency SLA.
            with runtime.operator_engine.begin() as independent:
                independent.execute(text("SET LOCAL statement_timeout='3s'"))
                assert cases.invoke(
                    independent,
                    second,
                    cases.ACCESS,
                    dict(owner=second.owner, request=uuid4()),
                )["reauthenticated"]
            assert not pending.done()
            held.commit()
        assert pending.result(timeout=10)
    cases.refused(
        runtime.operator_engine,
        first,
        cases.ACCESS,
        dict(owner=first.owner, request=uuid4()),
    )


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
            admit_session_idle60_catalog(c)
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            public_product_risk_upgrade.install(c)
            administration_allowance_upgrade.install(c)
            administration_incident_upgrade.install(c)
            administration_admission_upgrade.install(c)
            administration_recovery_upgrade.install(c)
            tx.rollback()
            admit_session_idle60_catalog(c)
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            install(c)
            public_product_risk_upgrade.install(c)
            administration_allowance_upgrade.install(c)
            administration_incident_upgrade.install(c)
            administration_admission_upgrade.install(c)
            administration_recovery_upgrade.install(c)
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k not in COMPONENT_TABLES} == before
        assert all(
            after[name] == []
            for name in COMPONENT_TABLES
            if name != "administration_recovery_control"
        )
        with admin.connect() as c:
            assert c.execute(
                text(
                    "SELECT singleton,enabled,version FROM "
                    "gmi.administration_recovery_control"
                )
            ).all() == [(1, False, "manual-response-review-v1")]
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            for name in COMPONENT_TABLES:
                assert c.scalar(
                    text(
                        "SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
                        "WHERE oid=to_regclass(:name)"
                    ),
                    dict(name="gmi." + name),
                )
        denied = permissions(resources)
        grant_results = grants.verify(resources, migration)
        elevated = cases.verify(resources, proofs)
        attention_summary.empty(resources, elevated[0])
        assurance_boundaries(admin, elevated[0])
        allowance_results = allowances.verify(resources, elevated, proofs[2])
        with principals.web_resources(resources, migration) as (web, principal_results):
            http_results = http_cases.verify(web, elevated, proofs[2])
            incident_results = incidents.verify(web, elevated, proofs[2])
            incident_read_results = incident_reads.verify(web, elevated, proofs[2])
            state_results = operation_states.verify(web, elevated, proofs[2])
            admission_results = admissions.verify(web, elevated, proofs[2])
            attention_results = attention.verify(web, elevated, proofs[2])
            attention_http_results = attention_http.verify(web, elevated, proofs[2])
            summary_results = attention_summary.verify(web, elevated, proofs[2])
        revocation_race(resources, elevated, migration)
        result = dict(
            **summary_results,
            **attention_http_results,
            **attention_results,
            **admission_results,
            **state_results,
            **grant_results,
            **allowance_results,
            **http_results,
            **principal_results,
            **incident_results,
            **incident_read_results,
            scope="isolated guarded HTTP and web principal; final catalog/pool pending",
            migration_rollback=True,
            predecessor_data_preserved=True,
            empty_grants_on_install=True,
            forced_row_security=True,
            runtime_permission_denials=denied,
            password_reauthentication_without_mfa=True,
            exact_challenge_session_identity_and_grant=True,
            audit_and_assurance_atomic_replay=True,
            temporary_oidc_cleanup_preserves_assurance=True,
            sensitive_five_minute_boundary=True,
            grant_revocation_owner_lock_observed=True,
            independent_owner_progress=True,
            production_sql=0,
            live_provider_calls=0,
        )
        (output / "administration-identity-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    from tools.verification import administration_recovery_cases
    from tools.verification.administration_catalog_cases import capture
    from tools.verification.administration_catalog_cases import verify as catalog
    from tools.verification.administration_compatibility_cases import (
        verify as compatibility,
    )
    from tools.verification.administration_product_cases import verify as product

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--historical", action="store_true")
    modes.add_argument("--manual-recovery", action="store_true")
    modes.add_argument("--capture", action="store_true")
    modes.add_argument("--catalog", action="store_true")
    modes.add_argument("--compatibility", action="store_true")
    modes.add_argument("--product", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.administration_identity_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                *(["--historical"] if args.historical else []),
                *(["--manual-recovery"] if args.manual_recovery else []),
                *(["--capture"] if args.capture else []),
                *(["--catalog"] if args.catalog else []),
                *(["--compatibility"] if args.compatibility else []),
                *(["--product"] if args.product else []),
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
        selected = (
            administration_recovery_cases.verify
            if args.manual_recovery
            else (historical.verify if args.historical else verify)
        )
        chosen = (
            capture
            if args.capture
            else product
            if args.product
            else compatibility
            if args.compatibility
            else catalog
            if args.catalog
            else selected
        )
        chosen(resources, args.output)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Keep bounded exception locations, including closed lifecycle wrappers.
        # Never retain arguments, SQL inputs, frame locals or connection values.
        chain = []
        current = error
        while current is not None and len(chain) < 5:
            frames = []
            trace = current.__traceback__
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

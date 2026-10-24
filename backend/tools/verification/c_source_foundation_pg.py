"""Execute inactive C SQL components on isolated SC42, not C adoption proof.

Inventory arithmetic, DDL/function compilation, C-aware collection guards,
rollback and ACLs are covered. New phase writes, source dispatch, fees and recovery
remain separate gates. No replacement guard or production connection is used.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.storage.postgresql import news_collection_schema as news
from game_market_intel.storage.postgresql import (
    news_projection_publication as projection,
)
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    REVISION,
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.news_product_foundation import (
    FUNCTIONS,
    TRANSFORMS,
    install,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tests.unit.test_automatic_news_planning import news_policy
from tests.unit.test_automatic_research_planning import compile
from tools.verification import c_competition_cases, c_policy_cases, c_quote_cases
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.product_jobs_pg import function_inventory
from tools.verification.r6_browser_database import database


def verify(resources, output: Path) -> None:
    _admin, _runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            admit_artwork_catalog(c)

    try:
        # Existing preparation supplies the explicit issuer cutover and the
        # separately adopted visual/administration prerequisites. A direct
        # r5na0027-to-SC42 migration is not a valid seeded-cluster bootstrap.
        proofs, *_ = prepare(
            resources, output / "foundation", schema_preparation=predecessor
        )
    except BaseException:
        migration.dispose()
        raise
    verify_prepared(migration, output, proof=proofs[0])


def verify_prepared(migration, output: Path, *, proof=None) -> None:
    """Verify exact SC42 components; close the caller's restricted engine.

    This split lets a labelled task database retain its valid preparation after
    a component failure. Catalog checks still run before installation and after
    rollback; no migration, credential change or authority bypass is performed.
    """
    passed = []
    try:
        with migration.connect() as c:
            admit_artwork_catalog(c)
            before = function_inventory(c)
            c.rollback()
            with c.begin():
                install(c)
                current = function_inventory(c)
                assert set(current) - set(before) == {row[0] for row in FUNCTIONS}
                for key, value in before.items():
                    if key in TRANSFORMS:
                        assert current[key][0] == TRANSFORMS[key](value[0])
                        assert current[key][1:] == value[1:]
                    else:
                        assert current[key] == value
                passed.append(
                    "ten functions compile; twelve exact replacements preserve ACLs; "
                    "other existing functions unchanged"
                )
                # The migration login intentionally has no direct schema
                # usage. Inspect through its existing no-login function owner.
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                for signature, _definition, public in FUNCTIONS:
                    owner, _acl, definer, settings = current[signature][1:]
                    assert owner == "gmi_auth_function_owner"
                    assert definer == public
                    assert settings == ["search_path=pg_catalog, gmi, pg_temp"]
                    allowed = c.scalar(
                        text(
                            "SELECT has_function_privilege("
                            "'gmi_authenticated_runtime',"
                            "to_regprocedure(:signature),'EXECUTE')"
                        ),
                        dict(signature="gmi." + signature),
                    )
                    assert allowed is public
                for table in (*news.TABLES, projection.TABLE):
                    row = c.execute(
                        text(
                            "SELECT relrowsecurity,relforcerowsecurity,"
                            "has_table_privilege('gmi_authenticated_runtime',"
                            "c.oid,'SELECT'),"
                            "has_table_privilege('gmi_authenticated_runtime',"
                            "c.oid,'INSERT'),"
                            "has_table_privilege('gmi_authenticated_runtime',"
                            "c.oid,'UPDATE') FROM pg_class c "
                            "JOIN pg_namespace n ON n.oid=c.relnamespace "
                            "WHERE n.nspname='gmi' AND c.relname=:name"
                        ),
                        dict(name=table),
                    ).one()
                    assert tuple(row) == (True, True, False, False, False)
                passed.append("forced RLS and restricted runtime interfaces")
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                for translate in (False, True):
                    for comparisons in (0, 1, 3, 5):
                        selected = news_policy(version="uniform-research-policy-v7")
                        assert selected.news is not None
                        policy = news_policy(
                            version="uniform-research-policy-v7",
                            maximum_comparisons=comparisons,
                            news=selected.news.model_copy(
                                update={"maximum_subjects": min(4, comparisons + 1)}
                            ),
                        )
                        plan = compile(policy, translate=translate)
                        actual = c.scalar(
                            text(
                                "SELECT gmi.product_job_phase_inventory("
                                "CAST(:policy AS jsonb),:translation)"
                            ),
                            dict(
                                policy=plan.policy.model_dump_json(),
                                translation=translate,
                            ),
                        )
                        expected = ProductJobPhaseInventory.automatic(plan)
                        assert actual == expected.model_dump(mode="json")
                passed.append("eight SQL/Python phase-inventory comparisons")
                for malformed in ({}, {"version": "uniform-research-policy-v7"}):
                    try:
                        with c.begin_nested():
                            c.execute(
                                text(
                                    "SELECT gmi.product_job_phase_inventory("
                                    "CAST(:policy AS jsonb),false)"
                                ),
                                dict(policy=json.dumps(malformed)),
                            )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "P0001"
                    else:
                        raise AssertionError("Malformed phase inventory accepted")
                passed.append("missing policy fields explicitly rejected")
                passed.extend(c_competition_cases.verify(c))
                passed.extend(c_policy_cases.verify(c))
                passed.extend(c_quote_cases.verify(c))
                if proof is not None:
                    with (
                        authorization_scope(proof),
                        Session(
                            bind=c, join_transaction_mode="create_savepoint"
                        ) as session,
                    ):
                        bind_transaction_authorization(session, proof.owner)
                        assert (
                            session.scalar(
                                text("SELECT gmi.password_business_guard(:owner)"),
                                dict(owner=proof.owner),
                            )
                            is True
                        )
                        session.commit()  # Release only this read's savepoint.
                    for owner, message in (
                        (proof.owner, "custody unavailable"),
                        (None, "authentication unavailable"),
                    ):
                        try:
                            with c.begin_nested():
                                c.execute(
                                    text(
                                        "SELECT gmi.read_automatic_news_input("
                                        ":owner,:attempt,:execution)"
                                    ),
                                    dict(
                                        owner=owner,
                                        attempt=proof.session,
                                        execution="0" * 64,
                                    ),
                                )
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "P0001"
                            assert message in str(error.orig)
                        else:
                            raise AssertionError("Absent news input accepted")
                    passed.append(
                        "authenticated SQL query resolves and rejects missing custody; "
                        "unauthenticated input rejected"
                    )
                missing_guard = c.scalar(
                    text(
                        "SELECT to_regprocedure("
                        "'gmi.require_automatic_news_binding(uuid,uuid,uuid,bytea)')"
                    )
                )
                assert missing_guard is None
                c.exec_driver_sql("RESET ROLE")
                c.rollback()
            admit_artwork_catalog(c)
            assert function_inventory(c) == before
            remaining = c.scalar(
                text(
                    "SELECT count(*) FROM pg_class c JOIN pg_namespace n "
                    "ON n.oid=c.relnamespace WHERE n.nspname='gmi' "
                    "AND c.relname='news_collection_runs'"
                )
            )
            assert remaining == 0
            passed.append("rollback restores exact SC42 catalog")
        result = dict(
            passed=passed,
            production_adoption=False,
            source_or_model_calls=0,
            not_verified=[
                "checkpoint writer and complete historical readback",
                "persisted v3 collection-to-C positive read and source binding",
                "source registration/current dispatch guard",
                "successful source projection/absence publication",
                "model costs, atomic completion and durable restart",
            ],
        )
        (output / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.c_source_foundation_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()

"""Isolated SC36 timing components: rollback, grants, parity and request binding.

This is not a production migration or live provider/normal HTTP acceptance.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_catalog import (
    admit_product_expiry_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategy_timing_install import (
    TRANSFORMS,
    install_components,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import canonical, prepare
from tools.verification.automatic_plan_pg import (
    BIND,
    CONFIGURE,
    insert_parent,
    product,
    transaction,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.r6_browser_database import database

BACKEND = Path(__file__).resolve().parents[2]


def revised(finite, *, continuing, version="uniform-research-policy-v5"):
    data = finite.model_dump(mode="json")
    data["version"] = version
    if continuing:
        data["expires_at"] = None
        for grant in data["source_grants"]:
            grant.update(version="strategic-source-permission-v2", expires_at=None)
        for name in ("profile_permission", "history_permission"):
            if data[name]:
                data[name].update(expires_at=None, retention_until=None)
    return UniformResearchPolicy.model_validate_json(json.dumps(data))


def verify(resources, output, *, mode="components"):
    admin, runtime, url, roles, *_ = resources
    from game_market_intel.storage.postgresql import strategy_timing_catalog as catalog
    from game_market_intel.storage.postgresql.strategy_timing_upgrade import (
        install as upgrade,
    )

    apply = install_components if mode == "components" else upgrade
    passed = []
    captured = {}

    def install(_resources, _output):
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", "r6pe0067")
                admit_product_expiry_catalog(c)
            before = snapshot_data(admin)
            with admin.connect() as c:
                predecessor = ordinary_research_snapshot(c)
            if mode != "components":
                with admin.connect() as c:
                    for enabled, active in ((True, 0), (False, 1)):
                        c.execute(
                            text(
                                "UPDATE gmi.research_cost_control "
                                "SET enabled=:e,active_count=:a WHERE singleton=1"
                            ),
                            dict(e=enabled, a=active),
                        )
                        try:
                            apply(c)
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "P0001"
                            assert "Close and drain" in str(error.orig)
                        else:
                            raise AssertionError("Open or busy migration accepted.")
                        c.rollback()
                assert snapshot_data(admin) == before
            with migration.connect() as c:
                tx = c.begin()
                apply(c)
                tx.rollback()
                admit_product_expiry_catalog(c)
            assert snapshot_data(admin) == before
            with migration.connect() as c:
                if mode == "migration":
                    pg._run_alembic(c, "upgrade", catalog.REVISION)
                else:
                    with c.begin():
                        admit_product_expiry_catalog(c)
                        apply(c)
            after = snapshot_data(admin)
            assert after.keys() == before.keys()
            assert all(
                after[k] == v for k, v in before.items() if k != "alembic_version"
            )
            if mode != "migration":
                assert after == before
            with migration.connect() as c, admin.connect() as independent:
                snapshot = ordinary_research_snapshot(c)
                assert snapshot == ordinary_research_snapshot(independent)
                try:
                    admit_product_expiry_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Unfrozen timing components admitted as SC36.")
            old = {
                (f["name"], f["args"]): f for f in predecessor["catalog"]["functions"]
            }
            new = {(f["name"], f["args"]): f for f in snapshot["catalog"]["functions"]}
            assert old.keys() == new.keys()
            changed = []
            for signature, previous in old.items():
                current = new[signature]
                assert {k: v for k, v in previous.items() if k != "prosrc"} == {
                    k: v for k, v in current.items() if k != "prosrc"
                }
                if current != previous:
                    changed.append(signature[0])
            expected = [s.split("(")[0] for s in TRANSFORMS]
            if mode != "components":
                from game_market_intel.storage.postgresql import administration_upgrade

                expected += [
                    s.split("(")[0] for s in administration_upgrade.PASSWORD_HELPERS
                ]
                expected.append("security_contract_version")
            assert sorted(changed) == sorted(expected)
            for key in predecessor:
                if key != "catalog":
                    assert predecessor[key] == snapshot[key], key
            for key in predecessor["catalog"]:
                if key not in {"functions", "constraints"}:
                    assert predecessor["catalog"][key] == snapshot["catalog"][key], key
            before_constraints = predecessor["catalog"]["constraints"]
            after_constraints = snapshot["catalog"]["constraints"]
            removed = [
                row for row in before_constraints if row not in after_constraints
            ]
            added = [row for row in after_constraints if row not in before_constraints]
            assert len(removed) == len(added) == 1
            assert "collection_plan_version" in json.dumps(removed)
            assert "strategic-competition-plan-v5" in json.dumps(added)
            captured.update(
                fingerprint=catalog_fingerprint(snapshot),
                snapshot=snapshot,
                predecessor=predecessor,
                changed_functions=changed,
            )
            passed.extend(
                [
                    "component rollback preserves SC36 catalog and synthetic data",
                    f"independent readback: {len(changed)} bodies and one version "
                    "constraint changed, no grants added",
                    "function identities, owners, ACLs and other objects unchanged",
                    "unfrozen candidate rejected by exact SC36 admission",
                ]
            )
        finally:
            migration.dispose()

    proofs, originals, finite, cost, admission = prepare(
        resources, output, schema_preparation=install
    )
    policies = [
        finite,
        revised(finite, continuing=True, version="uniform-research-policy-v3"),
        revised(finite, continuing=False),
        revised(finite, continuing=True),
    ]
    validate = text("SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))")
    plan_sql = text("SELECT gmi.automatic_strategy_plan(:o,CAST(:p AS jsonb),:t)")
    with admin.connect() as c:
        now = c.scalar(text("SELECT clock_timestamp()"))
        c.rollback()
        for policy in policies:
            c.execute(validate, dict(p=canonical(policy).decode()))
            c.rollback()
            for owner in (UUID(int=1), UUID(int=2)):
                for when in (now, now.replace(microsecond=0)):
                    actual = c.scalar(
                        plan_sql, dict(o=owner, p=canonical(policy).decode(), t=when)
                    )
                    assert actual == policy.model_plan(owner, when).model_dump(
                        mode="json"
                    )
                    c.rollback()
        for profiles in range(7):
            for histories in range(2):
                for version in ("automatic-product-v1", "automatic-product-v3"):
                    budget = AutomaticProductBudget(
                        version=version,
                        policy_revision=1,
                        plan_sha256="a" * 64,
                        profiles=profiles,
                        histories=histories,
                    )
                    seconds = c.scalar(
                        text("SELECT gmi.automatic_product_seconds(CAST(:p AS jsonb))"),
                        dict(p=budget.model_dump_json()),
                    )
                    assert seconds == budget.lease_seconds("report")
                    c.rollback()
        for change in (
            "news",
            "short-version",
            "infinity",
            "acceptance",
            "missing-expiry",
            "wrong-grant",
        ):
            invalid = deepcopy(policies[-1].model_dump(mode="json"))
            if change == "news":
                invalid["news"] = {}
            elif change == "short-version":
                invalid["version"] = "uniform-research-policy-v1"
            elif change == "infinity":
                invalid["source_grants"][0]["expires_at"] = "infinity"
            elif change == "acceptance":
                invalid.update(
                    audience="acceptance", acceptance_owners=[str(proofs[0].owner)]
                )
            elif change == "missing-expiry":
                del invalid["expires_at"]
            else:
                invalid["source_grants"][0]["version"] = "strategic-source-use-v1"
            try:
                c.execute(validate, dict(p=json.dumps(invalid)))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001", change
            else:
                raise AssertionError(change + " accepted")
            finally:
                c.rollback()
    passed.extend(
        [
            "old/new finite and continuing plans match Python",
            "28 profile/history budgets match without changing fees",
            "news, malformed authority and invalid standing grants rejected",
        ]
    )

    policy = policies[-1]
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=True))
    admission(True)
    proof = proofs[0]
    original = JointReportExport.model_validate_json(originals[0])
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        context = ProductExecutionContext(proof.owner, uuid4(), "a" * 64)
        execution = compile_research_plan(
            policy,
            context,
            original.descriptor.scope.research_object,
            cost,
            translation_cost=None,
            authorization=proof,
            now=now,
        )
        assert (
            s.scalar(BIND, dict(o=proof.owner, p=canonical(execution)))
            == execution.sha256
        )
        parent = product(execution)
        insert_parent(s, parent)
        assert (
            s.scalar(BIND, dict(o=proof.owner, p=canonical(execution)))
            == execution.sha256
        )
    with admin.connect() as c:
        deadline = c.scalar(
            text("SELECT gmi.daily_product_deadline(CAST(:p AS jsonb))"),
            dict(p=parent.model_dump_json()),
        )
        assert deadline == now + timedelta(seconds=2580)
    with runtime.authenticated_engine.connect() as c:
        assert not c.scalar(
            text(
                "SELECT has_function_privilege(current_user,"
                "'gmi.daily_product_deadline(jsonb)','EXECUTE')"
            )
        )
    if mode != "components":
        from game_market_intel.storage.postgresql.strategy_timing_upgrade import (
            BOUND_WORK,
        )

        with admin.connect() as c:
            try:
                c.execute(text(BOUND_WORK))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
                assert "Finish bound work" in str(error.orig)
            else:
                raise AssertionError("Unclosed automatic request accepted.")
            finally:
                c.rollback()
        passed.append("migration refuses open admission, active and bound work")
    baseline = snapshot_data(admin)
    for change in ("version", "model-version", "model-deadline", "budget"):
        try:
            with transaction(runtime, proof) as s:
                if change == "budget":
                    altered = parent.model_dump(mode="json")
                    altered["execution_budget"]["version"] = "automatic-product-v1"
                    s.execute(
                        text(
                            "UPDATE gmi.daily_product_attempts "
                            "SET state=CAST(:p AS jsonb) "
                            "WHERE owner_user_id=:o AND attempt_id=:a"
                        ),
                        dict(p=json.dumps(altered), o=proof.owner, a=parent.attempt_id),
                    )
                else:
                    altered = execution.model_dump(mode="json")
                    if change == "version":
                        altered["version"] = "automatic-research-plan-v1"
                    elif change == "model-version":
                        altered["model_plan"]["version"] = "strategic-plan-v1"
                    else:
                        altered["model_plan"]["deadline_seconds"] = 120
                    s.scalar(BIND, dict(o=proof.owner, p=json.dumps(altered).encode()))
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001", change
        else:
            raise AssertionError(change + " binding accepted")
        assert snapshot_data(admin) == baseline
    passed.extend(
        [
            "restricted bind and product trigger retain the 2580-second deadline",
            "exact replay never renews time or mutates the stored plan",
            "version, model deadline and budget substitutions roll back",
        ]
    )
    from tools.verification.strategy_timing_cases import verify as progression

    passed.extend(
        progression(resources, proof, execution, parent, originals[0], admission)
    )
    admission(False)
    finite_v5 = policies[2].model_copy(update={"revision": 2})
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=canonical(finite_v5), enabled=True))
    admission(True)
    with transaction(runtime, proofs[1]) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        context = ProductExecutionContext(proofs[1].owner, uuid4(), "c" * 64)
        finite_execution = compile_research_plan(
            finite_v5,
            context,
            original.descriptor.scope.research_object,
            cost,
            translation_cost=None,
            authorization=proofs[1],
            now=now,
        )
        assert s.scalar(BIND, dict(o=proofs[1].owner, p=canonical(finite_execution)))
        finite_parent = product(finite_execution)
        insert_parent(s, finite_parent)
    passed.extend(
        progression(
            resources,
            proofs[1],
            finite_execution,
            finite_parent,
            originals[0],
            admission,
        )
    )
    for revision, version, elapsed, late in (
        (3, "uniform-research-policy-v3", 135, False),
        (4, "uniform-research-policy-v5", 271, False),
        (5, "uniform-research-policy-v5", 135, True),
    ):
        admission(False)
        scenario = revised(finite, continuing=True, version=version).model_copy(
            update={"revision": revision}
        )
        with runtime.operator_engine.begin() as c:
            assert c.scalar(CONFIGURE, dict(p=canonical(scenario), enabled=True))
        admission(True)
        with transaction(runtime, proof) as s:
            now = s.scalar(text("SELECT clock_timestamp()"))
            context = ProductExecutionContext(proof.owner, uuid4(), "d" * 64)
            scenario_plan = compile_research_plan(
                scenario,
                context,
                original.descriptor.scope.research_object,
                cost,
                translation_cost=None,
                authorization=proof,
                now=now,
            )
            assert s.scalar(BIND, dict(o=proof.owner, p=canonical(scenario_plan)))
            scenario_parent = product(scenario_plan)
            insert_parent(s, scenario_parent)
        passed.extend(
            progression(
                resources,
                proof,
                scenario_plan,
                scenario_parent,
                originals[0],
                admission,
                elapsed=elapsed,
                late_settlement=late,
            )
        )
    if mode == "migration":
        from tools.verification.research_trial_profiles import verify as profiles

        with admin.connect() as c:
            catalog.admit_strategy_timing_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == catalog.REVISION
            )
        profiles(resources, catalog.CONTRACT)
        passed.append("exact Alembic head and restricted startup/catalog consumers")
    result = dict(
        scope=f"isolated timing {mode}; not normal HTTP or live acceptance",
        cases=passed,
        production_sql=0,
        live_calls=0,
        unchanged_permissions=True,
        fingerprint=captured["fingerprint"],
    )
    (output / "strategy-timing-catalog.json").write_text(
        json.dumps(captured, indent=2) + "\n", encoding="utf-8"
    )
    (output / "strategy-timing-result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    parser.add_argument(
        "--mode", choices=("components", "capture", "migration"), default="components"
    )
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.strategy_timing_pg",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
                "--mode",
                args.mode,
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output, mode=args.mode)


if __name__ == "__main__":
    main()

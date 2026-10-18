"""Isolated semantic SQL bindings on SC37; no production or provider access.

This component gate preserves the old runtime catalog rejection. A separately
frozen successor and full normal-flow acceptance are still required.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.semantic_validation_install import (
    TRANSFORMS,
    install_components,
)
from game_market_intel.storage.postgresql.strategy_timing_catalog import (
    REVISION,
    admit_strategy_timing_catalog,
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
from tools.verification.strategy_timing_cases import verify as progression
from tools.verification.strategy_timing_pg import revised

BACKEND = Path(__file__).resolve().parents[2]


def verify(resources, output, *, mode="components"):
    from game_market_intel.storage.postgresql import semantic_validation_catalog
    from game_market_intel.storage.postgresql.semantic_validation_upgrade import (
        install as upgrade,
    )

    apply = install_components if mode == "components" else upgrade
    admin, runtime, url, roles, *_ = resources
    captured = {}
    passed = []

    def install(_resources, _output):
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", REVISION)
                admit_strategy_timing_catalog(c)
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
                admit_strategy_timing_catalog(c)
                apply(c)
                tx.rollback()
                admit_strategy_timing_catalog(c)
            assert snapshot_data(admin) == before
            with migration.connect() as c:
                if mode == "migration":
                    pg._run_alembic(c, "upgrade", semantic_validation_catalog.REVISION)
                else:
                    with c.begin():
                        admit_strategy_timing_catalog(c)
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
                    admit_strategy_timing_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Unfrozen semantic SQL admitted as SC37.")
            old = {
                (row["name"], row["args"]): row
                for row in predecessor["catalog"]["functions"]
            }
            new = {
                (row["name"], row["args"]): row
                for row in snapshot["catalog"]["functions"]
            }
            assert old.keys() == new.keys()
            changed = []
            for key, before_row in old.items():
                after_row = new[key]
                assert {k: v for k, v in before_row.items() if k != "prosrc"} == {
                    k: v for k, v in after_row.items() if k != "prosrc"
                }
                if after_row != before_row:
                    changed.append(key[0])
            expected = [s.split("(")[0] for s in TRANSFORMS]
            if mode != "components":
                expected += [s.split("(")[0] for s in PASSWORD_HELPERS]
                expected.append("security_contract_version")
            assert sorted(changed) == sorted(expected)
            for key in predecessor:
                if key != "catalog":
                    assert predecessor[key] == snapshot[key], key
            for key in predecessor["catalog"]:
                if key not in {"functions", "constraints"}:
                    assert predecessor["catalog"][key] == snapshot["catalog"][key]
            old_constraints = predecessor["catalog"]["constraints"]
            new_constraints = snapshot["catalog"]["constraints"]
            removed = [r for r in old_constraints if r not in new_constraints]
            added = [r for r in new_constraints if r not in old_constraints]
            assert len(removed) == len(added) == 1
            assert "collection_plan_version" in json.dumps(removed)
            assert "strategic-competition-plan-v6" in json.dumps(added)
            captured.update(
                fingerprint=catalog_fingerprint(snapshot),
                predecessor=predecessor,
                snapshot=snapshot,
                changed_functions=changed,
            )
            passed.extend(
                [
                    "atomic rollback preserves SC37 catalog and synthetic data",
                    "independent readback: exact functions and one version constraint",
                    "function identities, owners, ACLs and data remain unchanged",
                    "unfrozen semantic candidate rejected by SC37 admission",
                ]
            )
        finally:
            migration.dispose()

    proofs, originals, finite, cost, admission = prepare(
        resources, output, schema_preparation=install
    )
    (output / "semantic-validation-catalog.json").write_text(
        json.dumps(captured, indent=2) + "\n", encoding="utf-8"
    )
    if mode == "capture":
        print(
            json.dumps(
                dict(
                    scope="isolated candidate catalog capture only",
                    fingerprint=captured["fingerprint"],
                    cases=passed,
                    production_sql=0,
                    live_calls=0,
                )
            ),
            flush=True,
        )
        return
    policies = [
        finite,
        revised(finite, continuing=True, version="uniform-research-policy-v3"),
        revised(finite, continuing=False),
        revised(finite, continuing=True),
        revised(finite, continuing=False, version="uniform-research-policy-v6"),
        revised(finite, continuing=True, version="uniform-research-policy-v6"),
    ]
    validate = text("SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))")
    model = text("SELECT gmi.automatic_strategy_plan(:o,CAST(:p AS jsonb),:t)")
    with admin.connect() as c:
        now = c.scalar(text("SELECT clock_timestamp()"))
        c.rollback()
        for policy in policies:
            c.execute(validate, dict(p=canonical(policy).decode()))
            c.rollback()
            for owner in (UUID(int=1), UUID(int=2)):
                for when in (now, now.replace(microsecond=0)):
                    actual = c.scalar(
                        model, dict(o=owner, p=canonical(policy).decode(), t=when)
                    )
                    assert actual == policy.model_plan(owner, when).model_dump(
                        mode="json"
                    )
                    c.rollback()
        for change in ("news", "infinity", "missing-expiry", "wrong-grant"):
            invalid = deepcopy(policies[-1].model_dump(mode="json"))
            if change == "news":
                invalid["news"] = {}
            elif change == "infinity":
                invalid["source_grants"][0]["expires_at"] = "infinity"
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
    passed.append("old/new finite and continuing model plans match Python exactly")
    passed.append("news and malformed source/expiry authority remain rejected")

    original = JointReportExport.model_validate_json(originals[0])
    # Exercise both old timing and new semantics through the same restricted SQL.
    for index, policy in enumerate(policies[2:]):
        policy = policy.model_copy(update={"revision": index + 1})
        admission(False)
        with runtime.operator_engine.begin() as c:
            assert c.scalar(CONFIGURE, dict(p=canonical(policy), enabled=True))
        admission(True)
        proof = proofs[index % len(proofs)]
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
            assert s.scalar(BIND, dict(o=proof.owner, p=canonical(execution))) == (
                execution.sha256
            )
            parent = product(execution)
            insert_parent(s, parent)
        baseline = snapshot_data(admin)
        for change in ("version", "model-version", "model-deadline"):
            invalid = execution.model_dump(mode="json")
            if change == "version":
                invalid["version"] = "automatic-research-plan-v1"
            elif change == "model-version":
                invalid["model_plan"]["version"] = (
                    "strategic-plan-v2"
                    if execution.model_plan.version == "strategic-plan-v3"
                    else "strategic-plan-v3"
                )
            else:
                invalid["model_plan"]["deadline_seconds"] = 120
            try:
                with transaction(runtime, proof) as s:
                    s.scalar(BIND, dict(o=proof.owner, p=json.dumps(invalid).encode()))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001", change
            else:
                raise AssertionError(change + " substitution accepted")
            assert snapshot_data(admin) == baseline
        passed.extend(
            progression(resources, proof, execution, parent, originals[0], admission)
        )
    admission(False)
    if mode == "migration":
        from tools.verification.research_trial_profiles import verify as profiles

        with admin.connect() as c:
            semantic_validation_catalog.admit_semantic_validation_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == semantic_validation_catalog.REVISION
            )
        profiles(resources, semantic_validation_catalog.CONTRACT)
        passed.append("exact Alembic head and restricted startup/catalog consumers")
    result = dict(
        scope=f"isolated semantic {mode}; not full saved-content or live acceptance",
        cases=passed,
        production_sql=0,
        live_calls=0,
        unchanged_permissions=True,
        fingerprint=captured["fingerprint"],
    )
    (output / "semantic-validation-catalog.json").write_text(
        json.dumps(captured, indent=2) + "\n", encoding="utf-8"
    )
    (output / "semantic-validation-result.json").write_text(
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
                "tools.verification.semantic_validation_pg",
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

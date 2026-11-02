"""Isolated saved-commercial read proof; synthetic parent rows and auth guard.

Actual phase/seal table constraints and both read functions are exercised.
This is not full migration, publisher, source/model or production acceptance.
"""

# Reviewed fixed synthetic SQL; no production inputs or provider calls.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seal
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import gamalytic_strategy_read_schema as sql
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.gamalytic_comparison_owned_postgresql import TABLES, literal
from tools.verification.gamalytic_input_postgresql import install

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case


def query(case: Any) -> str:
    value = case.value
    return (
        "SELECT jsonb_agg(jsonb_build_array(phase,encode(content,'hex'))) "
        "FROM gmi.read_saved_gamalytic_phases("
        f"'{value.owner_user_id}','{value.original.report_id}',"
        f"'{value.attempt_id}','{case.evidence.execution.sha256}')"
    )


def seed_case(proof: Proof, case: Any, saved: Any) -> None:
    execution = case.evidence.execution
    policy = execution.policy
    phases = saved.artifact.bundle.commercial.phases
    original = case.value.original
    rows: list[tuple[str, dict[str, Any]]] = [
        (
            "uniform_research_policies",
            dict(
                revision=policy.revision,
                content=encoded(policy.model_dump(mode="json")).encode(),
                sha256=policy.sha256,
                policy=policy.model_dump(mode="json"),
            ),
        ),
        (
            "daily_product_attempts",
            dict(
                owner_user_id=execution.owner_user_id,
                attempt_id=execution.attempt_id,
                created_at=execution.created_at,
                state=case.evidence.after.model_dump(mode="json"),
            ),
        ),
        (
            "automatic_research_plans",
            dict(
                owner_user_id=execution.owner_user_id,
                attempt_id=execution.attempt_id,
                request_sha256=execution.request_sha256,
                selected_object_sha256=execution.selected_object_sha256,
                policy_revision=policy.revision,
                created_at=execution.created_at,
                content=encoded(execution.model_dump(mode="json")).encode(),
                sha256=execution.sha256,
                plan=execution.model_dump(mode="json"),
            ),
        ),
        (
            "automatic_reports",
            dict(
                owner_user_id=execution.owner_user_id,
                report_id=original.report_id,
                lifecycle_state="active",
                report_family="joint",
            ),
        ),
        (
            "automatic_report_artifacts",
            dict(
                owner_user_id=execution.owner_user_id,
                report_id=original.report_id,
                artifact_kind="json",
                content=case.canonical,
                sha256=original.content_sha256,
            ),
        ),
    ]
    for item in phases:
        binding = item.binding
        raw = encoded(item.model_dump(mode="json")).encode()
        rows.append(
            (
                "gamalytic_collection_phases",
                dict(
                    owner_user_id=execution.owner_user_id,
                    attempt_id=execution.attempt_id,
                    phase=binding.preview.phase.phase,
                    operation_id=binding.preview.operation_id,
                    content=encoded(binding.model_dump(mode="json")).encode(),
                    sha256=binding.sha256,
                    binding=binding.model_dump(mode="json"),
                    registered_at=binding.preview.phase.started_at,
                    result_content=raw,
                    result_sha256=sha256(raw).hexdigest(),
                    published_at=item.completed_at,
                ),
            )
        )
    statements = [
        "TRUNCATE gmi.gamalytic_collection_phases,gmi.automatic_research_plans,"
        "gmi.daily_product_attempts,gmi.uniform_research_policies,"
        "gmi.automatic_reports,gmi.automatic_report_artifacts"
    ]
    statements.extend(
        f"INSERT INTO gmi.{table}({','.join(values)}) "
        f"VALUES({','.join(literal(value) for value in values.values())})"
        for table, values in rows
    )
    proof.run("seed-synthetic-saved-custody", ";".join(statements), role="postgres")


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    proof.run(
        "saved-commercial-tables",
        ";".join(
            f"CREATE TABLE gmi.{table}({TABLES[table]})"
            for table in ("automatic_reports", "automatic_report_artifacts")
        )
        + ";"
        + phase.DDL
        + seal.DDL
        + seal.READ
        + sql.READ,
        role="postgres",
    )
    statements: list[str] = []
    for table in (
        "automatic_reports",
        "automatic_report_artifacts",
        "gamalytic_collection_phases",
    ):
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
                f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner",
            )
        )
    for signature in (seal.READ_SIGNATURE, sql.SIGNATURE):
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime",
            )
        )
    proof.run("private-function-ownership", ";".join(statements), role="postgres")
    cases = []
    for comparison in (False, True):
        for failure in (None, "failure"):
            with pytest.MonkeyPatch.context() as changes:
                case, _, _, saved = commercial_case(
                    changes, competition=comparison, failure=failure
                )
            seed_case(proof, case, saved)
            statement = query(case)
            before = proof.run(
                "conservation-before",
                "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
                role="postgres",
            )
            data = json.loads(proof.run("independent-owned-read", statement, owner=1))
            capture = StoredCommercialStrategySnapshot.capture(
                case.value.context,
                case.evidence.execution.sha256,
                tuple((name, bytes.fromhex(raw)) for name, raw in data),
            )
            assert (
                capture.compose(saved.artifact.bundle, case.evidence.execution)
                == saved.artifact.bundle
            )
            proof.run("foreign-owner", statement, owner=2, error="P0001")
            proof.run("no-owner", statement, error="P0001")
            proof.run(
                "authentication-stop",
                "SET LOCAL test.authentication='deny';" + statement,
                owner=1,
                error="P0001",
            )
            proof.run(
                "no-runtime-grant",
                statement,
                owner=1,
                role="gmi_authenticated_runtime",
                error="42501",
            )
            for label, mutation in (
                (
                    "deleted-report",
                    "UPDATE gmi.automatic_reports SET lifecycle_state='deleted'",
                ),
                (
                    "missing-phase",
                    "DELETE FROM gmi.gamalytic_collection_phases WHERE phase='commercial_target'",
                ),
                (
                    "unsealed-phase",
                    "UPDATE gmi.gamalytic_collection_phases SET result_content=NULL,result_sha256=NULL,published_at=NULL",
                ),
                (
                    "request-mismatch",
                    "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{request_sha256}',to_jsonb(repeat('f',64)))",
                ),
                (
                    "missing-request-field",
                    "UPDATE gmi.daily_product_attempts SET state=state-'request_sha256'",
                ),
                (
                    "wrong-original",
                    "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{original,content_sha256}',to_jsonb(repeat('f',64)))",
                ),
            ):
                # Mutation and expected rejection roll back together; fixture
                # corruption cannot overwrite later successful evidence.
                proof.run(
                    label,
                    mutation + ";SET LOCAL ROLE gmi_auth_function_owner;" + statement,
                    owner=1,
                    role="postgres",
                    error="P0001",
                )
            after = proof.run(
                "conservation-after",
                "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
                role="postgres",
            )
            assert after == before
            cases.append(
                dict(
                    comparisons=comparison,
                    ordinary_failure=failure,
                    phases=len(data),
                    accounting_unchanged=True,
                )
            )
    catalog = json.loads(
        proof.run(
            "independent-catalog",
            f"""SELECT jsonb_build_object(
                'body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'definer',prosecdef,'owner',pg_get_userbyid(proowner),'config',proconfig,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
                FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure""",
            role="postgres",
        )
    )
    assert catalog == dict(
        body_sha256=sha256(
            sql.READ.split("$saved_commercial_read$")[1].encode()
        ).hexdigest(),
        definer=True,
        owner="gmi_auth_function_owner",
        config=["search_path=pg_catalog, gmi, pg_temp"],
        runtime_execute=False,
        public_execute=False,
    )
    return dict(
        status="passed",
        cases=cases,
        catalog=catalog,
        operations=len(proof.calls),
        synthetic_prerequisites=[
            "parent projection rows",
            "password guard",
            "sealed source journal fixtures",
        ],
        full_migration_or_publication_or_live_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps({"summary": result, "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

"""Networkless report-owned read proof with synthetic parent rows.

Runs real phase/result constraints and read SQL. The password guard and parent
rows are fixtures; full catalog installation and sealed B comparison custody
remain separate acceptance. No providers, production or execution mutations.
"""

# Fixed synthetic SQL, never production input.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest

from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seal
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import gamalytic_report_read_schema as sql
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.gamalytic_comparison_owned_postgresql import TABLES
from tools.verification.gamalytic_input_postgresql import install
from tools.verification.gamalytic_strategy_read_postgresql import seed_case

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case


def query(case: Any) -> str:
    return (
        "SELECT gmi.read_saved_gamalytic_report("
        f"'{case.value.owner_user_id}','{case.value.original.report_id}')"
    )


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    proof.run(
        "report-reader-tables",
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
    permissions = []
    for table in (
        "automatic_reports",
        "automatic_report_artifacts",
        "gamalytic_collection_phases",
    ):
        permissions.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
                f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner",
            )
        )
    for signature in (seal.READ_SIGNATURE, sql.SIGNATURE):
        permissions.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime",
            )
        )
    permissions.append(
        f"GRANT EXECUTE ON FUNCTION gmi.{sql.SIGNATURE} TO gmi_authenticated_runtime"
    )
    proof.run(
        "explicit-read-only-fixture-grant", ";".join(permissions), role="postgres"
    )
    results = []
    for later in ("not_planned", "missing", "unsealed"):
        with pytest.MonkeyPatch.context() as changes:
            case, _, _, saved = commercial_case(
                changes, competition=later != "not_planned"
            )
        seed_case(proof, case, saved)
        # Use pre-C-model attempt, proving later prose/success is not a prerequisite.
        before_state = case.evidence.before.model_dump_json().encode().hex()
        mutation = f"UPDATE gmi.daily_product_attempts SET state=convert_from(decode('{before_state}','hex'),'UTF8')::jsonb;"
        if later == "missing":
            mutation += "DELETE FROM gmi.gamalytic_collection_phases WHERE phase='commercial_comparisons';"
        elif later == "unsealed":
            mutation += "UPDATE gmi.gamalytic_collection_phases SET result_content=NULL,result_sha256=NULL,published_at=NULL WHERE phase='commercial_comparisons';"
        proof.run("prepare-unfinished-later-stage", mutation, role="postgres")
        statement = query(case)
        before = proof.run(
            "attempt-before",
            "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
            role="postgres",
        )
        raw = json.loads(
            proof.run(
                "owned-retained-target",
                statement,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )
        session = Mock()
        session.execute.return_value.scalar_one.return_value = raw
        captured = PostgresqlCommercialReportRepository(
            session, case.value.owner_user_id, Mock()
        ).read_report(case.value.original.report_id)
        assert captured is not None
        projected = captured.present(
            case.canonical,
            channel="web",
            now=case.value.completed_at,
            check=lambda: None,
        )
        assert projected.phases[0].state == "saved"
        assert not captured.attempt.successful_report
        if later != "not_planned":
            assert projected.phases[1].state == "not_saved"
        proof.run(
            "foreign-owner",
            statement,
            owner=2,
            role="gmi_authenticated_runtime",
            error="P0001",
        )
        proof.run(
            "no-owner", statement, role="gmi_authenticated_runtime", error="P0001"
        )
        proof.run(
            "authentication-stop",
            "SET LOCAL test.authentication='deny';" + statement,
            owner=1,
            role="gmi_authenticated_runtime",
            error="P0001",
        )
        proof.run(
            "no-direct-table-access",
            "SELECT * FROM gmi.gamalytic_collection_phases",
            owner=1,
            role="gmi_authenticated_runtime",
            error="42501",
        )
        for label, change in (
            ("deleted", "UPDATE gmi.automatic_reports SET lifecycle_state='deleted'"),
            (
                "request-differs",
                "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{request_sha256}',to_jsonb(repeat('f',64)))",
            ),
            (
                "missing-plan",
                "DELETE FROM gmi.gamalytic_collection_phases;DELETE FROM gmi.automatic_research_plans",
            ),
            (
                "original-differs",
                "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{original,content_sha256}',to_jsonb(repeat('f',64)))",
            ),
        ):
            proof.run(
                label,
                change + ";SET LOCAL ROLE gmi_authenticated_runtime;" + statement,
                owner=1,
                role="postgres",
                error="P0001",
            )
        after = proof.run(
            "attempt-after",
            "SELECT md5(string_agg(state::text,'')) FROM gmi.daily_product_attempts",
            role="postgres",
        )
        assert before == after
        results.append(
            dict(
                later=later,
                states=[item.state for item in projected.phases],
                accounting_unchanged=True,
            )
        )
    catalog = json.loads(
        proof.run(
            "reader-catalog",
            f"""SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
        'definer',prosecdef,'owner',pg_get_userbyid(proowner),'config',proconfig,
        'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
        'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
        FROM pg_proc WHERE oid='gmi.{sql.SIGNATURE}'::regprocedure""",
            role="postgres",
        )
    )
    assert catalog == dict(
        body_sha256=sha256(
            sql.READ.split("$commercial_report_read$")[1].encode()
        ).hexdigest(),
        definer=True,
        owner="gmi_auth_function_owner",
        config=["search_path=pg_catalog, gmi, pg_temp"],
        runtime_execute=True,
        public_execute=False,
    )
    return dict(
        status="passed",
        cases=results,
        catalog=catalog,
        operations=len(proof.calls),
        full_catalog_or_B_custody_or_live_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps(dict(summary=result, calls=proof.calls), indent=2), encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

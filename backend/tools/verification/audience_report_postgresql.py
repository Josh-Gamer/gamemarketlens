"""Native saved-audience proof with synthetic parent tables and auth guards.

Reuses the commercial reader proof and actual retained B reader. No provider,
model, migration or production authority is exercised by this component proof.
"""

# Fixed synthetic SQL is intentionally readable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch

from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.storage.postgresql import automatic_news_input_schema as news
from game_market_intel.storage.postgresql.commercial_report import (
    PostgresqlCommercialReportRepository,
)
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.gamalytic_comparison_owned_postgresql import (
    TABLES,
    literal,
    seed_saved_evidence,
)
from tools.verification.gamalytic_report_read_postgresql import (
    verify as verify_commercial,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

if TYPE_CHECKING:
    from test_automatic_language_profile import language_document
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_language_profile import language_document
    from tests.unit.test_strategy_core import NOW


def fixture(*, missing: bool) -> AutomaticNewsInput:
    # Only synthetic construction clocks move. SQL and final reading use now.
    offset = datetime.now(UTC) - timedelta(hours=12) - NOW
    with ExitStack() as stack:
        for name, module in tuple(sys.modules.items()):
            if name.startswith("tests.unit."):
                for field in ("NOW", "READY"):
                    stamp = getattr(module, field, None)
                    if isinstance(stamp, datetime):
                        stack.enter_context(patch.object(module, field, stamp + offset))
        return AutomaticNewsInput.capture(language_document(missing=missing))


def install_sources(proof: Proof) -> None:
    tables = {
        name: columns
        for name, columns in TABLES.items()
        if name not in {"automatic_reports", "automatic_report_artifacts"}
    }
    proof.run(
        "audience-source-tables",
        ";".join(
            f"CREATE TABLE gmi.{name}({columns})" for name, columns in tables.items()
        )
        + ";"
        + news.READ,
        role="postgres",
    )
    statements: list[str] = []
    for table in tables:
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"CREATE POLICY owned ON gmi.{table} TO gmi_auth_function_owner "
                "USING(owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid)",
                f"GRANT SELECT ON gmi.{table} TO gmi_auth_function_owner",
            )
        )
    statements.extend(
        (
            f"ALTER FUNCTION gmi.{news.SIGNATURE} OWNER TO gmi_auth_function_owner",
            f"REVOKE ALL ON FUNCTION gmi.{news.SIGNATURE} FROM PUBLIC,gmi_authenticated_runtime",
        )
    )
    proof.run("audience-private-source-grants", ";".join(statements), role="postgres")


def seed(proof: Proof, source: AutomaticNewsInput) -> None:
    plan, state = source.execution, source.attempt
    policy = plan.policy
    rows = (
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
            "automatic_research_plans",
            dict(
                owner_user_id=plan.owner_user_id,
                attempt_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
                selected_object_sha256=plan.selected_object_sha256,
                policy_revision=policy.revision,
                created_at=plan.created_at,
                content=encoded(plan.model_dump(mode="json")).encode(),
                sha256=plan.sha256,
                plan=plan.model_dump(mode="json"),
            ),
        ),
        (
            "daily_product_attempts",
            dict(
                owner_user_id=plan.owner_user_id,
                attempt_id=plan.attempt_id,
                created_at=plan.created_at,
                state=state.model_dump(mode="json"),
            ),
        ),
    )
    names = (
        *TABLES,
        "gamalytic_collection_phases",
        "automatic_research_plans",
        "daily_product_attempts",
        "uniform_research_policies",
    )
    commands = ["TRUNCATE " + ",".join("gmi." + name for name in names)]
    commands.extend(
        f"INSERT INTO gmi.{table}({','.join(values)}) "
        f"VALUES({','.join(literal(value) for value in values.values())})"
        for table, values in rows
    )
    proof.run("audience-seed-frozen-request", ";".join(commands), role="postgres")
    # The shared seed helper consumes only .source, without creating later output.
    evidence: Any = SimpleNamespace(source=source)
    seed_saved_evidence(proof, evidence)


def project(raw: str, source: AutomaticNewsInput) -> Any:
    session = Mock()
    session.execute.return_value.scalar_one.return_value = json.loads(raw)
    assert source.attempt.original is not None
    saved = PostgresqlCommercialReportRepository(
        session, source.execution.owner_user_id, Mock()
    ).read_report(source.attempt.original.report_id)
    assert saved is not None
    now = datetime.now(UTC)
    assert now > source.execution.deadline_at
    result = saved.present(
        source.original_bytes, channel="web", now=now, check=lambda: None
    )
    pdf = saved.present(
        source.original_bytes, channel="pdf", now=now, check=lambda: None
    )
    assert result == pdf
    assert not saved.attempt.successful_report
    assert all(item.state == "not_saved" for item in result.phases)
    return result.audience


def conservation(proof: Proof, label: str) -> str:
    # Include all installed user tables rather than guessing a persisted success field.
    statement = """
    SELECT jsonb_object_agg(t.table_name, t.digest ORDER BY t.table_name)
    FROM (
      SELECT tablename AS table_name,
        md5(query_to_xml(format('SELECT * FROM gmi.%I ORDER BY to_jsonb(%I)::text',
            tablename,tablename),false,true,'')::text) AS digest
      FROM pg_tables WHERE schemaname='gmi'
    ) t
    """
    result = proof.run(label, statement, role="postgres")
    assert len(json.loads(result)) >= 10
    return result


def verify(proof: Proof) -> dict[str, Any]:
    previous = verify_commercial(proof)
    install_sources(proof)
    cases = []
    for missing in (False, True):
        source = fixture(missing=missing)
        seed(proof, source)
        assert source.attempt.original is not None
        statement = (
            "SELECT gmi.read_saved_gamalytic_report("
            f"'{source.execution.owner_user_id}','{source.attempt.original.report_id}')"
        )
        before = conservation(proof, "audience-before")
        material = project(
            proof.run(
                "audience-after-execution-expiry",
                statement,
                owner=1,
                role="gmi_authenticated_runtime",
            ),
            source,
        )
        assert source.bundle is not None and material.state == "saved"
        assert material.material is not None
        assert len(material.material.subjects) == 4
        assert tuple(item.subject_id for item in material.material.subjects) == tuple(
            item.subject_id for item in source.bundle.scope.subjects
        )
        expected = "unavailable" if missing else "available"
        assert all(subject.state == expected for subject in material.material.subjects)
        for label, mutation in (
            (
                "missing-B",
                "DELETE FROM gmi.competition_collection_artifacts;DELETE FROM gmi.competition_collection_runs",
            ),
            (
                "unsealed-B",
                "DELETE FROM gmi.competition_collection_artifacts;UPDATE gmi.competition_collection_runs SET state='collecting',bundle_sha256=NULL,closed_at=NULL",
            ),
        ):
            raw = proof.run(
                label,
                "SAVEPOINT test_before;"
                + mutation
                + ";SET LOCAL ROLE gmi_authenticated_runtime;"
                + statement
                + ";RESET ROLE;ROLLBACK TO SAVEPOINT test_before",
                owner=1,
                role="postgres",
            )
            slot = project(raw, source)
            assert slot.state == "not_saved" and slot.material is None
        for label, mutation in (
            ("lost-sealed-bytes", "DELETE FROM gmi.competition_collection_artifacts"),
            (
                "changed-bundle-seal",
                "UPDATE gmi.competition_collection_artifacts SET sha256=repeat('f',64)",
            ),
            (
                "wrong-original-link",
                "UPDATE gmi.competition_collection_inputs SET original_sha256=repeat('f',64)",
            ),
            (
                "wrong-request-link",
                "UPDATE gmi.competition_collection_runs SET product_request_sha256=repeat('f',64)",
            ),
            (
                "expired-bundle",
                "UPDATE gmi.competition_collection_artifacts SET retention_until=statement_timestamp()-interval '1 second'",
            ),
            (
                "expired-discovery",
                "UPDATE gmi.automatic_collection_discovery SET retention_until=statement_timestamp()-interval '1 second'",
            ),
            ("lost-candidate", "DELETE FROM gmi.automatic_collection_candidates"),
        ):
            proof.run(
                label,
                mutation + ";SET LOCAL ROLE gmi_authenticated_runtime;" + statement,
                owner=1,
                role="postgres",
                error="P0001",
            )
        proof.run(
            "audience-foreign-owner",
            statement,
            owner=2,
            role="gmi_authenticated_runtime",
            error="P0001",
        )
        proof.run(
            "audience-authentication-stop",
            "SET LOCAL test.authentication='deny';" + statement,
            owner=1,
            role="gmi_authenticated_runtime",
            error="P0001",
        )
        proof.run(
            "audience-no-direct-source-read",
            "SELECT * FROM gmi.competition_collection_artifacts",
            owner=1,
            role="gmi_authenticated_runtime",
            error="42501",
        )
        proof.run(
            "audience-no-internal-reader-grant",
            f"SELECT gmi.read_automatic_news_input('{source.execution.owner_user_id}',"
            f"'{source.execution.attempt_id}','{source.execution.sha256}')",
            owner=1,
            role="gmi_authenticated_runtime",
            error="42501",
        )
        after = conservation(proof, "audience-after")
        assert before == after
        cases.append(
            dict(
                missing_language_fields=missing,
                subjects=len(material.material.subjects),
                saved_after_execution_expiry=True,
                all_rows_unchanged=True,
            )
        )
    return dict(
        status="passed",
        prior_commercial=previous,
        audience_cases=cases,
        operations=len(proof.calls),
        live_calls=0,
        full_admission_or_production_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    backend = Path(__file__).resolve().parents[2]
    if not args.child:
        child = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.audience_report_postgresql",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=backend,
            env=build_offline_child_environment(backend),
            timeout=180,
        )
        raise SystemExit(child.returncode)
    assert_canonical_offline_child_environment(os.environ, backend)
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        proof = Proof(args.container, args.output)
        result = verify(proof)
        args.output.write_text(
            json.dumps(dict(summary=result, calls=proof.calls), indent=2) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(result))


if __name__ == "__main__":
    main()

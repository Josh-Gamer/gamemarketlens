"""Isolated parent-custody regression; synthetic guards, no provider calls.

This proves commercial capture/derivation, not full migration or worker acceptance.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from game_market_intel.product_job_commands import (
    QueuedReportParent,
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as capture_sql,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_target_schema as target_sql,
)
from game_market_intel.storage.postgresql import (
    gamalytic_phase_result_schema as expiry_sql,
)
from game_market_intel.storage.postgresql.commercial_regeneration_sql import (
    capture,
    derive,
)
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_input_postgresql import context, fixture, read, seed
from tools.verification.gamalytic_target_postgresql import bytea, install_target

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs
else:
    from tests.unit.test_automatic_gamalytic_target import Inputs

PARENT = "report-aaaaaaaaaaaa"


def child(case: Inputs) -> Inputs:
    command = case.stored.command
    assert isinstance(command, ReportJobCommand)
    stored = StoredProductCommand(
        command=ReportJobCommand.model_validate(
            {
                **command.model_dump(),
                "parent": QueuedReportParent(
                    report_id=PARENT, original_sha256="b" * 64
                ),
            }
        )
    )
    return replace(case, stored=stored)


def verify(proof: Proof) -> dict[str, object]:
    proof.check_container()
    install_target(proof)
    now = datetime.now(UTC) - timedelta(seconds=1)
    normal = fixture(1, now)
    case = child(normal)
    seed(proof, case)
    proof.run("old-child-rejected", context(case) + read(case), owner=1, error="P0001")
    proof.run(
        "synthetic-parent-tables",
        """
        CREATE TABLE gmi.automatic_reports(owner_user_id uuid,report_id text,
            lifecycle_state text,report_family text,regeneration_descriptor jsonb);
        CREATE TABLE gmi.automatic_report_artifacts(owner_user_id uuid,report_id text,
            artifact_kind text,content bytea,sha256 text,byte_count integer);
        GRANT SELECT ON gmi.automatic_reports,gmi.automatic_report_artifacts
            TO gmi_auth_function_owner;
    """,
        role="postgres",
    )
    for signature, definition in (
        (capture_sql.CAPTURE_SIGNATURE, capture(capture_sql.CAPTURE)),
        (expiry_sql.EXPIRED_CAPTURE_SIGNATURE, capture(expiry_sql.EXPIRED_CAPTURE)),
        (target_sql.DERIVE_SIGNATURE, derive(target_sql.DERIVE)),
    ):
        proof.run(
            "install-candidate-" + signature.split("(")[0],
            definition.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            + f"; ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            + f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;",
            role="postgres",
        )
    descriptor = {
        "scope": case.stored.command.identity.scope.model_dump(mode="json"),
        "report_language": None,
        "steam_supplement": None,
    }
    proof.run(
        "seed-owned-parent",
        f"""
        INSERT INTO gmi.automatic_reports VALUES('{identity(1)}','{PARENT}',
            'active','joint_game_evidence',convert_from({bytea(descriptor)},'UTF8')::jsonb);
        INSERT INTO gmi.automatic_report_artifacts VALUES
            ('{identity(1)}','{PARENT}','json',convert_to('synthetic-original','UTF8'),
             encode(sha256(convert_to('synthetic-original','UTF8')),'hex'),18),
            ('{identity(1)}','{PARENT}','markdown',convert_to('synthetic-text','UTF8'),
             encode(sha256(convert_to('synthetic-text','UTF8')),'hex'),14);
    """,
        role="postgres",
    )
    # Bind the exact fictional parent digest in the immutable test command.
    import hashlib

    command = case.stored.command
    assert isinstance(command, ReportJobCommand)
    case = replace(
        case,
        stored=StoredProductCommand(
            command=ReportJobCommand.model_validate(
                {
                    **command.model_dump(),
                    "parent": QueuedReportParent(
                        report_id=PARENT,
                        original_sha256=hashlib.sha256(
                            b"synthetic-original"
                        ).hexdigest(),
                    ),
                }
            )
        ),
    )
    raw_command = bytea(case.stored.model_dump(mode="json"))
    proof.run(
        "bind-fictional-parent-digest",
        f"UPDATE gmi.product_jobs SET command_content={raw_command},"
        f"command_sha256=encode(sha256({raw_command}),'hex');",
        role="postgres",
    )
    raw = proof.run("current-child-captured", context(case) + read(case), owner=1)
    captured = AutomaticGamalyticTargetInput.capture(json.loads(raw))
    expected = captured.prepare(
        case.context, case.current_policy, authorization=case.authorization, now=now
    )
    assert expected == case.bind(at=now)
    derived = proof.run(
        "child-derived",
        "SELECT gmi.derive_automatic_gamalytic_target("
        + f"convert_from({bytea(json.loads(raw))},'UTF8')::jsonb,"
        + f"'{expected.operation_id}','{now.isoformat()}');",
        owner=1,
    )
    assert json.loads(derived)["preview"] == expected.model_dump(mode="json")
    for label, mutation, restore in (
        (
            "foreign-owner",
            f"UPDATE gmi.automatic_reports SET owner_user_id='{identity(2)}'",
            f"UPDATE gmi.automatic_reports SET owner_user_id='{identity(1)}'",
        ),
        (
            "deleted-parent",
            "UPDATE gmi.automatic_reports SET lifecycle_state='deleted'",
            "UPDATE gmi.automatic_reports SET lifecycle_state='active'",
        ),
        (
            "changed-scope",
            "UPDATE gmi.automatic_reports SET "
            "regeneration_descriptor=jsonb_set(regeneration_descriptor,'{scope}','{}')",
            f"UPDATE gmi.automatic_reports SET "
            f"regeneration_descriptor=convert_from({bytea(descriptor)},'UTF8')::jsonb",
        ),
        (
            "changed-language",
            "UPDATE gmi.automatic_reports SET "
            "regeneration_descriptor=jsonb_set(regeneration_descriptor,'{report_language}','\"en\"')",
            f"UPDATE gmi.automatic_reports SET "
            f"regeneration_descriptor=convert_from({bytea(descriptor)},'UTF8')::jsonb",
        ),
        (
            "changed-original",
            "UPDATE gmi.automatic_report_artifacts SET "
            "sha256=repeat('f',64) WHERE artifact_kind='json'",
            "UPDATE gmi.automatic_report_artifacts SET "
            "sha256=encode(sha256(content),'hex') WHERE artifact_kind='json'",
        ),
        (
            "changed-markdown",
            "UPDATE gmi.automatic_report_artifacts SET "
            "byte_count=1 WHERE artifact_kind='markdown'",
            "UPDATE gmi.automatic_report_artifacts SET "
            "byte_count=octet_length(content) WHERE artifact_kind='markdown'",
        ),
    ):
        proof.run(label + "-mutate", mutation, role="postgres")
        proof.run(
            label + "-rejected", context(case) + read(case), owner=1, error="P0001"
        )
        proof.run(label + "-restore", restore, role="postgres")
    assert (
        proof.run("unchanged-child-replay", context(case) + read(case), owner=1) == raw
    )
    proof.run(
        "cross-owner-rejected", context(case) + read(case), owner=2, error="P0001"
    )
    proof.run(
        "stale-fence-rejected",
        context(case) + "SET LOCAL app.product_job_fence='2';" + read(case),
        owner=1,
        error="P0001",
    )
    expired = child(fixture(2, datetime.now(UTC) - timedelta(seconds=151)))
    expired_command = expired.stored.command
    assert isinstance(expired_command, ReportJobCommand)
    expired = replace(
        expired,
        stored=StoredProductCommand(
            command=expired_command.model_copy(
                update={"parent": case.stored.command.parent}
            )
        ),
    )
    seed(proof, expired)
    expired_descriptor = dict(
        descriptor,
        scope=expired_command.identity.scope.model_dump(mode="json"),
    )
    proof.run(
        "seed-expired-owned-parent",
        f"""
        UPDATE gmi.uniform_research_policies
            SET content={bytea(expired.current_policy.model_dump(mode="json"))},
                sha256='{expired.current_policy.sha256}',
                policy=convert_from(
                    {bytea(expired.current_policy.model_dump(mode="json"))},'UTF8')::jsonb
            WHERE revision={expired.current_policy.revision};
        INSERT INTO gmi.automatic_reports VALUES('{identity(2)}','{PARENT}',
            'active','joint_game_evidence',
            convert_from({bytea(expired_descriptor)},'UTF8')::jsonb);
        INSERT INTO gmi.automatic_report_artifacts
            SELECT '{identity(2)}',report_id,artifact_kind,content,sha256,byte_count
            FROM gmi.automatic_report_artifacts WHERE owner_user_id='{identity(1)}';
        UPDATE gmi.product_jobs
            SET lease_expires_at=clock_timestamp()+interval '120 seconds'
            WHERE owner_user_id='{identity(2)}';
        """,
        role="postgres",
    )
    expiry_read = (
        "SELECT gmi.capture_expired_gamalytic_input("
        f"'{identity(2)}','{expired.execution.attempt_id}',"
        f"'{expired.execution.sha256}','commercial_target')"
    )
    proof.run(
        "expired-child-live-read-rejected",
        context(expired) + read(expired),
        owner=2,
        error="P0001",
    )
    expiry_raw = proof.run(
        "expired-child-readonly-capture", context(expired) + expiry_read, owner=2
    )
    assert json.loads(expiry_raw)["command_sha256"] == expired.stored.sha256
    proof.run(
        "expired-parent-deleted",
        f"UPDATE gmi.automatic_reports SET lifecycle_state='deleted' "
        f"WHERE owner_user_id='{identity(2)}'",
        role="postgres",
    )
    proof.run(
        "expired-deleted-parent-rejected",
        context(expired) + expiry_read,
        owner=2,
        error="P0001",
    )
    return {
        "passed": True,
        "expired_child_capture_with_custody": True,
        "old_sql_rejection_reproduced": True,
        "current_child_capture_and_derivation": True,
        "parent_guards": 6,
        "lease_and_owner_guards": True,
        "replay_identical": True,
        "live_calls": 0,
        "production_changes": 0,
        "limitation": (
            "synthetic parent/password/fee prerequisites; "
            "full worker and migration separate"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    proof = Proof(args.container, args.output)
    result: dict[str, object] = {"passed": False}
    try:
        result = verify(proof)
    finally:
        result["calls"] = proof.calls
        args.output.write_text(
            json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: v for k, v in result.items() if k != "calls"}))


if __name__ == "__main__":
    main()

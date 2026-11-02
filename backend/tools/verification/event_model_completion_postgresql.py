"""Offline native mixed completion: real source/fee guards, synthetic parents.

Reuses the proven source acquisition and two-stage accounting fixture to reach a
closed operation. This does not grant runtime access or publish a report.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID

from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.storage.postgresql import event_model_completion as sql
from tools.verification.event_model_fees_postgresql import (
    snapshot,
)
from tools.verification.event_model_fees_postgresql import (
    verify as closed_fixture,
)
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.official_web_completion_postgresql import context

# Fixed test statements with synthetic IDs only.
# ruff: noqa: E501


def install(proof: Proof) -> None:
    proof.run(
        "install-private-completed-capture",
        "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in sql.definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in sql.definitions()
        ),
        role="postgres",
    )


def catalog(proof: Proof) -> None:
    for signature, body in sql.definitions():
        readback = json.loads(
            proof.run(
                "catalog-" + signature.split("(")[0],
                f"SELECT jsonb_build_object('body',p.prosrc,'owner',pg_get_userbyid(p.proowner),"
                "'definer',p.prosecdef,'config',p.proconfig,"
                f"'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'))"
                f" FROM pg_proc p WHERE p.oid='gmi.{signature}'::regprocedure;",
                role="postgres",
            )
        )
        match = re.search(r"AS \$(\w+)\$(.*?)\$\1\$", body, re.S)
        assert match is not None
        assert readback == {
            "body": match.group(2),
            "owner": "gmi_auth_function_owner",
            "definer": False,
            "config": ["search_path=pg_catalog, gmi, pg_temp"],
            "runtime": False,
        }


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    prior = closed_fixture(proof)
    install(proof)
    before = snapshot(proof, "completion-before-capture")
    fee = before["fees"][0]
    owner, attempt = fee["owner_user_id"], fee["attempt_id"]
    journal = OfficialWebCollectionRecord.model_validate_json(
        bytes.fromhex(before["web"][0])
    )
    deadline = proof.run(
        "original-session-deadline",
        f"SELECT session_deadline FROM gmi.product_jobs WHERE owner_user_id='{owner}' AND request_id='{attempt}'",
        role="postgres",
    )
    bound = context(journal) + f"SET LOCAL app.password_deadline='{deadline}';"
    query = f"SELECT gmi.capture_news_model_completion('{owner}','{attempt}')"
    result = proof.run("capture-closed-mixed-result", bound + query, owner=1)
    value = NewsCompletionInput.model_validate_json(result)
    assert value.version == "news-completion-input-v2"
    assert value.binding.model_dump(mode="json") == fee["binding"]
    assert value.attempt.model_dump(mode="json") == before["attempts"][0]
    assert value.spent_usd_nano == (1, 2)
    assert not value.attempt.successful_report and value.attempt.result is None
    assert len(value.records) == 1
    assert value.records[0].version == "retained-official-web-excerpt-v1"
    assert [row.status for row in value.observations] == ["completed", "completed"]
    assert before["owner"]["active_count"] == 0
    assert all(credit is None for credit in before["credits"])
    routed = proof.run(
        "completed-input-router",
        bound
        + f"SELECT encode(gmi.read_completed_news_model_input('{owner}','{attempt}'),'hex')",
        owner=1,
    )
    assert json.loads(bytes.fromhex(routed)) == [
        row.model_dump(mode="json") for row in value.records
    ]
    repeated = NewsCompletionInput.model_validate_json(
        proof.run(
            "repeat-read-no-new-dispatch",
            bound + query,
            owner=1,
        )
    )
    assert repeated.model_dump(exclude={"captured_at"}) == value.model_dump(
        exclude={"captured_at"}
    )
    assert repeated.captured_at >= value.captured_at
    assert snapshot(proof, "completion-reads-preserve-all-accounting") == before

    for name, extra, error in (
        (
            "wrong-worker",
            f"SET LOCAL app.product_job_worker='{UUID(int=999)}';",
            "execution lease unavailable",
        ),
        (
            "revoked-session",
            "SET LOCAL app.synthetic_revoked='true';",
            "authentication unavailable",
        ),
        (
            "wrong-session",
            f"SET LOCAL app.password_session_id='{UUID(int=999)}';",
            "execution lease unavailable",
        ),
    ):
        proof.run(name, bound + extra + query, owner=1, error=error)
    proof.run("wrong-owner", bound + query, owner=2, error="authority unavailable")
    proof.run(
        "runtime-cannot-call-private-completion",
        bound + query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function",
    )

    prefix = (
        f"SET LOCAL app.current_user_id='{owner}'; SET LOCAL ROLE gmi_auth_function_owner;"
        + bound
    )
    for name, mutation, error in (
        (
            "missing-completed-response",
            "DELETE FROM gmi.model_executions WHERE stage='synthesis';",
            "completed model binding unavailable",
        ),
        (
            "noncompleted-remote-response",
            "UPDATE gmi.model_executions SET remote_status='failed',observation=jsonb_set(observation,'{status}','\"failed\"'::jsonb) WHERE stage='synthesis';",
            "completed role differs",
        ),
        (
            "unknown-remote-response",
            "UPDATE gmi.model_executions SET remote_status='unknown',observation=NULL,response_id=NULL WHERE stage='synthesis';",
            "completed role differs",
        ),
        (
            "expired-model-window",
            "UPDATE gmi.news_model_operations SET created_at=statement_timestamp()-interval '271 seconds',deadline_at=statement_timestamp()-interval '1 second';",
            "completed model binding unavailable",
        ),
        (
            "different-current-checkpoint",
            """UPDATE gmi.product_jobs SET
            execution_checkpoint_content=gmi.news_binding_canonical(
              convert_from(execution_checkpoint_content,'UTF8')::jsonb||'{"diagnostic":"changed"}'::jsonb,0),
            execution_checkpoint_sha256=encode(sha256(gmi.news_binding_canonical(
              convert_from(execution_checkpoint_content,'UTF8')::jsonb||'{"diagnostic":"changed"}'::jsonb,0)),'hex');""",
            "scope or policy changed",
        ),
    ):
        proof.run(name, mutation + prefix + query, role="postgres", error=error)
    verify_source_accounting(proof, owner, attempt)
    assert (
        snapshot(proof, "failed-captures-rollback-and-preserve-unknown-credits")
        == before
    )
    catalog(proof)
    return {
        "status": "passed",
        "predecessor_scope": prior,
        "operations": len(proof.calls),
        "expected_refusals": sum(
            row["expected_error"] is not None for row in proof.calls
        ),
        "definitions_read_back": len(sql.definitions()),
        "completion_version": value.version,
        "actual_model_calls": 0,
        "publication": "not run; original/checkpoint/admission and typed claim writes remain synthetic parents",
    }


def verify_source_accounting(proof: Proof, owner: str, attempt: str) -> None:
    """Exercise the shared source guard without renewing expired model clocks.

    The source receipt projection cannot erase posted money. Its independently
    persisted journal and money receipt stay immutable. This guard is shared by
    fresh, running and completed mixed input; it is not a new completion claim.
    """
    proof.run(
        "posted-source-receipt-cannot-be-erased",
        "UPDATE gmi.daily_product_attempts SET revision=revision+1,updated_at=clock_timestamp(),"
        "state=jsonb_set(state,'{source_charges,0,receipt,money}','null'::jsonb)"
        f" WHERE owner_user_id='{owner}' AND attempt_id='{attempt}';"
        f"SET LOCAL app.current_user_id='{owner}';SET LOCAL ROLE gmi_auth_function_owner;"
        f"SELECT gmi.read_official_web_event_input_internal('{owner}','{attempt}');",
        role="postgres",
        error="Web product receipt lacks exact saved custody.",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof = Proof(args.container, args.output / "operations.json")
    result = verify(proof)
    (args.output / "summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

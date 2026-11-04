"""Native original-source identity checks over real wait constraints, offline.

Reuses a task-labelled networkless database container and creates a new database.
Parent jobs, source records and current guard are explicit synthetic stubs: this
is not full model admission, fees, worker recovery or migration acceptance.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from game_market_intel.storage.postgresql import official_web_wait_origin as origin
from tools.verification.gamalytic_allowance_postgresql import identity
from tools.verification.official_web_wait_history_postgresql import (
    DATABASE,
    HistoryProof,
    claim_sql,
    complete_sql,
    install,
    predicate,
    read,
    seed,
)

# Long fixed synthetic SQL is retained for exact fault attribution.
# ruff: noqa: E501


def verify(proof: HistoryProof) -> dict[str, Any]:
    install(proof)
    waiting = seed(proof, 1)
    other = seed(proof, 2)
    owner, request = str(waiting.owner_user_id), str(waiting.request_id)
    pending = str(waiting.sources[0].operation_id)
    extra = identity(1200)
    current = (
        f"SET LOCAL app.product_job_worker='{identity(902)}';"
        "SET LOCAL app.product_job_fence='9';"
        f"SET LOCAL app.password_session_id='{identity(903)}';"
    )
    proof.run(
        "install-source-origin-with-explicit-parent-stubs",
        """
ALTER TABLE gmi.product_jobs ADD session_id uuid,ADD worker_id uuid,ADD fence bigint,
    ADD request_sha256 text,ADD checkpoint_sha256 text,ADD closed_at timestamptz,
    ADD cancellation_requested_at timestamptz;
CREATE TABLE gmi.automatic_research_plans(owner_user_id uuid,attempt_id uuid,sha256 text,plan jsonb);
CREATE TABLE gmi.official_web_collection_records(owner_user_id uuid,attempt_id uuid,operation_id uuid,binding_sha256 text,record jsonb);
CREATE TABLE gmi.official_web_completion_authority(owner_user_id uuid,operation_id uuid,binding_sha256 text,session_id uuid,worker_id uuid,fence bigint);
CREATE FUNCTION gmi.require_product_job_model_phase(p_owner uuid,p_request uuid,p_phase text)
RETURNS boolean LANGUAGE sql STABLE AS $stub$
    SELECT p_phase='news' AND EXISTS(SELECT 1 FROM gmi.product_jobs j
        WHERE j.owner_user_id=p_owner AND j.request_id=p_request
            AND j.worker_id=NULLIF(current_setting('app.product_job_worker',true),'')::uuid
            AND j.fence=NULLIF(current_setting('app.product_job_fence',true),'')::bigint
            AND j.session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid);
$stub$;
CREATE FUNCTION gmi.official_web_wait_checkpoint_internal(j gmi.product_jobs)
RETURNS text LANGUAGE sql STABLE AS $stub$ SELECT j.checkpoint_sha256 $stub$;
"""
        + origin.ORIGIN
        + f"""
REVOKE ALL ON FUNCTION gmi.{origin.SIGNATURE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{origin.SIGNATURE} TO gmi_auth_function_owner;
GRANT SELECT ON gmi.product_jobs,gmi.automatic_research_plans,gmi.official_web_collection_records,gmi.official_web_completion_authority TO gmi_auth_function_owner;
UPDATE gmi.product_jobs SET session_id='{identity(903)}',worker_id='{identity(902)}',fence=9,
    request_sha256='{"a" * 64}',checkpoint_sha256='{"c" * 64}';
INSERT INTO gmi.automatic_research_plans VALUES('{owner}','{request}','{"b" * 64}',
    '{{"policy":{{"official_web":{{"accounting_wait":"official-web-accounting-wait-v1"}}}}}}');
INSERT INTO gmi.official_web_collection_records
SELECT '{owner}','{request}',op,binding,jsonb_build_object('binding',jsonb_build_object(
    'request_sha256','{"a" * 64}','parent_execution_sha256','{"b" * 64}'))
FROM (VALUES('{pending}'::uuid,'{"1" * 64}'),('{extra}'::uuid,'{"2" * 64}')) s(op,binding);
INSERT INTO gmi.official_web_completion_authority
SELECT owner_user_id,operation_id,binding_sha256,'{identity(901)}','{identity(900)}',7
    FROM gmi.official_web_collection_records;
""",
        role="postgres",
    )

    def call(operation: str = pending, binding: str = "1" * 64) -> str:
        return f"SELECT gmi.official_web_wait_source_origin_internal('{owner}','{request}','{operation}','{binding}')"

    proof.run(
        "open-wait-cannot-resume",
        current + call(),
        owner=1,
        error="Web event recovery is not the sealed ready phase.",
    )
    proof.run(
        "match-original-wait",
        claim_sql(waiting, 1) + ";" + complete_sql(waiting, 1, matched=True),
        role="postgres",
    )
    proof.run(
        "close-ready-original",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='ready' WHERE {predicate(waiting)}",
        role="postgres",
    )
    ready = read(proof, waiting, "read-ready-original")
    before = ready.model_dump_json()
    expected = dict(session_id=identity(901), worker_id=identity(900), fence=7)
    for name, op, binding in (
        ("pending-source", pending, "1" * 64),
        ("already-settled-source", extra, "2" * 64),
    ):
        actual = json.loads(proof.run(name, current + call(op, binding), owner=1))
        assert actual == expected
    untouched = json.loads(
        proof.run(
            "current-authentication-stays-current",
            current
            + f"SELECT jsonb_build_object('origin',gmi.official_web_wait_source_origin_internal('{owner}','{request}','{pending}','{'1' * 64}'),"
            "'worker',current_setting('app.product_job_worker'),'fence',current_setting('app.product_job_fence'),"
            "'session',current_setting('app.password_session_id'))",
            owner=1,
        )
    )
    assert untouched == dict(
        origin=expected, worker=identity(902), fence="9", session=identity(903)
    )
    for name, changes in (
        (
            "same-fence",
            f"UPDATE gmi.product_jobs SET fence=7 WHERE owner_user_id='{owner}';SET LOCAL app.product_job_fence='7';",
        ),
        (
            "changed-checkpoint",
            f"UPDATE gmi.product_jobs SET checkpoint_sha256='{'e' * 64}' WHERE owner_user_id='{owner}';",
        ),
        (
            "changed-request",
            f"UPDATE gmi.product_jobs SET request_sha256='{'e' * 64}' WHERE owner_user_id='{owner}';",
        ),
        (
            "changed-plan",
            f"UPDATE gmi.automatic_research_plans SET sha256='{'e' * 64}';",
        ),
    ):
        proof.run(
            name,
            current + changes + call(),
            owner=1,
            role="postgres",
            error="Web event recovery is not the sealed ready phase.",
        )
    for name, changes in (
        (
            "changed-source-session",
            f"UPDATE gmi.official_web_completion_authority SET session_id='{identity(990)}' WHERE operation_id='{extra}';",
        ),
        (
            "changed-source-worker",
            f"UPDATE gmi.official_web_completion_authority SET worker_id='{identity(990)}' WHERE operation_id='{extra}';",
        ),
        (
            "changed-source-fence",
            f"UPDATE gmi.official_web_completion_authority SET fence=6 WHERE operation_id='{extra}';",
        ),
        (
            "missing-source-origin",
            f"DELETE FROM gmi.official_web_completion_authority WHERE operation_id='{extra}';",
        ),
    ):
        proof.run(
            name,
            current + changes + call(extra, "2" * 64),
            owner=1,
            role="postgres",
            error="Web event original source identity differs.",
        )
    proof.run(
        "wrong-source-binding",
        current + call(extra, "3" * 64),
        owner=1,
        error="Web event original source identity differs.",
    )
    proof.run(
        "foreign-owner",
        current + call(),
        owner=2,
        error="Web event current execution unavailable.",
    )
    proof.run(
        "stale-current-worker",
        current + f"SET LOCAL app.product_job_worker='{identity(900)}';" + call(),
        owner=1,
        error="Web event current execution unavailable.",
    )
    proof.run(
        "runtime-has-no-origin-interface",
        current + call(),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "cancelled-product",
        current
        + f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp() WHERE owner_user_id='{owner}';"
        + call(),
        owner=1,
        role="postgres",
        error="Web event current worker unavailable.",
    )
    proof.run(
        "cancel-second-wait",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='cancelled' WHERE {predicate(other)}",
        role="postgres",
    )
    proof.run(
        "cancelled-wait-refused",
        current
        + f"SELECT gmi.official_web_wait_source_origin_internal('{other.owner_user_id}','{other.request_id}','{extra}','{'2' * 64}')",
        owner=2,
        error="Web event recovery is not the sealed ready phase.",
    )
    proof.run(
        "seed-no-wait-parent",
        f"INSERT INTO gmi.product_jobs(owner_user_id,request_id,session_id,worker_id,fence) VALUES('{identity(3)}','{identity(103)}','{identity(903)}','{identity(902)}',9)",
        role="postgres",
    )
    ordinary = json.loads(
        proof.run(
            "normal-uninterrupted-origin",
            current
            + f"SELECT gmi.official_web_wait_source_origin_internal('{identity(3)}','{identity(103)}','{extra}','{'2' * 64}')",
            owner=3,
        )
    )
    assert ordinary == dict(session_id=identity(903), worker_id=identity(902), fence=9)
    assert (
        read(proof, waiting, "independent-final-wait-readback").model_dump_json()
        == before
    )
    assert (
        json.loads(
            proof.run(
                "independent-final-source-origin",
                current + call(extra, "2" * 64),
                owner=1,
            )
        )
        == expected
    )
    return dict(
        native_checks=len(proof.calls),
        database=DATABASE,
        provider_calls=0,
        source_reuse=True,
        current_context_preserved=True,
        runtime_acl_private=True,
        synthetic_parent_and_model_guard=True,
        full_model_admission=False,
        full_worker=False,
        full_migration=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new output under an existing evidence directory.")
    proof = HistoryProof(args.container, args.output)
    try:
        result = verify(proof)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    failure_class=type(error).__name__,
                    database=DATABASE,
                    calls=proof.calls,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(dict(status="passed", summary=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

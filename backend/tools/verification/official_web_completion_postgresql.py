"""Networkless original-proof completion; real job constraints and lease guard.

Password authority and product parents are synthetic. This is not whole worker,
provider admission, real session issuance, migration or hosted acceptance.
"""

# Explicit bounded synthetic SQL keeps the executed fixture inspectable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import byte_sql, parse
from official_web_money_recovery_postgresql import install as install_recovery
from official_web_money_recovery_postgresql import readback
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.storage.postgresql import official_web_completion_schema as sql
from game_market_intel.storage.postgresql import product_job_schema as jobs
from game_market_intel.storage.postgresql import product_job_source as lease
from game_market_intel.storage.postgresql.automatic_collection import canonical


def context(journal: OfficialWebCollectionRecord) -> str:
    b = journal.binding
    return (
        f"SET LOCAL app.password_session_id='{b.session_id}';"
        f"SET LOCAL app.password_credential_digest='{'a' * 64}';"
        "SET LOCAL app.password_policy_version='synthetic-original-proof';"
        f"SET LOCAL app.password_deadline='{b.deadline_at.isoformat()}';"
        f"SET LOCAL app.product_job_worker='{b.worker_id}';"
        f"SET LOCAL app.product_job_fence='{b.fence}';"
    )


def install(proof: Proof) -> None:
    install_recovery(proof)
    proof.run(
        "install-original-completion",
        jobs.DDL + "GRANT SELECT,UPDATE ON gmi.product_jobs TO gmi_auth_function_owner;"
        "CREATE FUNCTION gmi.password_policy_lock() RETURNS void LANGUAGE sql AS $$ SELECT pg_advisory_xact_lock_shared(773381) $$;"
        "CREATE FUNCTION gmi.password_business_guard(uuid) RETURNS boolean LANGUAGE sql AS $$ SELECT current_setting('app.synthetic_revoked',true) IS DISTINCT FROM 'true' $$;"
        + lease.LEASE
        + f"ALTER FUNCTION gmi.{lease.LEASE_SIGNATURE} OWNER TO gmi_auth_function_owner;"
        + sql.DDL
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in sql.FUNCTIONS
        )
        + ";".join(sql.security_statements())
        + ";"
        + sql.TRIGGERS,
        role="postgres",
    )


def seed_job(proof: Proof, journal: OfficialWebCollectionRecord) -> None:
    b = journal.binding
    start = b.created_at.isoformat()
    proof.run(
        "seed-real-job-constraints-synthetic-claim",
        "INSERT INTO gmi.product_jobs(owner_user_id,request_id,request_sha256,command_sha256,quote_sha256,"
        "command_content,quote_content,kind,state,phase,revision,fence,accepted_at,wait_deadline,"
        "execution_seconds,execution_started_at,execution_deadline,worker_id,claimed_at,lease_expires_at,"
        "session_id,credential_digest,session_policy,session_deadline,reservation_day,reservation_pending,reserved_units)"
        f"VALUES('{b.owner_user_id}','{b.attempt_id}','{b.request_sha256}',encode(sha256('{{}}'::bytea),'hex'),"
        f"encode(sha256('{{}}'::bytea),'hex'),'{{}}'::bytea,'{{}}'::bytea,'report','processing','sources',2,{b.fence},"
        f"'{start}','{start}'::timestamptz+interval '30 minutes',1800,'{start}',"
        f"'{start}'::timestamptz+interval '30 minutes','{b.worker_id}','{start}',clock_timestamp()+interval '60 seconds',"
        f"'{b.session_id}',decode('{'a' * 64}','hex'),'synthetic-original-proof','{b.deadline_at.isoformat()}',"
        f"('{start}'::timestamptz AT TIME ZONE 'UTC')::date,false,260)",
        role="postgres",
    )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    attempt, journal = seed(proof, 1)
    b = journal.binding
    bound = context(journal)
    register, registered = statement(attempt, 1, journal, "register")
    baseline = readback(proof, "before-authority")
    proof.run(
        "missing-job-refuses-registration",
        bound + register,
        owner=1,
        error="Web original authority unavailable.",
    )
    seed_job(proof, journal)
    proof.run(
        "missing-proof-refuses-registration",
        register,
        owner=1,
        error="Product job execution lease unavailable.",
    )
    proof.run(
        "revoked-proof-refuses-registration",
        bound + "SET LOCAL app.synthetic_revoked='true';" + register,
        owner=1,
        error="Product execution authentication unavailable.",
    )
    assert readback(proof, "failed-capture-rolled-back-fees") == baseline
    assert (
        parse(proof.run("capture-committed-origin", bound + register, owner=1))
        == journal
    )

    evidence = WebMoneyEvidence(
        binding_sha256=b.sha256,
        evidence_sha256="8" * 64,
        actual_usd_nano=140,
        verified_at=datetime.now(UTC),
    )
    retain = (
        "SELECT encode(gmi.retain_official_web_money("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}',{byte_sql(canonical(evidence))}),'hex')"
    )
    proof.run(
        "reserved-is-not-dispatched",
        bound + retain,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Web completion proof differs",
    )
    dispatched = journal.dispatch(datetime.now(UTC))
    dispatch, attempt = statement(registered, 2, dispatched, "dispatch")
    assert (
        parse(proof.run("synthetic-private-dispatch", bound + dispatch, owner=1))
        == dispatched
    )
    journal = dispatched
    evidence = evidence.model_copy(update={"verified_at": datetime.now(UTC)})
    retain = (
        "SELECT encode(gmi.retain_official_web_money("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}',{byte_sql(canonical(evidence))}),'hex')"
    )
    saved = journal.verify_money(evidence, datetime.now(UTC))
    posting, after = statement(attempt, 3, saved, "money")
    posting = posting.replace(
        "gmi.official_web_product_command_internal(",
        "gmi.complete_official_web_money(",
        1,
    )
    # The journal is revision2: the fixed money entry has no action argument.
    posting = posting.replace(",2,'money',", ",2,", 1)
    assert "'money'" not in posting

    before = readback(proof, "before-completion-refusals")
    mutations = {
        "session": f"app.password_session_id='{identity(99)}'",
        "digest": f"app.password_credential_digest='{'b' * 64}'",
        "policy": "app.password_policy_version='different'",
        "deadline": "app.password_deadline='2000-01-01T00:00:00Z'",
        "worker": f"app.product_job_worker='{identity(98)}'",
        "fence": "app.product_job_fence='2'",
    }
    for label, mutation in mutations.items():
        proof.run(
            "foreign-" + label,
            bound + "SET LOCAL " + mutation + ";" + retain,
            owner=1,
            role="gmi_authenticated_runtime",
            error="Web completion proof differs",
        )
    proof.run(
        "foreign-owner",
        bound + retain,
        owner=2,
        role="gmi_authenticated_runtime",
        error="Web completion authority unavailable.",
    )
    proof.run(
        "private-dispatch-not-granted",
        bound + dispatch,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for function official_web_product_command_internal",
    )
    proof.run(
        "direct-proof-table-not-granted",
        "SELECT * FROM gmi.official_web_completion_authority",
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied for table official_web_completion_authority",
    )
    assert readback(proof, "refusals-have-no-mutation") == before

    proof.run(
        "takeover-cancel-expire-current-job",
        f"UPDATE gmi.product_jobs SET worker_id='{identity(99)}',fence=2,"
        f"session_id='{identity(98)}',credential_digest=decode('{'b' * 64}','hex'),"
        "lease_expires_at=clock_timestamp()-interval '1 second',cancellation_requested_at=clock_timestamp(),"
        f"session_deadline=clock_timestamp()-interval '1 second' WHERE owner_user_id='{b.owner_user_id}'",
        role="postgres",
    )
    proof.run(
        "old-proof-no-new-lease",
        bound
        + f"SELECT gmi.require_product_job_lease(j,true) FROM gmi.product_jobs j WHERE owner_user_id='{b.owner_user_id}'",
        owner=1,
        error="Product job execution lease unavailable.",
    )
    late = bound + "SET LOCAL app.synthetic_revoked='true';"
    proof.run(
        "same-transaction-custody-not-durable",
        late + retain + ";" + posting,
        owner=1,
        role="gmi_authenticated_runtime",
        error="Commit verified web receipt",
    )
    assert readback(proof, "noncommitted-receipt-rolled-back") == before
    proof.run(
        "finite-ledger-competing-hold",
        f"UPDATE gmi.research_cost_owners SET limit_units=150,held_units=held_units+50 WHERE owner_user_id='{b.owner_user_id}';"
        "UPDATE gmi.research_cost_control SET held_units=held_units+50 WHERE singleton=1",
        role="postgres",
    )
    assert bytes.fromhex(
        proof.run(
            "retain-original-after-revocation",
            late + retain,
            owner=1,
            role="gmi_authenticated_runtime",
        )
    ) == canonical(evidence)
    pending = readback(proof, "retained-before-posting")
    assert pending["pending"] and pending["records"][0]["money"] is None
    proof.run(
        "finite-posting-refusal",
        late + posting,
        owner=1,
        role="gmi_authenticated_runtime",
        error="violates check constraint",
    )
    assert readback(proof, "receipt-survives-refusal") == pending
    read = f"SELECT jsonb_build_object('revision',revision,'committed',committed,'evidence',encode(evidence,'hex')) FROM gmi.read_official_web_money('{b.owner_user_id}','{b.operation_id}','{b.sha256}')"
    observed = json.loads(
        proof.run(
            "independent-runtime-read",
            late + read,
            owner=1,
            role="gmi_authenticated_runtime",
        )
    )
    assert observed == {
        "revision": 3,
        "committed": True,
        "evidence": canonical(evidence).hex(),
    }
    proof.run(
        "release-only-synthetic-competing-hold",
        f"UPDATE gmi.research_cost_owners SET held_units=held_units-50 WHERE owner_user_id='{b.owner_user_id}';"
        "UPDATE gmi.research_cost_control SET held_units=held_units-50 WHERE singleton=1",
        role="postgres",
    )
    assert (
        parse(
            proof.run(
                "post-original-known-cost",
                late + posting,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )
        == saved
    )
    result = readback(proof, "posted-accounting")
    assert not result["pending"] and result["attempts"][0] == after.model_dump(
        mode="json"
    )
    assert result["days"][0]["successful_reports"] == 0
    assert result["days"][0]["paid_attempts"] == 1
    assert result["days"][0]["spent_units"] == 140
    assert (
        parse(
            proof.run(
                "idempotent-post-no-extra-fee",
                late + posting,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )
        == saved
    )
    proof.run(
        "immutable-origin",
        "UPDATE gmi.official_web_completion_authority SET fence=fence+1",
        role="postgres",
        error="Web recovery audit is append-only.",
    )
    proof.run(
        "closed-job-clears-live-proof",
        f"UPDATE gmi.product_jobs SET state='cancelled',closed_at=clock_timestamp(),worker_id=NULL,"
        "claimed_at=NULL,lease_expires_at=NULL,credential_digest=NULL,command_content=NULL,quote_content=NULL "
        f"WHERE owner_user_id='{b.owner_user_id}'",
        role="postgres",
    )
    assert (
        json.loads(
            proof.run(
                "read-after-job-closure",
                late + read,
                owner=1,
                role="gmi_authenticated_runtime",
            )
        )["revision"]
        == 4
    )
    assert readback(proof, "replays-and-close-preserve-cost") == result
    definitions = json.loads(
        proof.run(
            "independent-wrapper-catalog",
            "SELECT jsonb_agg(jsonb_build_object('name',p.oid::regprocedure::text,'body',p.prosrc,"
            "'definer',p.prosecdef,'config',p.proconfig,'owner',pg_get_userbyid(p.proowner),"
            "'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'))) "
            "FROM pg_proc p WHERE p.oid IN("
            + ",".join(f"'gmi.{sig}'::regprocedure" for sig, _ in sql.FUNCTIONS)
            + ")",
            role="postgres",
        )
    )
    assert len(definitions) == len(sql.FUNCTIONS)
    for signature, body in sql.FUNCTIONS:
        actual = next(
            item for item in definitions if item["name"] == "gmi." + signature
        )
        match = re.search(r"AS \$([a-z_]+)\$(.*?)\$\1\$;", body, re.S)
        assert match is not None and actual["body"] == match.group(2)
        assert actual["owner"] == "gmi_auth_function_owner"
        assert actual["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        assert actual["runtime"] is (signature in sql.PUBLIC_SIGNATURES)
        assert actual["definer"] is (signature in sql.PUBLIC_SIGNATURES)
    return {
        "accounting": result,
        "definitions": definitions,
        "scope": "real job constraints and lease guard; synthetic password authority and product parents",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        result = verify(proof)
    except Exception:
        args.output.write_text(
            json.dumps({"status": "failed", "calls": proof.calls}, indent=2),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

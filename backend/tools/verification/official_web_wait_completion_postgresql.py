"""Native delayed-accounting completion over real journals/day/shared ledgers.

Synthetic parent plans, identity, wait insertion and lookup claims are explicit.
This does not prove the complete claim scheduler, migration, model admission or
production adoption. Only bounded networkless PostgreSQL is accepted.
"""

# Fixed fixture SQL keeps each operation inspectable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_budget_completion_postgresql import install as base_install
from official_web_budget_postgresql import new_journal, readback
from official_web_collection_postgresql import ROLLBACK, byte_sql, parse
from official_web_completion_postgresql import context, seed_job
from official_web_money_recovery_postgresql import retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.event_model_input import _content_seal
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
    WebAccountingReference,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    verify_official_web_credit_log,
)
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql import (
    official_web_wait_authority as authority,
)
from game_market_intel.storage.postgresql import (
    official_web_wait_completion as completion,
)
from game_market_intel.storage.postgresql import official_web_wait_lookup as lookup
from game_market_intel.storage.postgresql import official_web_wait_schema as schema
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_binding_values import TIME
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

RUNTIME = "gmi_authenticated_runtime"


def install(proof: Proof) -> None:
    base_install(proof)
    functions = (
        *schema.FUNCTIONS,
        (authority.REFERENCE_SIGNATURE, authority.REFERENCE),
        (authority.REQUIRE_SIGNATURE, authority.REQUIRE),
        *completion.FUNCTIONS,
        (lookup.FINISH_SIGNATURE, lookup.FINISH),
    )
    runtime = (*completion.RUNTIME_SIGNATURES, lookup.FINISH_SIGNATURE)
    proof.run(
        "install-actual-wait-completion-functions",
        TIME
        + schema.DDL
        + "".join(body for _, body in functions)
        + ";".join(schema.security_statements())
        + ";"
        + schema.TRIGGERS
        + "REVOKE ALL ON FUNCTION gmi.news_binding_time(timestamp with time zone) FROM PUBLIC;"
        "GRANT EXECUTE ON FUNCTION gmi.news_binding_time(timestamp with time zone) TO gmi_auth_function_owner;"
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in functions
        )
        + "".join(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {RUNTIME};"
            for signature in runtime
        ),
        role="postgres",
    )


class Sample:
    def __init__(self, proof: Proof, number: int) -> None:
        self.proof = proof
        self.number = number
        self.attempt, self.journal = seed(proof, number, new_journal(number))
        seed_job(proof, self.journal)
        self.revision = 1
        stamp = self.journal.binding.created_at
        self.advance("register", self.journal)
        self.advance("dispatch", self.journal.dispatch(stamp + timedelta(seconds=1)))
        raw = encoded(
            {"request_id": f"delayed-{number}", "usage": {"credits": 1}, "results": []}
        ).encode()
        self.advance(
            "observe",
            self.journal.observe(
                WebResponseObservation(
                    status_code=200,
                    received_bytes=len(raw),
                    body_complete=True,
                    elapsed_ms=1,
                    receipt=observe_web_response(raw, 262144),
                ),
                stamp + timedelta(seconds=2),
            ),
        )
        self.advance(
            "fail",
            self.journal.fail("web_response_invalid", stamp + timedelta(seconds=3)),
        )
        self.lookup_id = UUID(int=7000 + number)
        self.worker_id = UUID(int=8000 + number)
        self.claimed_at = datetime.now(UTC) - timedelta(seconds=4)
        self.lease_expires_at = self.claimed_at + timedelta(seconds=2)
        b = self.journal.binding
        self.wait = OfficialWebAccountingWait(
            owner_user_id=b.owner_user_id,
            request_id=b.attempt_id,
            request_sha256=b.request_sha256,
            plan_sha256=b.parent_execution_sha256,
            checkpoint_sha256="c" * 64,
            news_run_id=UUID(int=9000 + number),
            news_collection_sha256="d" * 64,
            sources=(
                WebAccountingReference(
                    operation_id=b.operation_id,
                    binding_sha256=b.sha256,
                    content_sha256=_content_seal(self.journal),
                    endpoint="search",
                ),
            ),
            opened_at=self.claimed_at - timedelta(seconds=1),
            deadline_at=self.claimed_at + timedelta(seconds=1799),
        )
        content = encoded(
            self.wait.model_dump(
                mode="json", exclude={"lookups", "closed_at", "close_reason"}
            )
        ).encode()
        proof.run(
            "seal-original-source-and-expired-lookup",
            "INSERT INTO gmi.official_web_accounting_waits(owner_user_id,request_id,scope_content,scope_sha256,scope,original_worker_id,original_fence,opened_at,deadline_at) VALUES("
            f"'{b.owner_user_id}','{b.attempt_id}',{byte_sql(content)},encode(sha256({byte_sql(content)}),'hex'),"
            f"convert_from({byte_sql(content)},'UTF8')::jsonb,'{b.worker_id}',{b.fence},'{self.wait.opened_at.isoformat()}','{self.wait.deadline_at.isoformat()}');"
            "INSERT INTO gmi.official_web_accounting_lookups(owner_user_id,request_id,ordinal,lookup_id,worker_id,claimed_at,lease_expires_at) VALUES("
            f"'{b.owner_user_id}','{b.attempt_id}',1,'{self.lookup_id}','{self.worker_id}','{self.claimed_at.isoformat()}','{self.lease_expires_at.isoformat()}');",
        )
        logs = encoded(
            {
                "logs": [
                    {
                        "request_id": f"delayed-{number}",
                        "endpoint": "search",
                        "depth": "basic",
                        "timestamp": self.journal.dispatched_at.isoformat()
                        if self.journal.dispatched_at
                        else None,
                        "credits": 1,
                    }
                ],
                "count": 1,
                "request_id": f"lookup-{number}",
            }
        ).encode()
        self.verified = verify_official_web_credit_log(
            self.journal,
            logs,
            authenticated_account_sha256="4" * 64,
            retrieved_at=self.claimed_at + timedelta(seconds=1),
        )

    def advance(self, action: str, target: OfficialWebCollectionRecord) -> None:
        query, after = statement(self.attempt, self.revision, target, action)
        result = self.proof.run(
            action, context(self.journal) + query, owner=self.number
        )
        assert parse(result) == target
        self.attempt, self.journal, self.revision = after, target, self.revision + 1

    def command(
        self, action: str, target: OfficialWebCollectionRecord
    ) -> tuple[str, ProductAttempt]:
        query, after = statement(self.attempt, self.revision, target, action)
        query = replace_once(
            query,
            "gmi.official_web_product_command_internal(",
            "gmi.complete_official_web_wait_"
            + ("budget" if action == "assessment" else "credits")
            + "(",
        )
        query = replace_once(
            query,
            f"'{self.attempt.owner_user_id}',{self.revision},",
            f"'{self.attempt.owner_user_id}','{self.lookup_id}','{self.worker_id}',{self.revision},",
        )
        return replace_once(
            query, f",{self.journal.revision},'{action}',", f",{self.journal.revision},"
        ), after

    def read(self, name: str) -> dict[str, Any]:
        b = self.journal.binding
        result: dict[str, Any] = json.loads(
            self.proof.run(
                name,
                "SELECT jsonb_build_object('journal',encode(journal,'hex'),'attempt',attempt,'revision',revision,'pending_money',pending_money) "
                f"FROM gmi.read_official_web_wait_accounting('{b.owner_user_id}','{self.lookup_id}','{self.worker_id}','{b.operation_id}')",
                owner=self.number,
                role=RUNTIME,
            )
        )
        assert bytes.fromhex(result["journal"]) == canonical(self.journal)
        assert result["attempt"] == self.attempt.model_dump(mode="json")
        assert result["revision"] == self.revision
        return result

    def post(self, action: str, target: OfficialWebCollectionRecord) -> str:
        query, after = self.command(action, target)
        assert (
            parse(
                self.proof.run(
                    "delayed-" + action, query, owner=self.number, role=RUNTIME
                )
            )
            == target
        )
        self.attempt, self.journal, self.revision = after, target, self.revision + 1
        self.read("independent-posted-" + action)
        return query

    def acknowledge(self) -> str:
        b = self.journal.binding
        return (
            "SELECT encode(gmi.finish_official_web_accounting_lookup("
            f"'{b.owner_user_id}','{self.lookup_id}','{self.worker_id}','matched','{'e' * 64}',"
            f"ARRAY['{b.operation_id}'::uuid]),'hex')"
        )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    sample = Sample(proof, 1)
    baseline = readback(proof, "original-unknown-fee-held")
    assert sample.read("runtime-read-original-claim")["pending_money"] is False
    credited = sample.journal.verify_credits(
        sample.verified.evidence, datetime.now(UTC)
    )
    query, _ = sample.command("credits", credited)
    for label, changed, owner in (
        ("foreign-owner", query, 2),
        ("foreign-worker", query.replace(str(sample.worker_id), identity(9999)), 1),
        ("foreign-lookup", query.replace(str(sample.lookup_id), identity(9998)), 1),
    ):
        proof.run(label, changed, owner=owner, role=RUNTIME, error="Web lookup")
    proof.run(
        "unposted-match-refused",
        sample.acknowledge(),
        owner=1,
        role=RUNTIME,
        error="Matched web usage has not been durably posted.",
    )
    assert readback(proof, "denials-preserve-source-day-shared") == baseline
    proof.run(
        "credit-rollback",
        query + ROLLBACK,
        owner=1,
        role=RUNTIME,
        error="synthetic rollback",
    )
    assert readback(proof, "rollback-preserves-unknown") == baseline
    credit_query = sample.post("credits", credited)
    proof.run("same-revision-credit-replay", credit_query, owner=1, role=RUNTIME)
    assessed = sample.journal.assess_budget(
        prepare_web_budget_assessment(
            sample.journal, sample.verified, now=datetime.now(UTC)
        ),
        datetime.now(UTC),
    )
    assessment_query, _ = sample.command("assessment", assessed)
    proof.run(
        "assessment-rollback",
        assessment_query + ROLLBACK,
        owner=1,
        role=RUNTIME,
        error="synthetic rollback",
    )
    before_assessment = readback(proof, "credits-retained-after-assessment-rollback")
    assert (
        before_assessment["control"]["held_units"] == baseline["control"]["held_units"]
    )
    proof.run(
        "cancel-original-job-without-erasing-authority",
        f"UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp(),lease_expires_at=clock_timestamp()-interval '1 second',worker_id='{identity(9997)}',fence=fence+1 WHERE owner_user_id='{sample.attempt.owner_user_id}'",
        role="postgres",
    )
    sample.post("assessment", assessed)
    final = readback(proof, "independent-accounting-after-cancel")
    assert final["control"]["held_units"] == 75
    assert final["control"]["spent_units"] == 101
    assert (
        final["control"]["assessed_units"]
        == sample.journal.binding.supplier_quote.reserve_usd_nano
    )
    assert sample.journal.actual_usd_nano is None
    proof.run(
        "stale-credit-replay-refused",
        credit_query,
        owner=1,
        role=RUNTIME,
        error="Web product revision conflict.",
    )
    proof.run("exact-assessment-replay", assessment_query, owner=1, role=RUNTIME)
    assert readback(proof, "replay-no-double-accounting") == final
    acknowledged = bytes.fromhex(
        proof.run(
            "late-owned-acknowledgement", sample.acknowledge(), owner=1, role=RUNTIME
        )
    )
    wait = OfficialWebAccountingWait.model_validate_json(acknowledged)
    assert wait.lookups[0].outcome == "matched" and wait.closed_at is None
    assert (
        bytes.fromhex(
            proof.run("exact-ack-replay", sample.acknowledge(), owner=1, role=RUNTIME)
        )
        == acknowledged
    )
    assert readback(proof, "ack-does-not-grant-model-or-success") == final
    pending = Sample(proof, 2)
    evidence = WebMoneyEvidence(
        binding_sha256=pending.journal.binding.sha256,
        evidence_sha256="9" * 64,
        actual_usd_nano=77,
        verified_at=datetime.now(UTC),
    )
    proof.run(
        "retain-existing-actual-before-delayed-posting",
        context(pending.journal)
        + replace_once(
            retain_sql(pending.journal, evidence),
            "gmi.retain_official_web_money_internal(",
            "gmi.retain_official_web_money(",
        ),
        owner=2,
        role=RUNTIME,
    )
    assert pending.read("pending-actual-is-explicit")["pending_money"] is True
    pending.post(
        "credits",
        pending.journal.verify_credits(pending.verified.evidence, datetime.now(UTC)),
    )
    pending_assessment = prepare_web_budget_assessment(
        pending.journal, pending.verified, now=datetime.now(UTC)
    )
    target = pending.journal.assess_budget(
        pending_assessment, pending_assessment.assessed_at
    )
    refused, _ = pending.command("assessment", target)
    before_refusal = readback(proof, "pending-receipt-before-refusal")
    proof.run(
        "pending-actual-cannot-be-overridden",
        refused,
        owner=2,
        role=RUNTIME,
        error="Web transition changed unrelated or immutable data.",
    )
    assert readback(proof, "pending-receipt-after-refusal") == before_refusal
    assert before_refusal["pending"] is True and pending.journal.actual_usd_nano is None
    assert before_refusal["control"]["assessed_units"] == 100
    assert before_refusal["control"]["held_units"] == 175
    return dict(
        native_checks=len(proof.calls),
        final=before_refusal,
        complete_worker=False,
        full_migration=False,
        provider_calls=0,
    )


def verify_existing(proof: Proof) -> dict[str, Any]:
    """Read the retained completed batch; never repeat its rejected write."""
    proof.check_container()
    final = readback(proof, "independent-existing-ledger-readback")
    assert len(final["records"]) == len(final["attempts"]) == len(final["days"]) == 2
    records = [
        OfficialWebCollectionRecord.model_validate_json(encoded(row))
        for row in final["records"]
    ]
    assert all(
        row.state == "finished"
        and row.actual_usd_nano is None
        and row.credits is not None
        for row in records
    )
    assert records[0].assessed_usd_nano == 100 and records[1].assessed_usd_nano == 0
    assert records[0].held_usd_nano == 0 and records[1].held_usd_nano == 100
    assert final["control"]["held_units"] == 175
    assert final["control"]["assessed_units"] == 100
    assert final["control"]["spent_units"] == 101 and final["pending"] is True
    assert final["events"] == 11
    for day in final["days"]:
        assert day["paid_attempts"] == 1 and day["successful_reports"] == 0
    receipts = json.loads(
        proof.run(
            "retained-actual-receipt-readback",
            "SELECT jsonb_agg(jsonb_build_object('owner',owner_user_id,'content',encode(content,'hex'))) FROM gmi.official_web_money_receipts",
            role="postgres",
        )
    )
    assert len(receipts) == 1 and receipts[0]["owner"] == identity(2)
    evidence = WebMoneyEvidence.model_validate_json(
        bytes.fromhex(receipts[0]["content"])
    )
    assert (
        evidence.actual_usd_nano == 77
        and evidence.binding_sha256 == records[1].binding.sha256
    )
    waits = []
    for record in records:
        b = record.binding
        content = proof.run(
            "retained-original-wait-" + str(b.owner_user_id.int),
            f"SELECT encode(gmi.read_official_web_accounting_wait_internal('{b.owner_user_id}','{b.attempt_id}'),'hex')",
        )
        waits.append(
            OfficialWebAccountingWait.model_validate_json(bytes.fromhex(content))
        )
    assert all(wait.closed_at is None and len(wait.lookups) == 1 for wait in waits)
    assert waits[0].lookups[0].outcome == "matched"
    assert waits[0].lookups[0].finished_at is not None
    assert waits[0].lookups[0].finished_at > waits[0].lookups[0].lease_expires_at
    assert waits[1].lookups[0].finished_at is None
    assert waits[1].lookups[0].lease_expires_at < datetime.now(UTC)
    for signature, definition, delimiter in (
        (lookup.FINISH_SIGNATURE, lookup.FINISH, "$web_wait_finish$"),
        (authority.REFERENCE_SIGNATURE, authority.REFERENCE, "$web_wait_reference$"),
    ):
        body = proof.run(
            "independent-definition-" + signature,
            f"SELECT encode(convert_to(prosrc,'UTF8'),'hex') FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure",
            role="postgres",
        )
        assert bytes.fromhex(body).decode() == definition.split(delimiter)[1]
    return dict(
        native_checks=len(proof.calls),
        final=final,
        readback_only=True,
        retained_previous_run=True,
        complete_worker=False,
        full_migration=False,
        provider_calls=0,
    )


def verify_existing_boundaries(proof: Proof) -> dict[str, Any]:
    """Rollback fault injection against the retained unfinished second lookup."""
    prior = verify_existing(proof)
    owner = identity(2)
    request = identity(1002)
    operation = identity(2002)
    lookup_id = identity(7002)
    worker = identity(8002)
    original = prior["final"]
    abandon = (
        "SET LOCAL ROLE gmi_auth_function_owner;"
        "UPDATE gmi.official_web_accounting_lookups SET finished_at=clock_timestamp(),outcome='abandoned' "
        f"WHERE owner_user_id='{owner}' AND lookup_id='{lookup_id}';"
    )
    acknowledgement = (
        "SET LOCAL ROLE gmi_authenticated_runtime;"
        "SELECT gmi.finish_official_web_accounting_lookup("
        f"'{owner}','{lookup_id}','{worker}','matched','{'e' * 64}',ARRAY['{operation}'::uuid])"
    )
    proof.run(
        "reaper-wins-late-ack-cannot-overwrite",
        abandon + acknowledgement,
        owner=2,
        role="postgres",
        error="Web lookup acknowledgement differs.",
    )
    proof.run(
        "closed-wait-cannot-create-another-lookup",
        abandon
        + "UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='cancelled' "
        f"WHERE owner_user_id='{owner}' AND request_id='{request}';"
        "INSERT INTO gmi.official_web_accounting_lookups(owner_user_id,request_id,ordinal,lookup_id,worker_id,claimed_at,lease_expires_at) VALUES("
        f"'{owner}','{request}',2,'{identity(9002)}','{worker}',clock_timestamp(),clock_timestamp()+interval '10 seconds')",
        owner=2,
        role="postgres",
        error="Web lookup wait unavailable.",
    )
    for table in schema.TABLES:
        proof.run(
            "runtime-cannot-mutate-" + table,
            f"UPDATE gmi.{table} SET owner_user_id=owner_user_id",
            owner=2,
            role=RUNTIME,
            error="42501",
        )
    assert readback(proof, "fault-injection-restores-exact-ledgers") == original
    final = verify_existing(proof)
    return dict(
        native_checks=len(proof.calls),
        final=final["final"],
        rollback_fault_injection=True,
        complete_worker=False,
        full_migration=False,
        provider_calls=0,
    )


def main() -> None:
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--readback-existing", action="store_true")
    selection.add_argument("--check-existing-boundaries", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new output in an existing evidence directory.")
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        if args.check_existing_boundaries:
            result = verify_existing_boundaries(proof)
        elif args.readback_existing:
            result = verify_existing(proof)
        else:
            result = verify(proof)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    failure_class=type(error).__name__,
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
    print(json.dumps({key: value for key, value in result.items() if key != "final"}))


if __name__ == "__main__":
    main()

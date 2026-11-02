"""Networkless credit posting through restricted original-dispatch facades.

Actual journal/day/money SQL and job lease constraints; synthetic parent,
password authority and supplier logs. No hosted accounting or live request.
"""

# Fixed, inspectable synthetic SQL follows the existing bounded proof owner.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier
from time import sleep
from typing import Any

from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import ROLLBACK, parse
from official_web_completion_postgresql import context, install, seed_job
from official_web_money_recovery_postgresql import readback
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.official_web_reconciliation import (
    verify_official_web_credit_log,
)
from game_market_intel.sources.official_web_request import WEB_SEARCH_BYTES
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.automatic_collection import canonical


def verify(proof: Proof, credits: float) -> dict[str, Any]:
    install(proof)
    cases: list[dict[str, Any]] = []
    # Each candidate has its own finite-budget database. Combining retained
    # unknown USD cases would correctly exhaust the inherited shared cap.
    for number in (1,):
        attempt, journal = seed(proof, number)
        seed_job(proof, journal)
        bound = context(journal)
        revision = 1
        for action in ("register", "dispatch", "observe", "fail"):
            if action == "dispatch":
                target = journal.dispatch(datetime.now(UTC))
            elif action == "observe":
                raw = json.dumps(
                    {"request_id": f"synthetic-call-{number}", "usage": {"credits": 1}}
                ).encode()
                target = journal.observe(
                    WebResponseObservation(
                        status_code=200,
                        received_bytes=len(raw),
                        body_complete=True,
                        elapsed_ms=2,
                        receipt=observe_web_response(raw, WEB_SEARCH_BYTES),
                    ),
                    datetime.now(UTC),
                )
            elif action == "fail":
                target = journal.fail("web_response_invalid", datetime.now(UTC))
            else:
                target = journal
            query, after = statement(attempt, revision, target, action)
            assert (
                parse(proof.run(f"{number}-{action}", bound + query, owner=number))
                == target
            )
            attempt, journal, revision = after, target, revision + 1

        assert journal.dispatched_at is not None and journal.observation is not None
        raw_log = json.dumps(
            {
                "request_id": f"separate-log-{number}",
                "count": 1,
                "logs": [
                    {
                        "request_id": f"synthetic-call-{number}",
                        "endpoint": "search",
                        "depth": "basic",
                        "timestamp": journal.dispatched_at.isoformat(),
                        "credits": credits,
                        "api_key": "MASKED_SYNTHETIC",
                    }
                ],
            }
        ).encode()
        verification = verify_official_web_credit_log(
            journal,
            raw_log,
            authenticated_account_sha256=journal.binding.supplier_quote.account_sha256,
            retrieved_at=datetime.now(UTC),
        )
        saved = journal.verify_credits(verification.evidence, datetime.now(UTC))
        posting, after = statement(attempt, revision, saved, "credits")
        posting = posting.replace(
            "gmi.official_web_product_command_internal(",
            "gmi.complete_official_web_credits(",
            1,
        ).replace(f",{journal.revision},'credits',", f",{journal.revision},", 1)
        assert "'credits'" not in posting
        b = journal.binding
        read = (
            "SELECT jsonb_build_object('journal',encode(journal,'hex'),'attempt',attempt,'revision',revision) "
            f"FROM gmi.read_official_web_credits('{b.owner_user_id}','{b.operation_id}','{b.sha256}')"
        )
        before = readback(proof, f"{number}-before-posting")
        probe = json.loads(
            proof.run(
                f"{number}-original-read",
                bound + read,
                owner=number,
                role="gmi_authenticated_runtime",
            )
        )
        assert parse(probe["journal"]) == journal and probe[
            "attempt"
        ] == attempt.model_dump(mode="json")
        assert probe["revision"] == revision

        for name, prefix, owner, error in (
            ("foreign-owner", bound, 19, "Web completion authority unavailable."),
            (
                "foreign-fence",
                bound + "SET LOCAL app.product_job_fence='99';",
                number,
                "Web completion proof differs",
            ),
        ):
            proof.run(
                f"{number}-{name}-read",
                prefix + read,
                owner=owner,
                role="gmi_authenticated_runtime",
                error=error,
            )
            proof.run(
                f"{number}-{name}-write",
                prefix + posting,
                owner=owner,
                role="gmi_authenticated_runtime",
                error=error,
            )
        proof.run(
            f"{number}-atomic-rollback",
            bound + posting + ROLLBACK,
            owner=number,
            role="gmi_authenticated_runtime",
            error="synthetic rollback",
        )
        assert readback(proof, f"{number}-refusal-no-mutation") == before

        proof.run(
            f"{number}-takeover-expiry-cancel",
            f"UPDATE gmi.product_jobs SET worker_id='{identity(99)}',fence=2,"
            "lease_expires_at=clock_timestamp()-interval '1 second',"
            "cancellation_requested_at=clock_timestamp(),session_deadline=clock_timestamp()-interval '1 second' "
            f"WHERE owner_user_id='{b.owner_user_id}'",
            role="postgres",
        )
        late = bound + "SET LOCAL app.synthetic_revoked='true';"
        barrier = Barrier(2)

        def submit() -> str:
            barrier.wait(timeout=10)
            return proof.run(
                f"{number}-concurrent-identical-post",
                late + posting,
                owner=number,
                role="gmi_authenticated_runtime",
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(submit) for _ in range(2)]
            assert all(parse(future.result(timeout=30)) == saved for future in results)
        posted = readback(proof, f"{number}-posted")
        assert (
            posted["control"] == before["control"]
            and posted["owners"] == before["owners"]
        )
        assert (
            posted["days"] == before["days"]
            and posted["receipts"] == before["receipts"]
        )
        assert (
            posted["events"] == before["events"] + 1
            and posted["product_events"] == before["product_events"] + 1
        )
        assert (
            saved.money is None
            and saved.held_usd_nano == 100
            and saved.held_credits == 0
        )
        assert saved.failure == journal.failure and saved.snapshot == journal.snapshot
        assert not after.successful_report and after.spent_units == attempt.spent_units
        assert (
            parse(
                proof.run(
                    f"{number}-replay-no-new-credit",
                    late + posting,
                    owner=number,
                    role="gmi_authenticated_runtime",
                )
            )
            == saved
        )
        assert readback(proof, f"{number}-replay-preserves-audit") == posted

        proof.run(
            f"{number}-close-original-job",
            f"UPDATE gmi.product_jobs SET state='cancelled',closed_at=clock_timestamp(),worker_id=NULL,"
            "claimed_at=NULL,lease_expires_at=NULL,credential_digest=NULL,command_content=NULL,quote_content=NULL "
            f"WHERE owner_user_id='{b.owner_user_id}'",
            role="postgres",
        )
        actual = json.loads(
            proof.run(
                f"{number}-independent-closed-read",
                late + read,
                owner=number,
                role="gmi_authenticated_runtime",
            )
        )
        assert parse(actual["journal"]) == saved and actual[
            "attempt"
        ] == after.model_dump(mode="json")
        assert actual["revision"] == revision + 1
        assert canonical(saved).hex() == actual["journal"]
        cases.append(
            {
                "owner": number,
                "actual_credits": str(verification.evidence.charged_credits),
                "revision": actual["revision"],
            }
        )

    final = readback(proof, "final-credits-and-independent-money")
    assert sum(day["successful_reports"] for day in final["days"]) == 0
    assert sum(day["paid_attempts"] for day in final["days"]) == 1
    assert sum(day["spent_units"] for day in final["days"]) == 0
    return {
        "cases": cases,
        "accounting": final,
        "scope": "real journal/day/money SQL; synthetic supplier logs, parent and password authority",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--credits", choices=("0", "0.5", "3"), required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        result = verify(proof, float(args.credits))
        restart = proof.docker("restart", args.container)
        assert restart.returncode == 0, restart.stderr
        for _ in range(20):
            ready = proof.docker("exec", args.container, "pg_isready", "-U", "postgres")
            if ready.returncode == 0:
                break
            sleep(0.2)
        assert ready.returncode == 0, ready.stderr
        proof.check_container()
        assert readback(proof, "after-database-restart") == result["accounting"]
        result["restart_readback_equal"] = True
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

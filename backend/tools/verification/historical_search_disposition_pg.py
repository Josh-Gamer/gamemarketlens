"""Isolated finance disposition over real source, daily and shared ledgers."""

# Fixed synthetic SQL with no secrets, provider calls or production identifiers.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Barrier

from administration_web_quote_pg import ACTOR, invoke
from closed_web_log_recovery_pg import close_attempt, install_management
from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_budget_postgresql import new_journal, readback
from official_web_collection_postgresql import byte_sql, parse
from official_web_completion_postgresql import context, seed_job
from official_web_money_recovery_postgresql import retain_sql
from official_web_product_postgresql import seed, statement
from official_web_wait_completion_postgresql import install

from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.sources.official_web_request import WEB_SEARCH_BYTES
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql import administration_web_log_recovery as logs
from game_market_intel.storage.postgresql import (
    administration_web_money_schema as money,
)
from game_market_intel.storage.postgresql import (
    historical_search_disposition as history,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as collection,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_values as values,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical


def digest(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def exercise(proof: Proof, *, concurrent_dispatch: bool) -> None:
    proof.check_container()
    install(proof)
    amount = 8_000_000
    proof.run(
        "synthetic-quote-and-finite-risk-limit",
        "UPDATE gmi.research_cost_control SET limit_units=20000000;"
        "UPDATE gmi.model_risk_control SET max_held_units=10000000;"
        f"UPDATE gmi.research_cost_owners SET limit_units=20000000 WHERE owner_user_id='{identity(1)}'",
        role="postgres",
    )
    original = new_journal(1).model_dump()
    original["binding"]["supplier_quote"]["reserve_usd_nano"] = amount
    attempt, journal = seed(proof, 1, new_journal(1).model_validate(original))
    b = journal.binding
    seed_job(proof, journal)
    stamp = b.created_at
    raw = b'{"request_id":null,"usage":"malformed","results":[]}'
    observation = WebResponseObservation(
        status_code=200,
        body_complete=True,
        received_bytes=len(raw),
        elapsed_ms=1,
        receipt=observe_web_response(raw, WEB_SEARCH_BYTES),
    )
    for revision, action in enumerate(("register", "dispatch", "observe", "fail"), 1):
        at = stamp + timedelta(seconds=revision)
        if action == "dispatch":
            journal = journal.dispatch(at)
        elif action == "observe":
            journal = journal.observe(observation, at)
        elif action == "fail":
            journal = journal.fail("web_response_invalid", at)
        sql, attempt = statement(attempt, revision, journal, action)
        assert parse(proof.run(action, context(journal) + sql, owner=1)) == journal
    if concurrent_dispatch:
        other_value = new_journal(2).model_dump()
        other_value["binding"]["created_at"] = stamp
        other_value["updated_at"] = stamp
        other_attempt, other = seed(proof, 2, journal.model_validate(other_value))
        seed_job(proof, other)
        for revision, action in enumerate(("register", "dispatch"), 1):
            if action == "dispatch":
                other = other.dispatch(stamp + timedelta(seconds=3))
            query, other_attempt = statement(other_attempt, revision, other, action)
            assert parse(proof.run(action, context(other) + query, owner=2)) == other
    install_management(proof)
    candidate = "candidate-synthetic-search"
    envelope = "c" * 64
    row = dict(
        version=history.VERSION,
        endpoint="search",
        depth="basic",
        account_sha256=b.supplier_quote.account_sha256,
        binding_sha256=b.sha256,
        candidate_supplier_request_id=candidate,
        candidate_credits="1.0",
        lookup_request_id="synthetic-logs-envelope",
        logged_at=(stamp + timedelta(seconds=3)).isoformat(),
        query_sha256=digest("Synthetic Game official updates developer announcements"),
        source_response_sha256=sha256(raw).hexdigest(),
        envelope_sha256=envelope,
        original_request_id_missing=True,
        actual_usd_nano=None,
        operation_id=str(b.operation_id),
        attempt_id=str(b.attempt_id),
        original_day=attempt.window.day.isoformat(),
        authorized_usd_nano=amount,
    )
    receipt_hash = digest(encoded(row))
    row_hash = digest(b.supplier_quote.account_sha256 + "/" + candidate)
    for signature, transform in (
        (values.VALIDATE_SIGNATURE, history.validate),
        (collection.COMMAND_SIGNATURE, history.command),
        (logs.RETAIN_SIGNATURE, history.retain),
        (logs.POST_SIGNATURE, history.assess),
    ):
        definition = proof.run(
            "read-predecessor",
            f"SELECT pg_get_functiondef('gmi.{signature}'::regprocedure)",
            role="postgres",
        )
        # This disposable database contains only synthetic bindings. Substitute the
        # two matching fixture commitments after building the actual shipped SQL.
        definition = (
            transform(definition)
            .replace(history.PROOF_DIGEST, receipt_hash)
            .replace(history.SUPPLIER_ROW_DIGEST, row_hash)
        )
        proof.run("install-on-synthetic-commitments", definition, role="postgres")
    now = datetime.now(UTC).isoformat()

    def deposit(payload):
        return (
            "SET LOCAL SESSION AUTHORIZATION web_evidence_verifier;"
            f"SELECT gmi.retain_verified_web_log('{identity(7101)}','{b.operation_id}',"
            f"convert_from({byte_sql(encoded(payload).encode())},'UTF8')::jsonb,'{envelope}','{now}')"
        )

    def post(n=7102):
        return f"SELECT gmi.assess_administration_web_log('{ACTOR}','{identity(n)}','{b.operation_id}')"

    proof.run(
        "altered-candidate-is-refused",
        deposit(dict(row, candidate_supplier_request_id="adjacent-search")),
        role="postgres",
        error="differs from approval",
    )
    before = readback(proof, "before-enrollment")
    if concurrent_dispatch:
        proof.run(
            "same-key-overlapping-search-denied",
            deposit(row),
            role="postgres",
            error="Historical search attribution is unavailable",
        )
        assert readback(proof, "both-dispatches-and-holds-preserved") == before
        return
    assert (
        proof.run("deposit-one-authorized-case", deposit(row), role="postgres")
        == receipt_hash
    )
    assert proof.run("repeat-deposit", deposit(row), role="postgres") == receipt_hash
    assert readback(proof, "enrollment-does-not-release") == before
    invoke(
        proof, "open-job", post(), error="Closed source reservation cannot be assessed"
    )
    close_attempt(proof, attempt)
    before = readback(proof, "closed-before")
    invoke(proof, "wrong-actor", post(), actor=1, error="42501")
    invoke(proof, "stale-session", post(), digest="79" * 32, error="42501")
    assert readback(proof, "denied-without-mutation") == before
    invoke(
        proof,
        "atomic-rollback-after-post",
        post() + "; DO $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$",
        error="synthetic rollback",
    )
    assert readback(proof, "aborted-post-preserves-all-balances") == before
    gate = Barrier(parties=2)

    def post_concurrently(n):
        gate.wait(timeout=5)
        return json.loads(invoke(proof, "concurrent-financial-review", post(n)))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(post_concurrently, (7102, 7103))
    assert first == second and first["assessed_units"] == amount
    assert (
        first["actual_units"] is None and first["original_request_id_missing"] is True
    )
    after = readback(proof, "independent-source-owner-global-and-product-day")
    for prior, new in (
        (before["control"], after["control"]),
        (before["owners"][0], after["owners"][0]),
        (before["days"][0], after["days"][0]),
    ):
        assert new["held_units"] == prior["held_units"] - amount
        assert new["assessed_units"] == prior.get("assessed_units", 0) + amount
        assert new["spent_units"] == prior["spent_units"]
    saved = after["records"][0]
    assert saved["observation"] == before["records"][0]["observation"]
    assert saved["credits"] is None and saved["money"] is None
    assert saved["budget_assessment"]["version"] == history.VERSION
    assert after["attempts"][0]["result"] == before["attempts"][0]["result"]
    assert (
        after["days"][0]["successful_reports"]
        == before["days"][0]["successful_reports"]
    )
    assert after["events"] == before["events"] + 1
    assert json.loads(invoke(proof, "later-replay", post(7104))) == first
    assert readback(proof, "replay-preserved-every-balance") == after
    assert (
        proof.run(
            "exactly-one-post",
            "SELECT count(*) FROM gmi.administration_web_log_postings",
            role="postgres",
        )
        == "1"
    )

    proof.run(
        "install-existing-late-invoice-management",
        money.DDL
        + "".join(money.FUNCTIONS)
        + ";".join(money.security_statements())
        + ";",
        role="postgres",
    )
    invoice = WebMoneyEvidence(
        binding_sha256=b.sha256,
        evidence_sha256="a" * 64,
        actual_usd_nano=3_000_000,
        verified_at=datetime.now(UTC),
    )
    proof.run("retain-attributable-invoice", retain_sql(journal, invoice), owner=1)
    request = identity(7105)
    actual = f"SELECT gmi.recover_administration_web_money('{ACTOR}','{request}','{b.owner_user_id}','{b.operation_id}','{sha256(canonical(invoice)).hexdigest()}')"
    receipt = invoke(proof, "post-invoice", actual)
    assert invoke(proof, "same-invoice-replay", actual) == receipt
    final = readback(proof, "independent-after-same-invoice-twice")
    assert final["events"] == after["events"] + 1
    for prior, new in (
        (after["control"], final["control"]),
        (after["owners"][0], final["owners"][0]),
        (after["days"][0], final["days"][0]),
    ):
        assert prior["held_units"] == new["held_units"]
        assert new.get("assessed_units", 0) == prior["assessed_units"] - amount
        assert new["spent_units"] == prior["spent_units"] + invoice.actual_usd_nano


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--concurrent-dispatch", action="store_true")
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new evidence path.")
    proof = Proof(args.container, args.output)
    exercise(proof, concurrent_dispatch=args.concurrent_dispatch)
    args.output.write_text(
        json.dumps({"status": "passed", "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()

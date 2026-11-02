"""Native combined product/supplier admission and one-send acknowledgement.

Synthetic parent/session fixtures only. No HTTP, production or complete worker
acceptance. Reuses the existing private product/day and supplier-credit guards.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from typing import Any

from gamalytic_allowance_postgresql import Proof
from official_web_allowance_postgresql import candidate, configured
from official_web_collection_postgresql import parse
from official_web_product_postgresql import install, readback, seed, statement

from game_market_intel.research_reports.official_web_accounting import WebCreditEvidence
from game_market_intel.research_reports.official_web_allowance import (
    WebAllowancePolicy,
    allowance_usage,
)
from game_market_intel.storage.postgresql import official_web_allowance_schema as credit
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as journal,
)
from game_market_intel.storage.postgresql import official_web_money as money
from game_market_intel.storage.postgresql import official_web_product as product

# Only fixed synthetic SQL; no caller-selected identifiers or production access.
# ruff: noqa: E501


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    bodies = (
        *credit.FUNCTIONS,
        (journal.REGISTER_SIGNATURE, credit.register(money.REGISTER)),
        (journal.COMMAND_SIGNATURE, credit.command(money.COMMAND)),
    )
    proof.run(
        "join-existing-product-and-credit-guards",
        credit.DDL
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in bodies
        )
        + ";".join(credit.security_statements())
        + ";"
        + credit.TRIGGER
        + "UPDATE gmi.model_risk_control SET max_held_units=1000;",
        role="postgres",
    )
    now = datetime.now(UTC)
    policy = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="4" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(2),
        request_limit=2,
    )
    configured(proof, policy)
    values = [seed(proof, number, candidate(policy, number)) for number in (1, 2, 3)]
    registrations = [statement(attempt, 1, row, "register") for attempt, row in values]
    for index in (0, 1):
        assert (
            parse(
                proof.run(
                    "register-owned-source", registrations[index][0], owner=index + 1
                )
            )
            == values[index][1]
        )
    before = readback(proof, "before-overflow")
    proof.run(
        "third-account-supplier-cap-refused",
        registrations[2][0],
        owner=3,
        error="Web supplier allocation exhausted or needs review.",
    )
    assert readback(proof, "refusal-preserves-day-and-money") == before

    sent = [values[index][1].dispatch(datetime.now(UTC)) for index in (0, 1)]
    commands = [
        statement(registrations[index][1], 2, sent[index], "dispatch")
        for index in (0, 1)
    ]
    barrier = Barrier(3)

    def dispatch(index: int) -> tuple[int, str]:
        barrier.wait(timeout=5)
        return index, proof.run(
            "combined-dispatch-race",
            commands[index][0],
            owner=index + 1,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(dispatch, (0, 0, 1)))
    acknowledged = [(index, parse(raw)) for index, raw in outcomes if raw]
    assert sorted(index for index, _ in acknowledged) == [0, 1]
    assert all(row == sent[index] for index, row in acknowledged)
    refusals = [
        call
        for call in proof.calls
        if call["case"] == "combined-dispatch-race" and call["exit_code"]
    ]
    assert len(refusals) == 1
    assert "Web dispatch was already acknowledged." in refusals[0]["stderr"]
    after_dispatch = readback(proof, "two-requests-one-send-each")
    days = after_dispatch["product"]["days"]
    assert [day["paid_attempts"] for day in days] == [1, 1, 0]
    assert [day["successful_reports"] for day in days] == [0, 0, 0]
    for field in ("control", "owners"):
        assert after_dispatch["money"][field] == before["money"][field]

    charged = [
        row.verify_credits(
            WebCreditEvidence(
                binding_sha256=row.binding.sha256,
                evidence_sha256="b" * 64,
                charged_credits=Decimal("0.5"),
                verified_at=datetime.now(UTC),
            ),
            datetime.now(UTC),
        )
        for row in sent
    ]
    credit_commands = [
        statement(commands[index][1], 3, charged[index], "credits") for index in (0, 1)
    ]
    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(
            pool.map(
                lambda index: proof.run(
                    "concurrent-credit-acknowledgement",
                    credit_commands[index][0],
                    owner=index + 1,
                ),
                (0, 1),
            )
        )
    assert [parse(raw) for raw in receipts] == charged
    before_replay = readback(proof, "credits-do-not-settle-money")
    assert (
        parse(proof.run("exact-credit-replay", credit_commands[0][0], owner=1))
        == charged[0]
    )
    assert readback(proof, "replay-does-not-change-counters") == before_replay
    usage = allowance_usage(policy, charged, now=datetime.now(UTC))
    assert usage.requests == 2 and usage.spent_credits == Decimal(1)
    assert usage.held_credits == 0
    assert all(row.money is None for row in charged)
    proof.run(
        "request-cap-still-applies-with-spare-credits",
        registrations[2][0],
        owner=3,
        error="Web supplier allocation exhausted or needs review.",
    )
    definitions = {}
    for signature, body in (*bodies, (product.COMMAND_SIGNATURE, product.COMMAND)):
        actual = proof.run(
            "independent-function-readback",
            f"SELECT pg_get_functiondef('gmi.{signature}'::regprocedure)",
            role="postgres",
        )
        # Function catalog formatting differs; compare the exact stored body.
        separator = body.split(" AS $", 1)[1].split("$", 1)[0]
        expected = body.split(f"${separator}$", 2)[1]
        assert expected in actual
        definitions[signature] = actual
    return {
        "readback": before_replay,
        "supplier_usage": {
            "requests": usage.requests,
            "spent_credits": str(usage.spent_credits),
            "held_credits": str(usage.held_credits),
            "exceeded_quote": usage.exceeded_quote,
        },
        "dispatch_acknowledgements": 2,
        "duplicate_refusals": 1,
        "actual_http_calls": 0,
        "definitions": definitions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        result = verify(proof)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "detail": str(error),
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {
                "status": "passed",
                "calls": proof.calls,
                "result": result,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

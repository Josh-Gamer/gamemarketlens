"""SC48 rolling credits against real journal/money SQL; synthetic parents only.

Historical timestamps exercise aging, never renew production grants or run IO.
The full restricted catalog/consumer migration has its own independent verifier.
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

from gamalytic_allowance_postgresql import Proof, identity
from official_web_allowance_postgresql import change, install
from official_web_collection_postgresql import (
    byte_sql,
    command_sql,
    initial,
    parse,
    register_sql,
)
from official_web_money_postgresql import totals

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
)
from game_market_intel.research_reports.official_web_allowance import (
    ContinuingWebAllowancePolicy,
    allowance_usage,
)
from game_market_intel.storage.postgresql import continuing_web_allowance_schema as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    proof.run(
        "install-exact-sc48-allowance-bodies",
        "".join(
            after.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _signature, _before, after in sql.FUNCTIONS
        ),
        role="postgres",
    )
    stamp = datetime.now(UTC)

    def policy(account: str, **changes: object) -> ContinuingWebAllowancePolicy:
        result = ContinuingWebAllowancePolicy.model_validate(
            dict(
                revision=1,
                enabled=True,
                account_sha256=account * 64,
                authority_sha256="e" * 64,
                starts_at=stamp - timedelta(days=365),
                verified_at=stamp - timedelta(days=365),
                allocated_credits=Decimal(1),
                request_limit=1,
            )
            | changes
        )
        received = proof.run(
            "configure-continuing-" + account,
            f"SET LOCAL app.operator_user_id='{identity(20)}';"
            "SELECT gmi.configure_official_web_allowance_internal("
            f"'{identity(20)}',{result.revision - 1},{byte_sql(canonical(result))})",
        )
        assert received == result.sha256
        return result

    def candidate(
        selected: ContinuingWebAllowancePolicy, number: int, *, old: bool = False
    ) -> OfficialWebCollectionRecord:
        raw = initial(number).model_dump(mode="json")
        raw["binding"]["supplier_quote"].update(
            allowance_sha256=selected.sha256, account_sha256=selected.account_sha256
        )
        if old:
            then = (stamp - timedelta(days=2)).isoformat()
            raw["binding"]["created_at"] = then
            raw["updated_at"] = then
        return OfficialWebCollectionRecord.model_validate_json(json.dumps(raw))

    def reserve(item: OfficialWebCollectionRecord) -> OfficialWebCollectionRecord:
        result = parse(
            proof.run(
                "reserve", register_sql(item), owner=item.binding.owner_user_id.int
            )
        )
        assert result == item
        return result

    def denied(item: OfficialWebCollectionRecord, reason: str) -> None:
        before = totals(proof, reason + "-before")
        proof.run(
            reason,
            register_sql(item),
            owner=item.binding.owner_user_id.int,
            error="P0001",
        )
        assert totals(proof, reason + "-after") == before

    def credit(
        item: OfficialWebCollectionRecord, when: datetime, amount: str = "1"
    ) -> OfficialWebCollectionRecord:
        return change(
            proof,
            item,
            "credits",
            item.verify_credits(
                WebCreditEvidence(
                    binding_sha256=item.binding.sha256,
                    evidence_sha256="a" * 64,
                    charged_credits=Decimal(amount),
                    verified_at=when,
                ),
                when,
            ),
        )

    old_time = stamp - timedelta(days=2)
    first_policy = policy("a")
    first = reserve(candidate(first_policy, 1, old=True))
    first = change(proof, first, "dispatch", first.dispatch(old_time))
    first = change(proof, first, "fail", first.fail("web_timeout", old_time))
    first = credit(first, old_time)
    first_bytes = canonical(first)
    aged = allowance_usage(first_policy, (first,), now=datetime.now(UTC))
    assert aged.requests == 0 and aged.spent_credits == 0
    assert first.actual_usd_nano is None and first.held_usd_nano == 100
    second = reserve(candidate(first_policy, 2))
    second = change(
        proof,
        second,
        "release",
        second.release("cancelled_before_dispatch", datetime.now(UTC)),
    )
    assert canonical(first) == first_bytes

    pending_policy = policy("b")
    pending = reserve(candidate(pending_policy, 3, old=True))
    pending = change(proof, pending, "dispatch", pending.dispatch(old_time))
    pending = credit(pending, old_time)
    denied(candidate(pending_policy, 4), "old-known-inflight-still-counts")
    pending = change(
        proof, pending, "fail", pending.fail("web_timeout", datetime.now(UTC))
    )
    denied(candidate(pending_policy, 4), "recent-completion-prevents-aging")

    unknown_policy = policy("c")
    unknown = reserve(candidate(unknown_policy, 5, old=True))
    unknown = change(proof, unknown, "dispatch", unknown.dispatch(old_time))
    unknown = change(proof, unknown, "fail", unknown.fail("web_timeout", old_time))
    denied(candidate(unknown_policy, 6), "old-unknown-credits-still-held")
    unknown = credit(unknown, datetime.now(UTC))
    denied(candidate(unknown_policy, 6), "late-credit-verification-prevents-aging")
    assert unknown.actual_usd_nano is None and unknown.held_usd_nano == 100

    over_policy = policy("d")
    over = reserve(candidate(over_policy, 7, old=True))
    over = change(proof, over, "dispatch", over.dispatch(old_time))
    over = change(proof, over, "fail", over.fail("web_timeout", old_time))
    over = credit(over, old_time, "1.25")
    denied(candidate(over_policy, 8), "historical-overquote-blocks-after-aging")
    assert allowance_usage(over_policy, (over,), now=datetime.now(UTC)).exceeded_quote

    race_policy = policy("f", request_limit=3)
    calls = (candidate(race_policy, 9), candidate(race_policy, 10))
    barrier = Barrier(2)

    def compete(item: OfficialWebCollectionRecord) -> str:
        barrier.wait(timeout=10)
        return proof.run(
            "race-last-credit",
            register_sql(item),
            owner=item.binding.owner_user_id.int,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = [parse(result) for result in pool.map(compete, calls) if result]
    assert len(winners) == 1
    winner = winners[0]
    before = totals(proof, "race-winner-readback")
    assert reserve(winner) == winner
    assert totals(proof, "race-replay-readback") == before
    disabled = policy("f", revision=2, enabled=False, request_limit=3)
    proof.run(
        "revoked-before-dispatch",
        command_sql(winner, "dispatch", winner.dispatch(datetime.now(UTC))),
        owner=winner.binding.owner_user_id.int,
        error="P0001",
    )
    winner = change(
        proof,
        winner,
        "release",
        winner.release("cancelled_before_dispatch", datetime.now(UTC)),
    )
    end = totals(proof, "final-independent-credit-and-dollar-readback")
    records = tuple(parse(value) for value in end["records"])
    assert len(records) == 6 and first in records and pending in records
    assert unknown in records and over in records and winner in records
    assert end["control"]["held_units"] == 475
    assert end["control"]["spent_units"] == 101
    assert allowance_usage(disabled, records, now=datetime.now(UTC)).requests == 0
    return {
        "status": "passed",
        "terminal_known_ages": True,
        "unfinished_and_unknown_do_not_age": True,
        "latest_completion_or_verification_counts": True,
        "historical_overquote_preserved": True,
        "last_credit_race_winners": 1,
        "revocation_before_dispatch": True,
        "usd_unknown_holds": 400,
        "usd_falsely_settled": 0,
        "limitations": (
            "Synthetic parent keys and historical timestamps; "
            "no full worker or supplier call."
        ),
        "calls": proof.calls,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "calls"}))


if __name__ == "__main__":
    main()

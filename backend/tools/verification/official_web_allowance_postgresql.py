"""Native shared-credit race and recovery checks; synthetic parents only.

Uses the real web journal and money constraints. No live supplier, authenticated
runtime API, complete product worker, migration or production acceptance.
"""

from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from typing import Any

from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import (
    byte_sql,
    command_sql,
    initial,
    parse,
    register_sql,
)
from official_web_money_postgresql import install as install_money
from official_web_money_postgresql import totals

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_allowance import (
    WebAllowancePolicy,
    allowance_usage,
)
from game_market_intel.storage.postgresql import official_web_allowance_schema as sql
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as journal,
)
from game_market_intel.storage.postgresql import official_web_money as money
from game_market_intel.storage.postgresql.automatic_collection import canonical

# Fixed synthetic fixture SQL, not an operator console.
# ruff: noqa: E501


def install(proof: Proof) -> tuple[tuple[str, str], ...]:
    install_money(proof)
    bodies = (
        *sql.FUNCTIONS,
        (journal.REGISTER_SIGNATURE, sql.register(money.REGISTER)),
        (journal.COMMAND_SIGNATURE, sql.command(money.COMMAND)),
    )
    proof.run(
        "install-private-credit-boundary",
        sql.DDL
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in bodies
        )
        + ";".join(sql.security_statements())
        + ";"
        + sql.TRIGGER
        + "UPDATE gmi.model_risk_control SET max_held_units=1000;",
        role="postgres",
    )
    return bodies


def configured(proof: Proof, policy: WebAllowancePolicy) -> None:
    result = proof.run(
        "configure-" + str(policy.revision),
        f"SET LOCAL app.operator_user_id='{identity(20)}';"
        f"SELECT gmi.configure_official_web_allowance_internal('{identity(20)}',"
        f"{policy.revision - 1},{byte_sql(canonical(policy))})",
    )
    assert result == policy.sha256


def candidate(policy: WebAllowancePolicy, number: int) -> OfficialWebCollectionRecord:
    raw = initial(number).model_dump(mode="json")
    raw["binding"]["supplier_quote"]["allowance_sha256"] = policy.sha256
    raw["binding"]["supplier_quote"]["account_sha256"] = policy.account_sha256
    return OfficialWebCollectionRecord.model_validate_json(json.dumps(raw))


def change(
    proof: Proof,
    item: OfficialWebCollectionRecord,
    action: str,
    after: OfficialWebCollectionRecord,
) -> OfficialWebCollectionRecord:
    received = parse(
        proof.run(
            action,
            command_sql(item, action, after),
            owner=item.binding.owner_user_id.int,
        )
    )
    assert received == after
    return received


def verify(proof: Proof) -> dict[str, Any]:
    bodies = install(proof)
    now = datetime.now(UTC)
    policy = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="4" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(1),
        request_limit=3,
    )
    configured(proof, policy)
    configured(proof, policy)
    before = totals(proof, "before-race")
    race = (candidate(policy, 1), candidate(policy, 2))
    barrier = Barrier(2)

    def register(item: OfficialWebCollectionRecord) -> str:
        barrier.wait(timeout=10)
        return proof.run(
            "credit-race",
            register_sql(item),
            owner=item.binding.owner_user_id.int,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = tuple(pool.map(register, race))
    winners = tuple(parse(raw) for raw in results if raw)
    assert len(winners) == 1
    winner = winners[0]
    loser = next(
        row for row in race if row.binding.owner_user_id != winner.binding.owner_user_id
    )
    after = totals(proof, "after-race")
    assert (
        len(after["records"]) == 1
        and after["control"]["held_units"] == before["control"]["held_units"] + 100
    )
    assert (
        parse(
            proof.run(
                "reservation-replay",
                register_sql(winner),
                owner=winner.binding.owner_user_id.int,
            )
        )
        == winner
    )
    assert totals(proof, "replay-conservation") == after
    sent = winner.dispatch(datetime.now(UTC))
    winner = change(proof, winner, "dispatch", sent)
    proof.run(
        "duplicate-dispatch-refused",
        command_sql(
            race[0] if race[0].binding == winner.binding else race[1], "dispatch", sent
        ),
        owner=winner.binding.owner_user_id.int,
        error="P0001",
    )
    failed = winner.fail("web_timeout", datetime.now(UTC))
    winner = change(proof, winner, "fail", failed)
    paid = winner.verify_money(
        WebMoneyEvidence(
            binding_sha256=winner.binding.sha256,
            evidence_sha256="a" * 64,
            actual_usd_nano=75,
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    winner = change(proof, winner, "money", paid)
    proof.run(
        "settled-money-does-not-free-unknown-credits",
        register_sql(loser),
        owner=loser.binding.owner_user_id.int,
        error="P0001",
    )
    charged = winner.verify_credits(
        WebCreditEvidence(
            binding_sha256=winner.binding.sha256,
            evidence_sha256="b" * 64,
            charged_credits=Decimal("0.25"),
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    winner = change(proof, winner, "credits", charged)
    proof.run(
        "fractional-spend-still-bounds-next-call",
        register_sql(loser),
        owner=loser.binding.owner_user_id.int,
        error="P0001",
    )

    def revise(**changes: object) -> WebAllowancePolicy:
        nonlocal policy
        policy = WebAllowancePolicy.model_validate(
            policy.model_dump() | {"revision": policy.revision + 1} | changes
        )
        configured(proof, policy)
        return policy

    revise(allocated_credits=Decimal(2), request_limit=1)
    current = candidate(policy, loser.binding.owner_user_id.int)
    proof.run(
        "request-limit-independent-of-credit",
        register_sql(current),
        owner=current.binding.owner_user_id.int,
        error="P0001",
    )
    revise(request_limit=3)
    proof.run(
        "old-quote-cannot-use-new-allowance",
        register_sql(loser),
        owner=loser.binding.owner_user_id.int,
        error="P0001",
    )
    current = candidate(policy, loser.binding.owner_user_id.int)
    assert (
        parse(
            proof.run(
                "new-revision-keeps-prior-spend",
                register_sql(current),
                owner=current.binding.owner_user_id.int,
            )
        )
        == current
    )
    revise(enabled=False)
    proof.run(
        "disabled-before-dispatch",
        command_sql(current, "dispatch", current.dispatch(datetime.now(UTC))),
        owner=current.binding.owner_user_id.int,
        error="P0001",
    )
    current = change(
        proof,
        current,
        "release",
        current.release("cancelled_before_dispatch", datetime.now(UTC)),
    )
    retained = totals(proof, "disabled-release-readback")
    assert len(retained["records"]) == 2 and current.state == "released"
    revise(enabled=True, allocated_credits=Decimal(3))
    third = candidate(policy, 3)
    third = parse(proof.run("third-reserve", register_sql(third), owner=3))
    third = change(proof, third, "dispatch", third.dispatch(datetime.now(UTC)))
    third = change(
        proof,
        third,
        "credits",
        third.verify_credits(
            WebCreditEvidence(
                binding_sha256=third.binding.sha256,
                evidence_sha256="c" * 64,
                charged_credits=Decimal("1.25"),
                verified_at=datetime.now(UTC),
            ),
            datetime.now(UTC),
        ),
    )
    revise(allocated_credits=Decimal(10))
    fourth = candidate(policy, 4)
    proof.run(
        "credit-overage-needs-review", register_sql(fourth), owner=4, error="P0001"
    )
    assert third.credits is not None and third.credits.charged_credits == Decimal(
        "1.25"
    )
    state = totals(proof, "final-independent-money-and-journal")
    rows = tuple(parse(raw) for raw in state["records"])
    usage = allowance_usage(policy, rows, now=datetime.now(UTC))
    assert (
        usage.requests == 2
        and usage.spent_credits == Decimal("1.5")
        and usage.held_credits == 0
    )
    assert (
        usage.exceeded_quote
        and third.actual_usd_nano is None
        and third.held_usd_nano == 100
    )
    before = state
    invalid = WebAllowancePolicy.model_validate(
        policy.model_dump()
        | {
            "revision": policy.revision + 1,
            "period_starts_at": policy.period_starts_at + timedelta(minutes=1),
        }
    )
    proof.run(
        "overlapping-period-cannot-erase-usage",
        f"SET LOCAL app.operator_user_id='{identity(20)}';SELECT gmi.configure_official_web_allowance_internal("
        f"'{identity(20)}',{policy.revision},{byte_sql(canonical(invalid))})",
        error="P0001",
    )
    proof.run(
        "runtime-no-configuration-grant",
        f"SELECT gmi.configure_official_web_allowance_internal('{identity(20)}',0,{byte_sql(canonical(policy))})",
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "audit-cannot-be-deleted",
        "DELETE FROM gmi.official_web_allowance_policies",
        role="postgres",
        error="P0001",
    )
    assert totals(proof, "refusal-conservation") == before
    for signature, body in bodies:
        expected = re.search(r"AS \$(\w+)\$(.*?)\$\1\$;", body, re.S)
        assert expected is not None
        raw = proof.run(
            "catalog-readback",
            "SELECT jsonb_build_object('body',p.prosrc,'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE'),'public',EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE')) FROM pg_proc p WHERE p.oid="
            f"'gmi.{signature}'::regprocedure",
            role="postgres",
        )
        actual = json.loads(raw)
        assert actual == {"body": expected.group(2), "runtime": False, "public": False}
    return {
        "status": "passed",
        "private_bodies": len(bodies),
        "usage": {
            "requests": usage.requests,
            "spent_credits": str(usage.spent_credits),
            "held_credits": str(usage.held_credits),
            "overage_preserved": usage.exceeded_quote,
        },
        "limitations": "Synthetic parents/operator context; no full authenticated worker/API, supplier entitlement or live use.",
        "calls": proof.calls,
    }


def verify_restart(proof: Proof) -> dict[str, Any]:
    """Continue the retained fixture; never recreate or reset its old journals."""
    proof.check_container()
    now = datetime.now(UTC)
    policy = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="7" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(1),
        request_limit=2,
    )
    first = candidate(policy, 5)
    proof.run("missing-policy-refused", register_sql(first), owner=5, error="P0001")
    configured(proof, policy)
    first = parse(proof.run("restart-reserve", register_sql(first), owner=5))
    first = change(proof, first, "dispatch", first.dispatch(datetime.now(UTC)))
    first = change(proof, first, "fail", first.fail("web_timeout", datetime.now(UTC)))
    policy = WebAllowancePolicy.model_validate(
        policy.model_dump() | {"revision": 2, "enabled": False}
    )
    configured(proof, policy)
    before = totals(proof, "before-database-restart")
    audit_sql = (
        "SELECT jsonb_agg(jsonb_build_object('account',account_sha256,"
        "'revision',revision,'hash',policy_sha256,'actor',actor_user_id,"
        "'content',encode(content,'hex')) ORDER BY account_sha256,revision) "
        "FROM gmi.official_web_allowance_policies"
    )
    audit_before = proof.run("audit-before-restart", audit_sql, role="postgres")
    restarted = proof.docker("restart", "--time", "10", proof.container)
    assert restarted.returncode == 0, restarted.stderr
    # Readiness polling is bounded; no business operation is retried.
    import time

    ready = False
    for _ in range(20):
        result = proof.docker("exec", proof.container, "pg_isready", "-U", "postgres")
        if result.returncode == 0:
            ready = True
            break
        time.sleep(0.25)
    assert ready, "Task database did not become ready after its restart."
    proof.check_container()
    assert totals(proof, "after-database-restart") == before
    assert proof.run("audit-after-restart", audit_sql, role="postgres") == audit_before
    retained = allowance_usage(
        policy, tuple(parse(raw) for raw in before["records"]), now=datetime.now(UTC)
    )
    assert retained.requests == 1 and retained.held_credits == 1
    assert retained.spent_credits == 0 and first.actual_usd_nano is None
    policy = WebAllowancePolicy.model_validate(
        policy.model_dump() | {"revision": 3, "enabled": True}
    )
    configured(proof, policy)
    second = candidate(policy, 6)
    proof.run(
        "unknown-credits-block-after-restart",
        register_sql(second),
        owner=6,
        error="P0001",
    )
    policy = WebAllowancePolicy.model_validate(
        policy.model_dump() | {"revision": 4, "enabled": False}
    )
    configured(proof, policy)
    first = change(
        proof,
        first,
        "credits",
        first.verify_credits(
            WebCreditEvidence(
                binding_sha256=first.binding.sha256,
                evidence_sha256="d" * 64,
                charged_credits=Decimal(0),
                verified_at=datetime.now(UTC),
            ),
            datetime.now(UTC),
        ),
    )
    assert first.actual_usd_nano is None and first.held_usd_nano == 100
    policy = WebAllowancePolicy.model_validate(
        policy.model_dump() | {"revision": 5, "enabled": True}
    )
    configured(proof, policy)
    second = candidate(policy, 6)
    second = parse(proof.run("zero-credit-next-reserve", register_sql(second), owner=6))
    second = change(
        proof,
        second,
        "release",
        second.release("cancelled_before_dispatch", datetime.now(UTC)),
    )
    after = totals(proof, "restart-final-conservation")
    assert after["control"] == before["control"]
    usage = allowance_usage(
        policy, tuple(parse(raw) for raw in after["records"]), now=datetime.now(UTC)
    )
    assert usage.requests == 1 and usage.spent_credits == usage.held_credits == 0
    proof.run(
        "runtime-no-policy-table-read",
        "SELECT * FROM gmi.official_web_allowance_policies",
        role="gmi_authenticated_runtime",
        error="42501",
    )
    return {
        "status": "passed",
        "restart": "exact journal, money and policy bytes retained",
        "unknown_credits": "kept across restart; new dispatch refused",
        "late_zero_credits": "accepted while disabled; USD unknown hold retained",
        "calls": proof.calls,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    result["restart_check"] = {
        key: value for key, value in verify_restart(proof).items() if key != "calls"
    }
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "calls"}))


if __name__ == "__main__":
    main()

"""Networkless proof of web journal/shared USD atomicity, not product admission.

Uses real inherited money-table constraints and the candidate journal functions.
A competing non-web reservation is a SQL probe, not the complete model lifecycle.
No supplier, runtime credentials, daily-plan admission or production changes.
"""

# Keep fixed SQL fixture statements easy to compare with the catalog.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import ast
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from threading import Barrier
from typing import Any

from gamalytic_allowance_postgresql import Proof, identity
from official_web_collection_postgresql import (
    ROLLBACK,
    bootstrap,
    command_sql,
    initial,
    parse,
    register_sql,
)

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
    WebMoneyEvidence,
)
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import model_risk_schema as risk
from game_market_intel.storage.postgresql import official_web_money as money

BACKEND = Path(__file__).resolve().parents[2]


def inherited_tables() -> str:
    tree = ast.parse(
        (BACKEND / "alembic/versions/g18m0014_add_durable_research_cost.py").read_text(
            encoding="utf-8"
        )
    )
    declarations = [
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "DDL"
            for target in node.targets
        )
    ]
    assert len(declarations) == 1
    ddl = declarations[0]
    assert (
        isinstance(ddl, str)
        and ddl.count("CREATE TABLE gmi.research_cost_operations") == 1
    )
    return ddl.split("CREATE TABLE gmi.research_cost_operations")[0]


def install(proof: Proof) -> None:
    proof.check_container()
    bootstrap(proof)
    parents = ",".join(f"('{identity(i)}')" for i in range(1, 21))
    owners = ",".join(f"('{identity(i)}',true,1000,0,0,0,1)" for i in range(1, 21))
    proof.run(
        "install-shared-money",
        "CREATE TABLE gmi.users(user_id uuid PRIMARY KEY);"
        f"INSERT INTO gmi.users VALUES {parents};"
        + inherited_tables()
        + "ALTER TABLE gmi.research_cost_control ALTER COLUMN limit_units DROP NOT NULL;"
        "ALTER TABLE gmi.research_cost_owners ALTER COLUMN limit_units DROP NOT NULL;"
        + risk.DDL.split("CREATE TABLE gmi.model_risk_changes")[0]
        + "INSERT INTO gmi.research_cost_control VALUES(1,'{}',true,10000,101,75,2,3);"
        f"INSERT INTO gmi.research_cost_owners VALUES {owners};"
        f"UPDATE gmi.research_cost_owners SET held_units=50,spent_units=101,active_count=1 WHERE owner_user_id='{identity(19)}';"
        f"UPDATE gmi.research_cost_owners SET held_units=25,active_count=1 WHERE owner_user_id='{identity(20)}';"
        "INSERT INTO gmi.model_risk_control VALUES(1,true,3,3,225);"
        "GRANT SELECT,UPDATE ON gmi.research_cost_control,gmi.research_cost_owners TO gmi_auth_function_owner;"
        "GRANT SELECT ON gmi.model_risk_control TO gmi_auth_function_owner;"
        + "".join(money.FUNCTIONS)
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            for name in money.FUNCTION_SIGNATURES
        )
        + ";".join(money.security_statements())
        + ";"
        + money.TRIGGER,
        role="postgres",
    )


def totals(proof: Proof, name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'control',(SELECT to_jsonb(c) FROM gmi.research_cost_control c),"
            "'owners',(SELECT jsonb_agg(to_jsonb(o) ORDER BY owner_user_id) FROM gmi.research_cost_owners o),"
            "'records',COALESCE((SELECT jsonb_agg(encode(content,'hex') ORDER BY operation_id) FROM gmi.official_web_collection_records),'[]'::jsonb),"
            "'events',(SELECT count(*) FROM gmi.official_web_collection_events))",
            role="postgres",
        )
    )
    records = [parse(value) for value in result["records"]]
    control = result["control"]
    assert control["active_count"] == 2
    assert control["held_units"] == 75 + sum(v.held_usd_nano for v in records)
    assert control["spent_units"] == 101 + sum(v.actual_usd_nano or 0 for v in records)
    assert result["events"] == sum(v.revision for v in records)
    for owner in result["owners"]:
        number = int(owner["owner_user_id"].replace("-", ""), 16)
        selected = [v for v in records if v.binding.owner_user_id.int == number]
        assert owner["held_units"] == ({19: 50, 20: 25}.get(number, 0)) + sum(
            v.held_usd_nano for v in selected
        )
        assert owner["spent_units"] == (101 if number == 19 else 0) + sum(
            v.actual_usd_nano or 0 for v in selected
        )
        assert owner["active_count"] == (1 if number in {19, 20} else 0)
    return result


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)

    def register(value: OfficialWebCollectionRecord) -> OfficialWebCollectionRecord:
        return parse(
            proof.run(
                "register", register_sql(value), owner=value.binding.owner_user_id.int
            )
        )

    def change(
        old: OfficialWebCollectionRecord, action: str, new: OfficialWebCollectionRecord
    ) -> OfficialWebCollectionRecord:
        return parse(
            proof.run(
                action,
                command_sql(old, action, new),
                owner=old.binding.owner_user_id.int,
            )
        )

    candidates = (initial(1), initial(2))
    barrier = Barrier(2)

    def race(value: OfficialWebCollectionRecord) -> str:
        barrier.wait(timeout=5)
        return proof.run(
            "race-last-shared-budget",
            register_sql(value),
            owner=value.binding.owner_user_id.int,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(race, candidates))
    assert sum(bool(value) for value in outcomes) == 1
    current = parse(next(value for value in outcomes if value))
    before = totals(proof, "after-race")
    assert before["control"]["held_units"] == 175
    assert register(current) == current
    assert totals(proof, "registration-replay") == before
    released = current.release("cancelled_before_dispatch", datetime.now(UTC))
    proof.run(
        "rollback-release",
        command_sql(current, "release", released) + ROLLBACK,
        owner=current.binding.owner_user_id.int,
        error="synthetic rollback",
    )
    assert totals(proof, "release-rollback-readback") == before
    change(current, "release", released)
    change(current, "release", released)
    assert totals(proof, "after-known-unsent-release")["control"]["held_units"] == 75

    # All three independent money controls deny without a row or event.
    for label, setup, restore in (
        (
            "shared-risk",
            "UPDATE gmi.model_risk_control SET max_held_units=100",
            "UPDATE gmi.model_risk_control SET max_held_units=225",
        ),
        (
            "shared-total",
            "UPDATE gmi.research_cost_control SET limit_units=200",
            "UPDATE gmi.research_cost_control SET limit_units=10000",
        ),
        (
            "owner-total",
            f"UPDATE gmi.research_cost_owners SET limit_units=50 WHERE owner_user_id='{identity(3)}'",
            f"UPDATE gmi.research_cost_owners SET limit_units=1000 WHERE owner_user_id='{identity(3)}'",
        ),
        (
            "owner-disabled",
            f"UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id='{identity(3)}'",
            f"UPDATE gmi.research_cost_owners SET eligible=true WHERE owner_user_id='{identity(3)}'",
        ),
    ):
        proof.run(label + "-setup", setup, role="postgres")
        before = totals(proof, label + "-before")
        proof.run(
            label,
            register_sql(initial(3)),
            owner=3,
            error="Web shared or owner money budget unavailable.",
        )
        assert totals(proof, label + "-unchanged") == before
        proof.run(label + "-restore", restore, role="postgres")

    # A model-like transaction holds the same global money row. It releases the
    # lock after reserving its synthetic probe amount; web sees the committed hold.
    # Roll back the probe afterward using its exact amount, not a ledger reset.
    proof.run(
        "non-web-shared-reservation",
        "SELECT singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;"
        "UPDATE gmi.research_cost_control SET held_units=held_units+100 WHERE singleton=1;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units+100 WHERE owner_user_id='{identity(20)}'",
    )
    proof.run(
        "web-sees-non-web-risk",
        register_sql(initial(3)),
        owner=3,
        error="Web shared or owner money budget unavailable.",
    )
    proof.run(
        "release-exact-non-web-probe",
        "SELECT singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;"
        "UPDATE gmi.research_cost_control SET held_units=held_units-100 WHERE singleton=1;"
        f"UPDATE gmi.research_cost_owners SET held_units=held_units-100 WHERE owner_user_id='{identity(20)}'",
    )
    value = register(initial(3))
    value = change(value, "dispatch", value.dispatch(datetime.now(UTC)))
    value = change(
        value,
        "observe",
        value.observe(
            WebObservation(
                status_code=503, received_bytes=0, body_complete=True, elapsed_ms=1
            ),
            datetime.now(UTC),
        ),
    )
    value = change(value, "fail", value.fail("web_upstream", datetime.now(UTC)))
    assert value.actual_usd_nano is None
    assert totals(proof, "finished-does-not-settle")["control"]["held_units"] == 175
    credit = value.verify_credits(
        WebCreditEvidence(
            binding_sha256=value.binding.sha256,
            evidence_sha256="a" * 64,
            charged_credits=Decimal("0"),
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    value = change(value, "credits", credit)
    assert value.actual_usd_nano is None
    assert (
        totals(proof, "credits-zero-does-not-settle-usd")["control"]["held_units"]
        == 175
    )

    # All amounts are independent verified synthetic evidence, never response usage.
    receipt = WebMoneyEvidence(
        binding_sha256=value.binding.sha256,
        evidence_sha256="b" * 64,
        actual_usd_nano=60,
        verified_at=datetime.now(UTC),
    )
    settled = value.verify_money(receipt, datetime.now(UTC))
    before = totals(proof, "before-settlement")
    proof.run(
        "rollback-settlement",
        command_sql(value, "money", settled) + ROLLBACK,
        owner=3,
        error="synthetic rollback",
    )
    assert totals(proof, "settlement-rollback-readback") == before
    proof.run(
        "revoke-before-late-settlement",
        f"UPDATE gmi.research_cost_owners SET eligible=false WHERE owner_user_id='{identity(3)}';"
        "UPDATE gmi.research_cost_control SET enabled=false",
        role="postgres",
    )
    change(value, "money", settled)
    change(value, "money", settled)
    after = totals(proof, "late-settlement-and-replay")
    assert after["control"]["held_units"] == 75
    assert after["control"]["spent_units"] == 161
    proof.run(
        "restore-shared-admission",
        "UPDATE gmi.research_cost_control SET enabled=true",
        role="postgres",
    )

    # A verified included-charge quote reserves zero USD, not zero actual usage.
    zero_payload = initial(6).model_dump(mode="json")
    zero_payload["binding"]["supplier_quote"].update(
        reserve_usd_nano=0, charge_basis="verified-included-charge"
    )
    zero = register(
        OfficialWebCollectionRecord.model_validate_json(json.dumps(zero_payload))
    )
    zero = change(zero, "dispatch", zero.dispatch(datetime.now(UTC)))
    zero = change(zero, "fail", zero.fail("web_timeout", datetime.now(UTC)))
    assert zero.actual_usd_nano is None and zero.held_credits == 1
    assert totals(proof, "zero-quote-keeps-unknown")["control"]["held_units"] == 75

    value = register(initial(4))
    value = change(value, "dispatch", value.dispatch(datetime.now(UTC)))
    over = value.verify_money(
        WebMoneyEvidence(
            binding_sha256=value.binding.sha256,
            evidence_sha256="c" * 64,
            actual_usd_nano=150,
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    # Existing finite ledger limits stay binding. Rejected acknowledgement leaves
    # the original unknown hold. No automatic policy increase to force settlement.
    proof.run(
        "finite-limit-setup",
        f"UPDATE gmi.research_cost_owners SET limit_units=100 WHERE owner_user_id='{identity(4)}'",
        role="postgres",
    )
    before = totals(proof, "finite-limit-before")
    proof.run(
        "finite-limit-overage",
        command_sql(value, "money", over),
        owner=4,
        error="violates check constraint",
    )
    assert totals(proof, "finite-limit-unchanged") == before
    # Fixture restores its original limit, not a runtime auto-escalation.
    proof.run(
        "finite-limit-restore",
        f"UPDATE gmi.research_cost_owners SET limit_units=1000 WHERE owner_user_id='{identity(4)}'",
        role="postgres",
    )
    change(value, "money", over)
    assert totals(proof, "overquote-not-clamped")["control"]["spent_units"] == 311
    proof.run(
        "overquote-blocks-supplier-account",
        register_sql(initial(5)),
        owner=5,
        error="Web shared or owner money budget unavailable.",
    )
    proof.run(
        "runtime-has-no-money-authority",
        f"SELECT gmi.lock_official_web_money_internal('{identity(1)}')",
        role="gmi_authenticated_runtime",
        owner=1,
        error="permission denied",
    )
    proof.run(
        "foreign-owner",
        f"SELECT gmi.lock_official_web_money_internal('{identity(1)}')",
        owner=2,
        error="Web money owner unavailable.",
    )
    proof.run(
        "repeatable-read-refused",
        f"SELECT gmi.lock_official_web_money_internal('{identity(1)}')",
        owner=1,
        isolation="REPEATABLE READ",
        error="Web money owner unavailable.",
    )
    return totals(proof, "final-independent-readback")


def followup(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    before = totals(proof, "followup-before")
    records = [parse(value) for value in before["records"]]
    value = next(v for v in records if v.binding.owner_user_id.int == 4)
    invalid = initial(7).model_dump(mode="json")
    invalid["binding"]["supplier_quote"]["reserve_usd_nano"] = 9000000000000001
    malformed_money = value.model_dump(mode="json")
    malformed_money["money"]["actual_usd_nano"] = 9000000000000001
    for name, payload, expected in (
        ("reservation-bound", invalid, "Web supplier quote unavailable."),
        ("settlement-bound", malformed_money, "Web verified accounting unavailable."),
    ):
        content = json.dumps(payload).encode("utf-8").hex()
        proof.run(
            name,
            f"SELECT gmi.validate_official_web_journal_internal(convert_from(decode('{content}','hex'),'UTF8')::jsonb)",
            owner=7,
            error=expected,
        )

    # Observe the global row held both before AND after the response ACK.
    marker = "gml-web-money-no-response-lock"
    holding = (
        "SELECT count(*) FROM pg_stat_activity WHERE application_name="
        f"'{marker}' AND wait_event='PgSleep' AND state='active'"
    )

    def hold() -> str:
        return proof.run(
            "hold-shared-money-row",
            f"SET LOCAL application_name='{marker}';"
            "SELECT singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;"
            "SELECT pg_sleep(3)",
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(hold)
        for _ in range(4):
            if proof.run("observe-held-lock", holding, role="postgres") == "1":
                break
        else:
            raise AssertionError("Did not independently observe the blocker.")
        observed = value.observe(
            WebObservation(
                status_code=503, received_bytes=0, body_complete=True, elapsed_ms=1
            ),
            datetime.now(UTC),
        )
        result = parse(
            proof.run(
                "response-ack-with-blocker",
                command_sql(value, "observe", observed),
                owner=4,
            )
        )
        assert result == observed
        assert proof.run("blocker-still-held", holding, role="postgres") == "1"
        future.result(timeout=10)
    after = totals(proof, "followup-independent-readback")
    assert after["control"] == before["control"]
    assert after["owners"] == before["owners"]
    assert after["events"] == before["events"] + 1
    return after


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--readback-only", action="store_true")
    mode.add_argument("--followup", action="store_true")
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        if args.readback_only:
            proof.check_container()
            result = totals(proof, "restart-independent-readback")
        elif args.followup:
            result = followup(proof)
        else:
            result = verify(proof)
    except BaseException as exc:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error": type(exc).__name__,
                    "detail": str(exc),
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "sql_operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

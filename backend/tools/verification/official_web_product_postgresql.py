"""Networkless SQL proof of atomic source/day/shared bookkeeping.

Synthetic frozen parent and daily seeds only; not whole policy/job admission,
actual model lifecycle, supplier allowance, report publication or production.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier
from typing import Any
from uuid import UUID

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import ROLLBACK, byte_sql, initial, parse
from official_web_money_postgresql import install as install_money
from official_web_money_postgresql import totals

from game_market_intel.daily_product_source import (
    ProductSource,
    ProductSourceCharge,
    ProductSourceReservation,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductStage,
    StageCharge,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_binding import WebPagePermission
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_request import (
    OfficialWebExtract,
    OfficialWebSearch,
    WebCandidate,
)
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import (
    automatic_research_commands as automatic,
)
from game_market_intel.storage.postgresql import commercial_product_budget as commercial
from game_market_intel.storage.postgresql import daily_product_schema as daily
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import official_web_product as sql
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql.automatic_collection import canonical


def install(proof: Proof) -> None:
    install_money(proof)
    seconds = commercial.seconds(news.seconds(timing.seconds(automatic.SECONDS)))
    proof.run(
        "install-private-product-bridge",
        daily.DDL
        + daily.IMMUTABLE
        + sql.EVENT_DDL
        + seconds
        + "ALTER TABLE gmi.automatic_research_plans ADD COLUMN content bytea,ADD COLUMN sha256 text,ADD COLUMN plan jsonb;"
        "GRANT SELECT ON gmi.automatic_research_plans TO gmi_auth_function_owner;"
        "GRANT SELECT,UPDATE ON gmi.users,gmi.daily_product_attempts,gmi.daily_product_days TO gmi_auth_function_owner;"
        "GRANT INSERT ON gmi.daily_product_events TO gmi_auth_function_owner;"
        + "".join(sql.FUNCTIONS)
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            for name in sql.FUNCTION_SIGNATURES
        )
        + ";".join(sql.security_statements())
        + ";",
        role="postgres",
    )


def seed(
    proof: Proof,
    number: int,
    journal: OfficialWebCollectionRecord | None = None,
    *,
    policy: dict[str, Any] | None = None,
    plan_version: str | None = None,
) -> tuple[ProductAttempt, OfficialWebCollectionRecord]:
    journal = initial(number) if journal is None else journal
    policy = (
        {"version": "synthetic-web-parent", "revision": 1} if policy is None else policy
    )
    parent = {
        "owner_user_id": identity(number),
        "attempt_id": identity(number + 1000),
        "request_sha256": "1" * 64,
        "policy": policy,
    }
    if plan_version is not None:
        parent["version"] = plan_version
    parent_bytes = encoded(parent).encode()
    binding = journal.binding.model_validate(
        {
            **journal.binding.model_dump(),
            "parent_execution_sha256": fingerprint(parent),
            "policy_sha256": fingerprint(policy),
        }
    )
    journal = journal.model_validate({**journal.model_dump(), "binding": binding})
    names: tuple[ProductStage, ...] = (
        "extraction",
        "synthesis",
        "news_research",
        "news_review",
        "strategic_synthesis",
        "strategic_review",
    )
    sources: tuple[ProductSource, ...] = ("official_web_search", "official_web_extract")
    reservations = tuple(
        ProductSourceReservation(
            source=name,
            quote_sha256=fingerprint(binding.supplier_quote.model_dump(mode="json")),
            reserved_units=binding.supplier_quote.reserve_usd_nano,
        )
        for name in sources
    )
    value = ProductAttempt(
        owner_user_id=binding.owner_user_id,
        attempt_id=binding.attempt_id,
        request_sha256=binding.request_sha256,
        policy_version="synthetic-web-v1",
        kind="report",
        window=DailyWindow.containing(binding.created_at),
        created_at=binding.created_at,
        stages=tuple(
            StageCharge(stage=name, state="planned", reserved_units=10)
            for name in names
        ),
        execution_budget=AutomaticProductBudget(
            version="automatic-product-v6",
            policy_revision=1,
            plan_sha256=fingerprint(parent),
            profiles=1,
            histories=0,
            news_subjects=1,
            gamalytic_details=1,
            source_reservations=reservations,
        ),
        source_charges=tuple(ProductSourceCharge(reservation=r) for r in reservations),
    )
    usage = DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))
    proof.run(
        "seed-bound-product",
        f"UPDATE gmi.automatic_research_plans SET content={byte_sql(parent_bytes)},sha256='{fingerprint(parent)}',"
        f"plan=convert_from({byte_sql(parent_bytes)},'UTF8')::jsonb WHERE owner_user_id='{value.owner_user_id}';"
        f"INSERT INTO gmi.daily_product_days VALUES('{value.owner_user_id}','{value.window.day}',convert_from({byte_sql(canonical(usage))},'UTF8')::jsonb);"
        f"INSERT INTO gmi.daily_product_attempts VALUES('{value.owner_user_id}','{value.attempt_id}','{value.window.day}',1,"
        f"convert_from({byte_sql(canonical(value))},'UTF8')::jsonb,'{value.created_at.isoformat()}','{value.created_at.isoformat()}');"
        f"INSERT INTO gmi.daily_product_events VALUES('{value.owner_user_id}','{value.attempt_id}',1,'reserve',"
        f"convert_from({byte_sql(canonical(value))},'UTF8')::jsonb,'{value.created_at.isoformat()}')",
        role="postgres",
    )
    return value, journal


def statement(
    before: ProductAttempt,
    revision: int,
    journal: OfficialWebCollectionRecord,
    action: str,
) -> tuple[str, ProductAttempt]:
    after = apply_official_web_journal(
        before,
        journal,
        policy_sha256=journal.binding.policy_sha256,
        now=datetime.now(UTC),
    )
    query = (
        "SELECT encode(gmi.official_web_product_command_internal("
        f"'{before.owner_user_id}',{revision},{byte_sql(canonical(before))},{byte_sql(canonical(after))},"
        f"{journal.revision - 1},'{action}',{byte_sql(canonical(journal))}),'hex')"
    )
    return query, after


def readback(proof: Proof, name: str) -> dict[str, Any]:
    money = totals(proof, name + "-money")
    raw = json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'attempts',(SELECT jsonb_agg(to_jsonb(a) ORDER BY owner_user_id,attempt_id) FROM gmi.daily_product_attempts a),"
            "'days',(SELECT jsonb_agg(usage ORDER BY owner_user_id,day) FROM gmi.daily_product_days),"
            "'events',(SELECT count(*) FROM gmi.daily_product_events))",
            role="postgres",
        )
    )
    attempts = [
        ProductAttempt.model_validate_json(encoded(a["state"])) for a in raw["attempts"]
    ]
    for row in raw["days"]:
        usage = DailyUsage.model_validate_json(encoded(row))
        expected = DailyUsage.from_attempts(
            usage.owner_user_id,
            usage.window,
            (a for a in attempts if a.owner_user_id == usage.owner_user_id),
        )
        assert usage == expected
    assert raw["events"] == sum(a["revision"] for a in raw["attempts"])
    return {"product": raw, "money": money}


def begin(
    proof: Proof,
) -> tuple[ProductAttempt, OfficialWebCollectionRecord, int]:
    install(proof)
    current, journal = seed(proof, 1)
    revision = 1

    def change(next_journal: OfficialWebCollectionRecord, action: str) -> None:
        nonlocal current, journal, revision
        query, after = statement(current, revision, next_journal, action)
        assert parse(proof.run(action, query, owner=1)) == next_journal
        current, journal, revision = after, next_journal, revision + 1

    query, after = statement(current, revision, journal, "register")
    before = readback(proof, "before-registration")
    proof.run(
        "rollback-all-registration",
        query + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert readback(proof, "registration-rollback") == before
    proof.run(
        "foreign-owner", query, owner=2, error="Web product transaction unavailable."
    )
    proof.run(
        "runtime-denied",
        query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )
    change(journal, "register")
    registered = readback(proof, "registered")
    assert parse(proof.run("exact-register-replay", query, owner=1)) == journal
    assert readback(proof, "replayed") == registered

    sent = journal.dispatch(datetime.now(UTC))
    query, after = statement(current, revision, sent, "dispatch")
    barrier = Barrier(2)

    def race() -> str:
        barrier.wait(timeout=5)
        return proof.run("duplicate-dispatch-race", query, owner=1, may_conflict=True)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: race(), range(2)))
    acknowledged = [parse(result) for result in results if result]
    assert acknowledged == [sent]
    refusals = [
        call
        for call in proof.calls
        if call["case"] == "duplicate-dispatch-race" and call["exit_code"] != 0
    ]
    assert len(refusals) == 1
    assert "Web dispatch was already acknowledged." in refusals[0]["stderr"]
    proof.run(
        "duplicate-dispatch-after-ack-loss-refused",
        query,
        owner=1,
        error="Web dispatch was already acknowledged.",
    )
    current, journal, revision = after, sent, revision + 1
    sent_result = readback(proof, "one-dispatch")
    assert current.dispatched and current.spent_units == 0 and current.held_units == 260
    assert sent_result["product"]["days"][0]["paid_attempts"] == 1
    assert sent_result["product"]["days"][0]["successful_reports"] == 0
    return current, journal, revision


def verify(proof: Proof, *, resume_dispatched: bool = False) -> dict[str, Any]:
    if resume_dispatched:
        proof.check_container()
        prior = readback(proof, "resume-existing-dispatched-fixture")
        assert len(prior["product"]["attempts"]) == len(prior["money"]["records"]) == 1
        row = prior["product"]["attempts"][0]
        current = ProductAttempt.model_validate_json(encoded(row["state"]))
        journal = parse(prior["money"]["records"][0])
        revision = row["revision"]
        assert revision == 3 and journal.revision == 2
        assert journal.state == "dispatched" and current.dispatched
        assert current.spent_units == 0 and current.held_units == 260
    else:
        current, journal, revision = begin(proof)

    def change(next_journal: OfficialWebCollectionRecord, action: str) -> None:
        nonlocal current, journal, revision
        query, after = statement(current, revision, next_journal, action)
        assert parse(proof.run(action, query, owner=1)) == next_journal
        current, journal, revision = after, next_journal, revision + 1

    sent_result = readback(proof, "dispatched-before-response")
    observed = journal.observe(
        WebObservation(
            status_code=200, received_bytes=10, body_complete=True, elapsed_ms=1
        ),
        datetime.now(UTC),
    )
    query, after = statement(current, revision, observed, "observe")
    # Every product field except this one source receipt must remain immutable.
    altered = json.loads(canonical(after))
    altered["stages"][0]["reserved_units"] = 0
    bad = query.replace(byte_sql(canonical(after)), byte_sql(encoded(altered).encode()))
    proof.run(
        "reject-other-product-change",
        bad,
        owner=1,
        error="Web product projection differs from its journal.",
    )
    assert readback(proof, "unchanged-after-tamper") == sent_result
    change(observed, "observe")
    change(journal.fail("web_timeout", datetime.now(UTC)), "fail")
    unknown = readback(proof, "failed-source-unknown-money")
    assert current.source_charges[0].receipt is not None
    assert current.source_charges[0].receipt.money is None

    # SQL rejects missing counters before posting journal/shared money.
    proof.run(
        "remove-counter-fixture",
        "UPDATE gmi.daily_product_days SET usage=usage-'paid_attempts' WHERE owner_user_id='"
        + identity(1)
        + "'",
        role="postgres",
    )
    paid = journal.verify_money(
        WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="a" * 64,
            actual_usd_nano=40,
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    query, _ = statement(current, revision, paid, "money")
    proof.run(
        "missing-is-not-zero",
        query,
        owner=1,
        error="Web product daily counter missing or invalid.",
    )
    proof.run(
        "restore-exact-counter-fixture",
        "UPDATE gmi.daily_product_days SET usage=usage||'{\"paid_attempts\":1}'::jsonb WHERE owner_user_id='"
        + identity(1)
        + "'",
        role="postgres",
    )
    assert readback(proof, "after-missing-counter-refusal") == unknown
    proof.run(
        "rollback-all-settlement", query + ROLLBACK, owner=1, error="synthetic rollback"
    )
    assert readback(proof, "settlement-rollback") == unknown
    change(paid, "money")
    settled = readback(proof, "source-settled")
    assert current.spent_units == 40 and current.held_units == 160

    # Second source uses the same attempt and its independent original reservation.
    search = journal.binding.request
    assert isinstance(search, OfficialWebSearch)
    url = "https://studio.example.com/update"
    extract_request = OfficialWebExtract(
        search=search,
        search_response_sha256="b" * 64,
        pages=(WebCandidate(ordinal=0, title="Synthetic page", url=url),),
    )
    extract_binding = journal.binding.model_validate(
        {
            **journal.binding.model_dump(),
            "operation_id": UUID(int=9001),
            "request": extract_request,
            "page_permissions": (
                WebPagePermission(
                    url=url, permission=journal.binding.provider_permission
                ),
            ),
        }
    )
    extraction = OfficialWebCollectionRecord(
        binding=extract_binding,
        revision=1,
        state="reserved",
        updated_at=extract_binding.created_at,
    )
    change(extraction, "register")
    change(journal.dispatch(datetime.now(UTC)), "dispatch")
    change(journal.fail("web_timeout", datetime.now(UTC)), "fail")
    second = journal.verify_money(
        WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            evidence_sha256="c" * 64,
            actual_usd_nano=0,
            verified_at=datetime.now(UTC),
        ),
        datetime.now(UTC),
    )
    change(second, "money")
    final = readback(proof, "two-sources-one-product")
    assert final["product"]["days"][0]["paid_attempts"] == 1
    assert final["product"]["days"][0]["successful_reports"] == 0
    assert current.spent_units == 40 and current.held_units == 60
    assert final["money"]["control"]["active_count"] == 2
    assert (
        settled["money"]["control"]["spent_units"]
        == final["money"]["control"]["spent_units"]
    )
    return final


def recovery(proof: Proof) -> dict[str, Any]:
    """Synthetic fencing only; does not claim real job/lease recovery."""
    proof.check_container()
    for number, dispatched in ((2, True), (3, False)):
        current, journal = seed(proof, number)
        revision = 1

        def change(next_journal: OfficialWebCollectionRecord, action: str) -> None:
            nonlocal current, journal, revision
            query, after = statement(current, revision, next_journal, action)
            assert parse(proof.run(action, query, owner=number)) == next_journal
            current, journal, revision = after, next_journal, revision + 1

        change(journal, "register")
        if dispatched:
            change(journal.dispatch(datetime.now(UTC)), "dispatch")
        # Model the already-fenced parent transition using the real immutable
        # trigger. No worker/lease execution exists in this fixture.
        closed = current.fail_after_fencing(datetime.now(UTC))
        usage = DailyUsage.from_attempts(closed.owner_user_id, closed.window, (closed,))
        proof.run(
            "seed-already-fenced-product",
            f"UPDATE gmi.daily_product_attempts SET state=convert_from({byte_sql(canonical(closed))},'UTF8')::jsonb,"
            f"revision=revision+1,updated_at=clock_timestamp() WHERE owner_user_id='{closed.owner_user_id}';"
            f"UPDATE gmi.daily_product_days SET usage=convert_from({byte_sql(canonical(usage))},'UTF8')::jsonb "
            f"WHERE owner_user_id='{closed.owner_user_id}';"
            f"INSERT INTO gmi.daily_product_events VALUES('{closed.owner_user_id}','{closed.attempt_id}',{revision + 1},"
            f"'fence',convert_from({byte_sql(canonical(closed))},'UTF8')::jsonb,clock_timestamp())",
            role="postgres",
        )
        current, revision = closed, revision + 1
        unknown = readback(proof, "closed-unknown-source")
        assert current.held_units == 100 and current.result is None
        if dispatched:
            updated = journal.verify_money(
                WebMoneyEvidence(
                    binding_sha256=journal.binding.sha256,
                    evidence_sha256="d" * 64,
                    actual_usd_nano=40,
                    verified_at=datetime.now(UTC),
                ),
                datetime.now(UTC),
            )
            action = "money"
        else:
            updated = journal.release("cancelled_before_dispatch", datetime.now(UTC))
            action = "release"
        query, _ = statement(current, revision, updated, action)
        proof.run(
            "late-accounting-rollback",
            query + ROLLBACK,
            owner=number,
            error="synthetic rollback",
        )
        assert readback(proof, "closed-rollback-unchanged") == unknown
        change(updated, action)
        accounted = readback(proof, "closed-accounted")
        assert current.closed_at == closed.closed_at and current.result is None
        assert current.held_units == 0 and current.spent_units == (
            40 if dispatched else 0
        )
        day = next(
            row
            for row in accounted["product"]["days"]
            if row["owner_user_id"] == str(current.owner_user_id)
        )
        assert day["paid_attempts"] == int(dispatched)
        assert day["successful_reports"] == day["reserved_reports"] == 0
        assert day["reserved_attempts"] == 0
        assert (
            parse(proof.run("late-accounting-replay", query, owner=number)) == updated
        )
        assert readback(proof, "closed-replay-unchanged") == accounted
    return readback(proof, "recovery-final")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--readback-only", action="store_true")
    parser.add_argument("--resume-dispatched", action="store_true")
    parser.add_argument("--recovery-only", action="store_true")
    args = parser.parse_args()
    if sum((args.readback_only, args.resume_dispatched, args.recovery_only)) > 1:
        parser.error("Choose one readback or continuation mode.")
    proof = Proof(args.container, args.output)
    try:
        if args.readback_only:
            proof.check_container()
            result = readback(proof, "restart-readback")
        elif args.recovery_only:
            result = recovery(proof)
        else:
            result = verify(proof, resume_dispatched=args.resume_dispatched)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error": type(error).__name__,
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
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "sql_operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

"""Read-only recovery decisions over actual committed web/day/USD transitions.

Synthetic parent plans are inherited from the atomic-ledger proof. This does not
prove authenticated job claiming, supplier credits, runtime UoW or publication.
No provider I/O, migration installer, runtime grant or changed production limits.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import (
    automatic_research_commands as automatic,
)
from game_market_intel.storage.postgresql import commercial_product_budget as commercial
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as values
from game_market_intel.storage.postgresql import official_web_product_guard as guard
from game_market_intel.storage.postgresql import official_web_resume as sql
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded, identity
from tools.verification.official_web_collection_postgresql import (
    ROLLBACK,
    byte_sql,
    parse,
)
from tools.verification.official_web_money_recovery_postgresql import (
    install as recovery_install,
)
from tools.verification.official_web_money_recovery_postgresql import (
    readback,
    retain_sql,
)
from tools.verification.official_web_product_postgresql import seed, statement

# Fixed fixture SQL only, never an administrative or runtime entry point.
# ruff: noqa: E501


def install(proof: Proof) -> tuple[tuple[str, str], ...]:
    recovery_install(proof)
    seconds = plans.seconds(
        commercial.seconds(news.seconds(timing.seconds(automatic.SECONDS)))
    )
    bodies = (
        ("automatic_product_seconds(jsonb)", seconds),
        (values.RISK_SIGNATURE, values.RISK),
        (guard.SIGNATURE, guard.VALIDATE),
        (sql.READY_SIGNATURE, sql.READY),
    )
    proof.run(
        "install-private-recovery-readiness",
        "".join(
            body.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{name} FROM PUBLIC;"
            for name, _ in bodies
        ),
        role="postgres",
    )
    return bodies


def check(proof: Proof, value: ProductAttempt, expected: bool, label: str) -> None:
    before = readback(proof, label + "-before")
    result = proof.run(
        label,
        "SELECT gmi.product_job_official_web_calls_ready("
        f"convert_from({byte_sql(canonical(value))},'UTF8')::jsonb)",
        owner=value.owner_user_id.int,
    )
    assert result == ("t" if expected else "f"), (label, result)
    assert readback(proof, label + "-unchanged") == before


def included_seed(
    proof: Proof, number: int
) -> tuple[ProductAttempt, OfficialWebCollectionRecord]:
    """Synthetic included-price fixture; does not alter an admitted call."""
    value, record = seed(proof, number)
    quote = record.binding.supplier_quote.model_copy(
        update={"reserve_usd_nano": 0, "charge_basis": "verified-included-charge"}
    )
    binding = record.binding.model_validate(
        {**record.binding.model_dump(), "supplier_quote": quote.model_dump()}
    )
    record = record.model_validate(
        {**record.model_dump(), "binding": binding.model_dump()}
    )
    raw = value.model_dump(mode="json")
    for item in raw["execution_budget"]["source_reservations"]:
        item.update(
            reserved_units=0, quote_sha256=fingerprint(quote.model_dump(mode="json"))
        )
    for i, item in enumerate(raw["source_charges"]):
        item["reservation"] = raw["execution_budget"]["source_reservations"][i]
    value = ProductAttempt.model_validate_json(encoded(raw))
    usage = DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))
    proof.run(
        "seed-included-price-parent",
        "ALTER TABLE gmi.daily_product_attempts DISABLE TRIGGER daily_product_attempt_immutable;"
        f"UPDATE gmi.daily_product_attempts SET state=convert_from({byte_sql(canonical(value))},'UTF8')::jsonb WHERE owner_user_id='{value.owner_user_id}';"
        f"UPDATE gmi.daily_product_events SET state=convert_from({byte_sql(canonical(value))},'UTF8')::jsonb WHERE owner_user_id='{value.owner_user_id}';"
        f"UPDATE gmi.daily_product_days SET usage=convert_from({byte_sql(canonical(usage))},'UTF8')::jsonb WHERE owner_user_id='{value.owner_user_id}';"
        "ALTER TABLE gmi.daily_product_attempts ENABLE TRIGGER daily_product_attempt_immutable;",
        role="postgres",
    )
    return value, record


def verify(proof: Proof) -> dict[str, Any]:
    bodies = install(proof)
    cases: list[dict[str, Any]] = []
    checks = 0
    for number, kind in enumerate(
        (
            "snapshot",
            "ordinary_failure",
            "permission",
            "released",
            "unknown",
            "included_unknown",
        ),
        1,
    ):
        current, record = (
            included_seed(proof, number)
            if kind == "included_unknown"
            else seed(proof, number)
        )
        revision = 1

        def checked(expected: bool, label: str) -> None:
            nonlocal checks
            check(proof, current, expected, kind + "-" + label)
            checks += 1

        def change(value: OfficialWebCollectionRecord, action: str) -> None:
            nonlocal current, record, revision
            query, after = statement(current, revision, value, action)
            assert parse(proof.run(kind + "-" + action, query, owner=number)) == value
            current, record, revision = after, value, revision + 1

        checked(True, "untouched")
        change(record, "register")
        checked(False, "reserved-needs-release")
        if kind == "released":
            change(record.release("source_wait_expired", datetime.now(UTC)), "release")
            checked(True, "unsent-released-gap")
        else:
            change(record.dispatch(datetime.now(UTC)), "dispatch")
            checked(False, "dispatch-unknown")
            if kind not in ("unknown", "included_unknown"):
                request = record.binding.request
                assert isinstance(request, OfficialWebSearch)
                body = encoded({"query": request.query, "results": []}).encode("utf-8")
                change(
                    record.observe(
                        WebObservation(
                            status_code=403 if kind == "permission" else 200,
                            received_bytes=len(body),
                            body_complete=True,
                            elapsed_ms=1,
                        ),
                        datetime.now(UTC),
                    ),
                    "observe",
                )
                checked(False, "returned-not-published")
                if kind == "snapshot":
                    snapshot = project_web_search(body, request, datetime.now(UTC))
                    change(record.project(snapshot, datetime.now(UTC)), "project")
                else:
                    change(
                        record.fail(
                            "web_permission" if kind == "permission" else "web_timeout",
                            datetime.now(UTC),
                        ),
                        "fail",
                    )
                checked(False, "terminal-unknown-money")
                evidence = WebMoneyEvidence(
                    binding_sha256=record.binding.sha256,
                    evidence_sha256="8" * 64,
                    actual_usd_nano=10,
                    verified_at=datetime.now(UTC),
                )
                proof.run(
                    kind + "-retain-money", retain_sql(record, evidence), owner=number
                )
                checked(False, "verified-money-not-posted")
                paid = record.verify_money(evidence, datetime.now(UTC))
                query, after = statement(current, revision, paid, "money")
                retained = readback(proof, kind + "-retained-before-post")
                proof.run(
                    kind + "-posting-rollback",
                    query + ROLLBACK,
                    owner=number,
                    error="synthetic rollback",
                )
                assert readback(proof, kind + "-retained-after-refusal") == retained
                checked(False, "receipt-survives-failed-post")
                change(paid, "money")
                checked(kind != "permission", "posted")
                before = readback(proof, kind + "-before-money-replay")
                assert (
                    parse(proof.run(kind + "-money-replay", query, owner=number))
                    == record
                )
                assert readback(proof, kind + "-after-money-replay") == before
                assert record.credits is None and record.held_credits == 1
        cases.append(
            {
                "kind": kind,
                "owner": str(current.owner_user_id),
                "state": record.state,
                "money": record.actual_usd_nano,
                "held_money": record.held_usd_nano,
                "held_credits": str(record.held_credits),
            }
        )

    final = readback(proof, "independent-final-readback")
    query = (
        "SELECT gmi.product_job_official_web_calls_ready((SELECT state FROM gmi.daily_product_attempts WHERE owner_user_id='"
        + identity(1)
        + "'))"
    )
    assert proof.run("foreign-owner-cannot-resume", query, owner=2) == "f"
    proof.run(
        "runtime-no-private-resume",
        query,
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )
    # Stale/forged input cannot replace the independently stored daily state.
    assert (
        proof.run(
            "stale-receipt-not-ready",
            "SELECT gmi.product_job_official_web_calls_ready(state-'source_charges') "
            f"FROM gmi.daily_product_attempts WHERE owner_user_id='{identity(1)}'",
            owner=1,
        )
        == "f"
    )
    # The source validator is executed, not merely named by a SQL-text test.
    proof.run(
        "cannot-hide-registered-call",
        f"UPDATE gmi.daily_product_attempts SET revision=revision+1,state=jsonb_set(state,'{{source_charges,0,receipt}}','null') WHERE owner_user_id='{identity(1)}';"
        + query,
        owner=1,
        error="Web product cannot discard unresolved source work",
    )
    assert readback(proof, "refusals-unchanged") == final
    for signature, definition in bodies:
        actual = proof.run(
            "exact-private-body",
            f"SELECT prosrc FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure",
            role="postgres",
        )
        delimiter = definition.split(" AS $", 1)[1].split("$", 1)[0]
        assert actual.strip() == definition.split(f"${delimiter}$")[1].strip()
        assert (
            proof.run(
                "runtime-no-function-grant",
                f"SELECT has_function_privilege('gmi_authenticated_runtime','gmi.{signature}','EXECUTE')",
                role="postgres",
            )
            == "f"
        )
    return {
        "status": "passed",
        "scope": __doc__,
        "decisions": checks,
        "cases": cases,
        "readback": final,
        "private_definitions": len(bodies),
        "calls": proof.calls,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in result.items() if k not in {"readback", "calls"}})
    )


if __name__ == "__main__":
    main()

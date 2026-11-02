"""Networkless readiness/retained-reading proof for assessed web budgets.

Synthetic parents and HTTP/Logs only; not final admission, publication, installer
or hosted worker proof. Every read is checked against unchanged ledger snapshots.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import administration_assessed_read_pg as admission_readback
from administration_web_accounting_pg import view
from administration_web_quote_pg import management
from gamalytic_allowance_postgresql import Proof, encoded
from official_web_budget_postgresql import install, new_journal, readback
from official_web_collection_postgresql import ROLLBACK, byte_sql, initial, parse
from official_web_money_recovery_postgresql import retain_sql
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    verify_official_web_credit_log,
)
from game_market_intel.research_reports.saved_events import SavedEventWeb
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_response import observe_web_response
from game_market_intel.sources.official_web_source import (
    WebObservation,
    WebResponseObservation,
)
from game_market_intel.storage.postgresql import (
    administration_web_accounting_schema as accounting,
)
from game_market_intel.storage.postgresql import (
    automatic_research_commands as automatic,
)
from game_market_intel.storage.postgresql import commercial_product_budget as commercial
from game_market_intel.storage.postgresql import event_absence_publication as saved
from game_market_intel.storage.postgresql import news_binding_values as binding_values
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import official_web_model_records as records
from game_market_intel.storage.postgresql import official_web_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_plan_values as values
from game_market_intel.storage.postgresql import official_web_product_guard as guard
from game_market_intel.storage.postgresql import official_web_resume as resume
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from game_market_intel.storage.postgresql.automatic_collection import canonical

# Fixed synthetic SQL only.
# ruff: noqa: E501


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    management(proof)
    admission_readback.install(proof)
    proof.run(
        "install-assessed-management-reader",
        accounting.READ + ";".join(accounting.security_statements()) + ";",
        role="postgres",
    )
    seconds = plans.seconds(
        commercial.seconds(news.seconds(timing.seconds(automatic.SECONDS)))
    )
    bodies = (
        ("automatic_product_seconds(jsonb)", seconds),
        (binding_values.TIME_SIGNATURE, binding_values.TIME),
        *values.FUNCTIONS,
        (guard.SIGNATURE, guard.VALIDATE),
        (resume.READY_SIGNATURE, resume.READY),
        (records.SIGNATURE, records.READ),
        (saved.WEB_SIGNATURE, saved.WEB),
    )
    proof.run(
        "install-assessed-readiness-readers",
        "".join(
            body.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
            for _, body in bodies
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in bodies
        ),
        role="postgres",
    )
    decisions = []
    for number, mode in enumerate(
        ("snapshot", "ordinary_failure", "permission", "legacy"), 1
    ):
        attempt, journal = seed(
            proof, number, initial(number) if mode == "legacy" else new_journal(number)
        )
        revision = 1
        admission_readback.seed(proof, number)

        def change(action: str, target: OfficialWebCollectionRecord) -> None:
            nonlocal attempt, journal, revision
            query, updated = statement(attempt, revision, target, action)
            assert parse(proof.run(mode + "-" + action, query, owner=number)) == target
            attempt, journal, revision = updated, target, revision + 1

        def ready(expected: bool, label: str) -> None:
            before = readback(proof, mode + "-" + label + "-before")
            admission_readback.observe(proof, number, before, mode + "-" + label)
            result = proof.run(
                mode + "-" + label,
                "SELECT gmi.product_job_official_web_calls_ready("
                f"convert_from({byte_sql(canonical(attempt))},'UTF8')::jsonb)",
                owner=number,
            )
            assert result == ("t" if expected else "f"), (mode, label, result)
            page = view(proof, number, label=mode + "-" + label + "-management")
            assert page.owner_user_id == journal.binding.owner_user_id
            assert len(page.items) == 1
            item = page.items[0]
            assert item.operation_id == journal.binding.operation_id
            assert item.held_usd_nano == journal.held_usd_nano
            assert item.assessed_usd_nano == journal.assessed_usd_nano
            assert item.actual_usd_nano == journal.actual_usd_nano
            assessment = journal.budget_assessment
            assert item.original_assessed_usd_nano == (
                None if assessment is None else assessment.assessed_usd_nano
            )
            assert item.budget_assessed_at == (
                None if assessment is None else assessment.assessed_at
            )
            if label == "retained-actual-unposted":
                assert item.money_status == "posting_pending"
                assert item.verified_usd_nano == 40
            elif journal.money is not None:
                assert item.money_status == "posted"
            elif assessment is not None:
                assert item.money_status == "budget_assessed"
                assert item.actual_usd_nano is None
            else:
                assert item.money_status == (
                    "not_dispatched" if journal.state == "reserved" else "unknown"
                )
            assert readback(proof, mode + "-" + label + "-unchanged") == before
            decisions.append(
                {
                    "mode": mode,
                    "state": label,
                    "ready": expected,
                    "management": item.model_dump(mode="json"),
                }
            )

        q = journal.binding.supplier_quote.model_dump(mode="json")
        web = {
            "provider_permission": journal.binding.provider_permission.model_dump(
                mode="json"
            ),
            "search_quote": q,
            "extract_quote": q,
        }
        policy_sql = "SELECT gmi.official_web_policy_reservations("

        def policy_query(value: dict[str, Any]) -> str:
            return (
                policy_sql
                + f"convert_from({byte_sql(encoded(value).encode())},'UTF8')::jsonb)"
            )

        reservations = json.loads(
            proof.run(mode + "-exact-quote", policy_query(web), owner=number)
        )
        assert isinstance(attempt.execution_budget, AutomaticProductBudget)
        assert reservations == [
            r.model_dump(mode="json")
            for r in attempt.execution_budget.source_reservations
        ]
        if mode == "snapshot":
            malformed = json.loads(encoded(web))
            malformed["search_quote"]["budget_accounting"] = None
            proof.run(
                "explicit-null-policy-refused",
                policy_query(malformed),
                owner=number,
                error="Web supplier quote unavailable",
            )

        change("register", journal)
        ready(False, "registered-only")
        change("dispatch", journal.dispatch(datetime.now(UTC)))
        request = journal.binding.request
        assert isinstance(request, OfficialWebSearch)
        raw = encoded(
            {
                "query": request.query,
                "request_id": "readiness-" + mode,
                "usage": {"credits": 1},
                "results": [],
            }
        ).encode()
        change(
            "observe",
            journal.observe(
                WebResponseObservation(
                    status_code=200,
                    received_bytes=len(raw),
                    body_complete=True,
                    elapsed_ms=1,
                    receipt=observe_web_response(raw, 262144),
                )
                if mode != "permission"
                else WebObservation(
                    status_code=403, received_bytes=0, body_complete=False, elapsed_ms=1
                ),
                datetime.now(UTC),
            ),
        )
        if mode == "snapshot":
            change(
                "project",
                journal.project(
                    project_web_search(raw, request, datetime.now(UTC)),
                    datetime.now(UTC),
                ),
            )
        else:
            change(
                "fail",
                journal.fail(
                    "web_permission"
                    if mode == "permission"
                    else "web_response_invalid",
                    datetime.now(UTC),
                ),
            )
        ready(False, "unknown-money")
        if mode not in {"legacy", "permission"}:
            assert journal.dispatched_at is not None
            raw_log = encoded(
                {
                    "request_id": "independent-log",
                    "count": 1,
                    "logs": [
                        {
                            "request_id": "readiness-" + mode,
                            "endpoint": "search",
                            "depth": "basic",
                            "timestamp": journal.dispatched_at.isoformat(),
                            "credits": 1,
                        }
                    ],
                }
            ).encode()
            verified = verify_official_web_credit_log(
                journal,
                raw_log,
                authenticated_account_sha256=q["account_sha256"],
                retrieved_at=datetime.now(UTC),
            )
            change(
                "credits", journal.verify_credits(verified.evidence, datetime.now(UTC))
            )
            ready(False, "credits-only")
            assessment = prepare_web_budget_assessment(
                journal, verified, now=datetime.now(UTC)
            )
            change(
                "assessment", journal.assess_budget(assessment, assessment.assessed_at)
            )
            ready(mode != "permission", "assessed-actual-unknown")
            if mode != "permission":
                payload = proof.run(
                    mode + "-owned-evidence-recapture",
                    "SELECT encode(gmi.read_official_web_event_input_internal("
                    f"'{journal.binding.owner_user_id}','{journal.binding.attempt_id}'),'hex')",
                    owner=number,
                )
                assert json.loads(bytes.fromhex(payload))["records"] == []
                metadata = proof.run(
                    mode + "-saved-metadata",
                    "SELECT gmi.saved_event_web_metadata_internal("
                    f"'{journal.binding.owner_user_id}','{journal.binding.attempt_id}')",
                    owner=number,
                )
                assert json.loads(metadata) == [
                    SavedEventWeb.capture(journal).model_dump(mode="json")
                ]
                assert journal.money is None
                assert journal.assessed_usd_nano == q["reserve_usd_nano"]

        receipt = WebMoneyEvidence(
            binding_sha256=journal.binding.sha256,
            actual_usd_nano=40,
            evidence_sha256="9" * 64,
            verified_at=datetime.now(UTC),
        )
        proof.run(mode + "-retain-actual", retain_sql(journal, receipt), owner=number)
        ready(False, "retained-actual-unposted")
        before = readback(proof, mode + "-before-actual-post")
        actual = journal.verify_money(receipt, datetime.now(UTC))
        query, _ = statement(attempt, revision, actual, "money")
        proof.run(
            mode + "-post-rollback",
            query + ROLLBACK,
            owner=number,
            error="synthetic rollback",
        )
        assert readback(proof, mode + "-rollback-unchanged") == before
        change("money", actual)
        ready(mode != "permission", "actual-posted")
        assert journal.actual_usd_nano == 40 and journal.assessed_usd_nano == 0
        assert (journal.budget_assessment is None) == (mode in {"legacy", "permission"})

    final = readback(proof, "independent-final-counters")
    assert final["control"]["assessed_units"] == 0
    assert final["control"]["spent_units"] == 101 + 4 * 40
    assert final["control"]["held_units"] == 75
    return {
        "passed": True,
        "operations": len(proof.calls),
        "decisions": decisions,
        "snapshot": final,
        "whole_worker_or_production": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    proof = Proof(args.container, args.output / "progress.json")
    proof.check_container()
    try:
        result = verify(proof)
        (args.output / "readback.json").write_text(
            json.dumps(result, indent=2), encoding="utf-8"
        )
        print(json.dumps({k: v for k, v in result.items() if k != "snapshot"}))
    finally:
        (args.output / "operations.json").write_text(
            json.dumps(proof.calls, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()

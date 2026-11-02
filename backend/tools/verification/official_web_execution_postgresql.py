"""Networkless binding/day custody proof with synthetic account and job parents.

Actual successor bodies run in PostgreSQL. This is not whole-start/checkpoint,
current supplier credits, full worker, real fees or production acceptance.
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_schema as journal_sql,
)
from game_market_intel.storage.postgresql import (
    official_web_collection_values as journal_values,
)
from game_market_intel.storage.postgresql import official_web_product as product_sql
from game_market_intel.storage.postgresql import (
    official_web_product_guard as source_guard,
)
from tools.verification.commercial_admission_postgresql import FIXTURE, value_sql
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_target_postgresql import bytea
from tools.verification.official_web_admission_postgresql import (
    current_policy,
    sample,
    setup,
)
from tools.verification.official_web_admission_postgresql import (
    definitions as admission_definitions,
)
from tools.verification.official_web_collection_postgresql import initial

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product
    from test_official_web_execution_rules import PREDECESSORS
else:
    from tests.unit.test_automatic_official_web_planning import product
    from tests.unit.test_official_web_execution_rules import PREDECESSORS

# Fixed synthetic fixtures only.
# ruff: noqa: E501


def definitions() -> tuple[tuple[str, str], ...]:
    # start() remains definition-tested only: its full checkpoint successor is open.
    execution = tuple(
        (signature, transform(previous))
        for signature, transform, previous in PREDECESSORS
        if not signature.startswith("start_product_job(")
    )
    return (
        *admission_definitions(),
        (journal_values.VALIDATE_SIGNATURE, journal_values.VALIDATE),
        (product_sql.RECEIPT_SIGNATURE, product_sql.RECEIPT),
        (source_guard.SIGNATURE, source_guard.VALIDATE),
        *execution,
    )


def context(now: datetime) -> str:
    return f"""
SET LOCAL app.password_session_id='{identity(20)}';
SET LOCAL app.password_credential_digest='{"c" * 64}';
SET LOCAL app.password_policy_version='synthetic';
SET LOCAL app.password_deadline='{(now + timedelta(hours=1)).isoformat()}';
SET LOCAL app.product_job_worker='{identity(30)}';
SET LOCAL app.product_job_fence='1';
"""


def parents(plan: AutomaticResearchPlan, quote: dict[str, Any]) -> str:
    return (
        setup(plan)
        + f"""
DELETE FROM gmi.application_sessions; DELETE FROM gmi.product_jobs;
INSERT INTO gmi.application_sessions VALUES('{plan.owner_user_id}','{identity(20)}',NULL,
clock_timestamp()+interval '1 hour',clock_timestamp()+interval '8 hours');
INSERT INTO gmi.product_jobs VALUES('{plan.owner_user_id}','{plan.attempt_id}','report','processing',
NULL,NULL,true,NULL,clock_timestamp()+interval '1 minute','{plan.request_sha256}',
'{identity(30)}',1,'{identity(20)}',decode('{"c" * 64}','hex'),'synthetic',
{bytea(quote)},encode(sha256({bytea(quote)}),'hex'),{plan.deadline_seconds},
'{plan.deadline_at.isoformat()}',NULL,NULL);
"""
    )


def install(proof: Proof) -> None:
    proof.check_container()
    proof.run(
        "synthetic-account-job-parents",
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE ROLE gmi_authenticated_runtime NOLOGIN;"
        + FIXTURE
        + """
CREATE TABLE gmi.competition_collection_control_events(owner_user_id uuid,revision integer,
    enabled boolean,plan jsonb,receipts jsonb);
ALTER TABLE gmi.daily_product_attempts ADD COLUMN created_at timestamptz;
CREATE TABLE gmi.daily_product_events(action text CONSTRAINT daily_product_events_action_check
    CHECK(action IN('reserve')));
""",
        role="postgres",
    )
    bodies = definitions()
    # The real journal tables bind exact canonical bytes to one existing parent.
    proof.run(
        "private-definitions-and-source-guard",
        "\n".join(body for _, body in bodies)
        + journal_sql.DDL
        + product_sql.EVENT_DDL
        + """
CREATE TRIGGER competition_product_budget_guard
    BEFORE INSERT OR UPDATE ON gmi.daily_product_attempts FOR EACH ROW
    EXECUTE FUNCTION gmi.competition_product_budget_guard();
"""
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in bodies
        ),
    )


def binding_cases(
    proof: Proof,
) -> tuple[dict[str, Any], AutomaticResearchPlan, ProductAttempt]:
    results = []
    last_plan = last_product = None
    for number, (version, ongoing, included, translated) in enumerate(
        (
            (7, False, False, False),
            (8, True, False, True),
            (9, False, False, True),
            (9, True, True, False),
        ),
        start=101,
    ):
        policy = current_policy(
            comparisons=3, ongoing=ongoing, included=included, version=version
        )
        plan, _, _ = sample(policy, translated=translated)
        plan = plan.model_copy(update=dict(attempt_id=UUID(int=number)))
        from game_market_intel.product_job_quotes import ProductJobQuote

        quote = ProductJobQuote.automatic(plan).model_dump(mode="json")
        proof.run(f"v{version}-parents-{number}", parents(plan, quote), owner=1)
        ctx = context(plan.created_at)
        bind = f"SELECT gmi.bind_automatic_research_plan('{plan.owner_user_id}',{bytea(plan.model_dump(mode='json'))})"
        if version == 9:
            changes = (
                ("worker", f"SET LOCAL app.product_job_worker='{identity(99)}';"),
                ("fence", "SET LOCAL app.product_job_fence='2';"),
                ("session", f"SET LOCAL app.password_session_id='{identity(99)}';"),
                (
                    "coverage",
                    f"SET LOCAL app.password_deadline='{(plan.created_at + timedelta(seconds=1)).isoformat()}';",
                ),
                (
                    "lease",
                    "UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second';",
                ),
                (
                    "cancel",
                    "UPDATE gmi.product_jobs SET cancellation_requested_at=clock_timestamp();",
                ),
                ("eligibility", "UPDATE gmi.research_cost_owners SET eligible=false;"),
            )
            for label, change in changes:
                proof.run(
                    f"v9-{number}-reject-{label}",
                    ctx + change + bind,
                    owner=1,
                    error="P0001",
                )
        assert (
            proof.run(f"v{version}-bind-{number}", ctx + bind, owner=1) == plan.sha256
        )
        assert (
            proof.run(f"v{version}-replay-{number}", ctx + bind, owner=1) == plan.sha256
        )
        changed = plan.model_dump(mode="json") | dict(selected_object_sha256="e" * 64)
        proof.run(
            f"v{version}-refuse-changed-replay-{number}",
            ctx
            + f"SELECT gmi.bind_automatic_research_plan('{plan.owner_user_id}',{bytea(changed)})",
            owner=1,
            error="P0001",
        )
        value = product(plan)
        raw = value.model_dump(mode="json")
        proof.run(
            f"v{version}-persist-explicit-day-{number}",
            f"INSERT INTO gmi.daily_product_attempts VALUES('{plan.owner_user_id}','{plan.attempt_id}',{value_sql(raw)},'{plan.created_at.isoformat()}')",
            owner=1,
        )
        saved = json.loads(
            proof.run(
                f"v{version}-independent-day-{number}",
                f"SELECT jsonb_build_object('plan',p.plan,'state',d.state,'deadline',gmi.daily_product_deadline(d.state))"
                f" FROM gmi.automatic_research_plans p JOIN gmi.daily_product_attempts d USING(owner_user_id,attempt_id)"
                f" WHERE p.attempt_id='{plan.attempt_id}'",
            )
        )
        assert saved["plan"] == plan.model_dump(mode="json")
        read = ProductAttempt.model_validate_json(json.dumps(saved["state"]))
        assert read == value
        assert datetime.fromisoformat(saved["deadline"]) == value.expires_at
        usage = DailyUsage.from_attempts(value.owner_user_id, value.window, (read,))
        assert usage.held_units == plan.reserved_usd_nano
        assert (
            usage.reserved_attempts == 1
            and usage.paid_attempts == usage.successful_reports == 0
        )
        results.append(
            dict(
                version=version,
                ongoing=ongoing,
                included=included,
                translated=translated,
                held=usage.held_units,
                source_charges=len(read.source_charges),
                paid_attempts=usage.paid_attempts,
                successful_reports=usage.successful_reports,
            )
        )
        last_plan, last_product = plan, value
    assert last_plan is not None and last_product is not None
    return (
        dict(binding_and_persisted_day_cases=results, request_guard_refusals=18),
        last_plan,
        last_product,
    )


def malformed_days(proof: Proof, value: ProductAttempt) -> int:
    original = value.model_dump(mode="json")
    variants: list[tuple[str, dict[str, Any]]] = []
    for field in ("source_charges",):
        bad = deepcopy(original)
        del bad[field]
        variants.append(("missing-" + field, bad))
    for label, charges in (
        ("empty", []),
        ("reordered", original["source_charges"][::-1]),
        ("duplicate", [original["source_charges"][0]] * 2),
    ):
        variants.append((label, original | dict(source_charges=charges)))
    for field in ("receipt", "cancelled_at", "reservation"):
        bad = deepcopy(original)
        del bad["source_charges"][0][field]
        variants.append(("missing-charge-" + field, bad))
    bad = deepcopy(original)
    bad["source_charges"][0]["reservation"]["reserved_units"] = 1
    variants.append(("forged-reservation", bad))
    bad = deepcopy(original)
    bad["closed_at"] = datetime.now(UTC).isoformat()
    variants.append(("closed-without-release", bad))
    bad = deepcopy(original)
    bad["result"] = {"verified_at": datetime.now(UTC).isoformat()}
    variants.append(("verified-with-unresolved-zero", bad))
    bad = deepcopy(original)
    bad["execution_budget"]["source_reservations"][0]["reserved_units"] = 1
    variants.append(("immutable-budget", bad))
    for label, bad in variants:
        proof.run(
            "reject-day-" + label,
            f"UPDATE gmi.daily_product_attempts SET state={value_sql(bad)} WHERE attempt_id='{value.attempt_id}'",
            error="P0001",
        )
    legacy = dict(original, execution_budget={"version": "automatic-product-v5"})
    proof.run(
        "legacy-reject-new-charges",
        f"SELECT gmi.validate_official_web_product_sources({value_sql(legacy)})",
        error="P0001",
    )
    # Genuine undispatched closure can cancel the two unused holds. It is not a
    # report result or actual supplier-money verification.
    closed = deepcopy(original)
    now = datetime.now(UTC).isoformat()
    closed["closed_at"] = now
    for row in closed["source_charges"]:
        row["cancelled_at"] = now
    proof.run(
        "known-unused-source-closure",
        f"SAVEPOINT closure; UPDATE gmi.daily_product_attempts SET state={value_sql(closed)} WHERE attempt_id='{value.attempt_id}'; ROLLBACK TO SAVEPOINT closure",
    )
    return len(variants) + 1


def save_journal(journal: OfficialWebCollectionRecord) -> str:
    b = journal.binding
    raw = journal.model_dump(mode="json")
    return f"""
INSERT INTO gmi.official_web_collection_records VALUES(
'{b.operation_id}','{b.owner_user_id}','{b.attempt_id}','{b.sha256}',{journal.revision},{bytea(raw)},{value_sql(raw)})
ON CONFLICT(operation_id) DO UPDATE SET revision=EXCLUDED.revision,content=EXCLUDED.content,record=EXCLUDED.record;
"""


def custody_cases(
    proof: Proof, plan: AutomaticResearchPlan, value: ProductAttempt
) -> dict[str, Any]:
    assert plan.policy.official_web is not None
    template = initial(1)
    moment = datetime.now(UTC)
    binding = template.binding.model_validate(
        {
            **template.binding.model_dump(),
            "attempt_id": plan.attempt_id,
            "request_sha256": plan.request_sha256,
            "parent_execution_sha256": plan.sha256,
            "policy_sha256": plan.policy.sha256,
            "created_at": moment,
            "deadline_at": plan.deadline_at,
            "provider_permission": plan.collection_permission("official_web_provider"),
            "supplier_quote": plan.policy.official_web.search_quote.model_dump(),
        }
    )
    journal = OfficialWebCollectionRecord(
        binding=binding, revision=1, state="reserved", updated_at=moment
    )
    updated = apply_official_web_journal(
        value, journal, policy_sha256=plan.policy.sha256, now=moment
    )
    state = updated.model_dump(mode="json")
    update = f"UPDATE gmi.daily_product_attempts SET state={value_sql(state)} WHERE attempt_id='{value.attempt_id}'"
    proof.run("receipt-without-journal-refused", update, error="P0001")
    proof.run("persist-owned-journal-and-receipt", save_journal(journal) + update)
    proof.run(
        "registered-journal-cannot-disappear",
        f"UPDATE gmi.daily_product_attempts SET state={value_sql(value.model_dump(mode='json'))} WHERE attempt_id='{value.attempt_id}'",
        error="P0001",
    )
    forged = deepcopy(state)
    forged["source_charges"][0]["receipt"]["journal_sha256"] = "f" * 64
    proof.run(
        "forged-receipt-refused",
        f"UPDATE gmi.daily_product_attempts SET state={value_sql(forged)} WHERE attempt_id='{value.attempt_id}'",
        error="P0001",
    )
    duplicate = journal.model_validate(
        {
            **journal.model_dump(),
            "binding": {**binding.model_dump(), "operation_id": UUID(int=9001)},
        }
    )
    proof.run(
        "duplicate-source-custody-refused",
        save_journal(duplicate) + update,
        error="P0001",
    )
    # An actual dispatched failure keeps unknown money, even with a zero hold.
    sent = journal.dispatch(datetime.now(UTC))
    after = apply_official_web_journal(
        updated, sent, policy_sha256=plan.policy.sha256, now=datetime.now(UTC)
    )
    failed = sent.fail("web_upstream", datetime.now(UTC))
    after = apply_official_web_journal(
        after, failed, policy_sha256=plan.policy.sha256, now=datetime.now(UTC)
    )
    current = after.model_dump(mode="json")
    proof.run(
        "failed-source-keeps-unknown",
        save_journal(failed)
        + f"UPDATE gmi.daily_product_attempts SET state={value_sql(current)} WHERE attempt_id='{value.attempt_id}'",
    )
    asserted = deepcopy(current)
    asserted["result"] = {"verified_at": datetime.now(UTC).isoformat()}
    # Resolve the other (never registered) source so the registered unknown is
    # independently responsible for refusal.
    closed = datetime.now(UTC).isoformat()
    asserted["closed_at"] = closed
    asserted["source_charges"][1]["cancelled_at"] = closed
    proof.run(
        "unknown-money-cannot-verify-result",
        f"UPDATE gmi.daily_product_attempts SET state={value_sql(asserted)} WHERE attempt_id='{value.attempt_id}'",
        error="P0001",
    )
    raw = json.loads(
        proof.run(
            "independent-retained-journal-and-day",
            f"SELECT jsonb_build_object('state',d.state,'journal',r.record) FROM gmi.daily_product_attempts d"
            f" JOIN gmi.official_web_collection_records r USING(owner_user_id,attempt_id) WHERE d.attempt_id='{value.attempt_id}'",
        )
    )
    read = ProductAttempt.model_validate_json(json.dumps(raw["state"]))
    kept = OfficialWebCollectionRecord.model_validate_json(json.dumps(raw["journal"]))
    assert read == after and kept == failed and kept.money is None
    assert read.source_charges[0].dispatched and not read.source_charges[0].resolved
    assert read.source_charges[0].reservation.reserved_units == 0
    usage = DailyUsage.from_attempts(read.owner_user_id, read.window, (read,))
    assert usage.paid_attempts == 1 and usage.successful_reports == 0
    return dict(
        custody_refusals=5,
        retained_unknown=True,
        zero_quote_is_not_settlement=True,
        derived_paid_attempts=usage.paid_attempts,
        derived_successful_reports=usage.successful_reports,
    )


def catalog(proof: Proof) -> int:
    actual = json.loads(
        proof.run(
            "independent-catalog",
            """SELECT jsonb_object_agg(p.oid::regprocedure::text,jsonb_build_object(
            'body',p.prosrc,'public',EXISTS(SELECT 1 FROM aclexplode(p.proacl) a
                WHERE a.grantee=0 AND a.privilege_type='EXECUTE'),
            'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')))
        FROM pg_proc p WHERE p.pronamespace='gmi'::regnamespace""",
        )
    )
    for signature, body in definitions():
        observed = actual["gmi." + signature]
        assert observed["body"] in body
        assert not observed["public"] and not observed["runtime"]
    return len(definitions())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("A new evidence file in an existing directory is required.")
    args.output.write_text('{"status":"prepared"}', encoding="utf-8")
    proof = Proof(args.container, args.output)
    install(proof)
    result, plan, value = binding_cases(proof)
    result["malformed_day_refusals"] = malformed_days(proof, value)
    result.update(custody_cases(proof, plan, value))
    result["private_function_bodies_readback"] = catalog(proof)
    result["limits"] = (
        "Synthetic auth/job/day parents; no whole start/checkpoint, supplier, shared money posting, worker or production proof."
    )
    args.output.write_text(
        json.dumps(dict(status="passed", result=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

"""Networkless mixed C fees over actual custody, queue, risk and lease guards.

Login issuance, original admission/checkpoint validation, ready-ticket acquisition
and typed daily-claim writes are explicit fixture boundaries. No full runtime,
provider call, durable report publication or production acceptance is claimed.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from game_market_intel.daily_product_usage import (
    DailyUsage,
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.event_evidence import EVENT_EXCERPT
from game_market_intel.research_reports.event_model_scope import EventModelScope
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.news_provider import (
    NewsModelBinding,
    bind_event_models,
)
from game_market_intel.storage.postgresql import (
    commercial_product_compatibility as compatibility,
)
from game_market_intel.storage.postgresql import daily_product_operation_schema as links
from game_market_intel.storage.postgresql import event_model_fees as sql
from game_market_intel.storage.postgresql import event_model_steam as steam
from game_market_intel.storage.postgresql import model_execution_schema as executions
from game_market_intel.storage.postgresql import model_queue_schema as queue
from game_market_intel.storage.postgresql import model_risk_schema as risk
from game_market_intel.storage.postgresql import news_model_continuation as continuation
from game_market_intel.storage.postgresql import news_model_cost as fees
from game_market_intel.storage.postgresql import news_model_cost_recovery as recovery
from game_market_intel.storage.postgresql import news_model_execution as receipts
from game_market_intel.storage.postgresql import news_model_lifecycle as lifecycle
from game_market_intel.storage.postgresql import news_model_queue as news_queue
from game_market_intel.storage.postgresql import news_model_records as records
from game_market_intel.storage.postgresql import product_job_execution as jobs
from game_market_intel.storage.postgresql import product_job_phase_model as phase
from tools.verification.event_model_records_postgresql import Fixture
from tools.verification.event_model_records_postgresql import install as install_input
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.official_web_collection_postgresql import byte_sql

# Fixed synthetic fixture SQL; no private user inputs or production authority.
# ruff: noqa: E501


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (links.LOCK_SIGNATURE, links.LOCK),
        (records.SIGNATURE, sql.FRESH),
        (continuation.INPUT_SIGNATURE, sql.RUNNING),
        (continuation.PROGRESS_SIGNATURE, continuation.PROGRESS),
        (
            continuation.KNOWN_SIGNATURE,
            steam.binding(compatibility.news_binding(continuation.KNOWN)),
        ),
        (
            jobs.OPERATION_SIGNATURE,
            continuation.operation(
                news_queue.operation(phase.operation(jobs.OPERATION))
            ),
        ),
        ("model_risk_availability(uuid,bigint)", risk.AVAILABILITY),
        ("guard_model_risk_reservation()", recovery.risk(risk.GUARD)),
        ("guard_model_queue()", recovery.queue(queue.GUARD)),
        (fees.RESERVE_SIGNATURE, sql.RESERVE),
        (lifecycle.SIGNATURE, sql.COMMAND),
        ("model_execution_item(uuid,text,uuid)", receipts.item(executions.ITEM)),
        (
            "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)",
            receipts.record(executions.RECORD),
        ),
        (recovery.CLOSE_SIGNATURE, recovery.CLOSE),
    )


def install(proof: Proof) -> None:
    install_input(proof)
    install_fees(proof)


def install_fees(proof: Proof) -> None:
    proof.run(
        "install-real-fee-queue-risk-and-continuation",
        links.DDL
        + queue.DDL
        + executions.DDL
        + risk.DDL[risk.DDL.index("CREATE TABLE gmi.model_risk_isolations") :]
        + news_queue.DDL
        + receipts.DDL
        + fees.DDL
        + "GRANT SELECT,INSERT,UPDATE ON gmi.model_queue,gmi.model_executions,gmi.model_risk_isolations TO gmi_auth_function_owner;"
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in definitions()
        )
        + fees.TRIGGERS,
        role="postgres",
    )


def json_sql(value: Any) -> str:
    raw = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return f"convert_from({byte_sql(raw)},'UTF8')::jsonb"


def write_attempt(value: ProductAttempt) -> str:
    # Explicit single-account typed fixture with the existing write ordering.
    # Full runtime daily admission remains a separate acceptance boundary.
    state = json_sql(value.model_dump(mode="json"))
    usage = DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))
    return (
        f"UPDATE gmi.daily_product_days SET usage={json_sql(usage.model_dump(mode='json'))} WHERE owner_user_id='{value.owner_user_id}' AND day='{value.window.day}';"
        f"UPDATE gmi.daily_product_attempts SET state={state},revision=revision+1,updated_at=clock_timestamp() WHERE owner_user_id='{value.owner_user_id}' AND attempt_id='{value.attempt_id}';"
        "INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)"
        f" SELECT owner_user_id,attempt_id,revision,'fence',state,updated_at FROM gmi.daily_product_attempts WHERE owner_user_id='{value.owner_user_id}' AND attempt_id='{value.attempt_id}';"
    )


def snapshot(proof: Proof, name: str) -> dict[str, Any]:
    return json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'control',(SELECT to_jsonb(c) FROM gmi.research_cost_control c),"
            "'owner',(SELECT to_jsonb(c) FROM gmi.research_cost_owners c WHERE owner_user_id='00000000-0000-0000-0000-000000000001'),"
            "'fees',(SELECT jsonb_agg(to_jsonb(c)-ARRAY['credential_digest','binding_content']) FROM gmi.news_model_operations c),"
            "'tickets',(SELECT jsonb_agg(to_jsonb(c)-'credential_digest') FROM gmi.model_queue c),"
            "'attempts',(SELECT jsonb_agg(state) FROM gmi.daily_product_attempts),"
            "'receipts',(SELECT count(*) FROM gmi.model_executions),"
            "'web',(SELECT jsonb_agg(encode(content,'hex') ORDER BY operation_id) FROM gmi.official_web_collection_records),"
            "'credits',(SELECT jsonb_agg(record->'credits' ORDER BY operation_id) FROM gmi.official_web_collection_records))",
            role="postgres",
        )
    )


def verify(proof: Proof, *, input_installed: bool = False) -> dict[str, Any]:
    if input_installed:
        install_fees(proof)
    else:
        install(proof)
    f = Fixture(proof)
    f.collect()
    expected = f.expected()
    stamp = datetime.now(UTC)
    operation = UUID(int=988)
    binding = bind_event_models(
        EventModelScope.model_validate_json(json.dumps(expected["scope"])),
        tuple(EVENT_EXCERPT.validate_json(json.dumps(r)) for r in expected["records"]),
        operation_id=operation,
        authorization_reference=expected["authorization_reference"],
        cost=ResearchCostPolicy.model_validate_json(json.dumps(expected["cost"])),
        now=stamp,
    )
    owner, attempt = binding.owner_user_id, binding.attempt_id
    total = binding.reservation_usd_nano
    proof.run(
        "fixture-exact-linked-ready-ticket-and-bounded-model-budget",
        # Source reservations are already settled; unknown credit holds stay intact.
        f"UPDATE gmi.research_cost_control SET policy={json_sql(binding.cost.model_dump(mode='json'))},limit_units={total + 1000};"
        f"UPDATE gmi.research_cost_owners SET limit_units={total + 1000} WHERE owner_user_id='{owner}';"
        f"UPDATE gmi.model_risk_control SET max_held_units={total + 75};"
        f"INSERT INTO gmi.daily_product_operations(owner_user_id,attempt_id,kind,operation_id) VALUES('{owner}','{attempt}','news','{operation}');"
        "INSERT INTO gmi.model_queue(kind,operation_id,owner_user_id,session_id,credential_digest,session_policy,state,deadline)"
        f" SELECT 'news','{operation}',owner_user_id,session_id,credential_digest,session_policy,'ready',clock_timestamp()+interval '330 seconds'"
        f" FROM gmi.product_jobs WHERE owner_user_id='{owner}';",
        role="postgres",
    )
    before = snapshot(proof, "before-model-reservation")
    value = binding.model_dump(mode="json")

    def reserve(v: dict[str, Any]) -> str:
        return f"SELECT gmi.reserve_news_models('{owner}','{operation}',{byte_sql(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode())})"

    for field in (
        "request_sha256",
        "execution_sha256",
        "records_sha256",
        "research_prompt_sha256",
        "review_prompt_sha256",
    ):
        proof.run(
            "reject-" + field,
            f.bound + reserve(value | {field: "0" * 64}),
            owner=1,
            error="differs from saved authority",
        )
    for label, changed in (
        ("legacy-version", value | {"version": "news-model-binding-v1"}),
        ("scope", value | {"scope": value["scope"] | {"checkpoint_sha256": "0" * 64}}),
        ("cost", value | {"cost": value["cost"] | {"extraction_output": 1}}),
        ("owner", value | {"owner_user_id": str(UUID(int=2))}),
    ):
        proof.run(
            "reject-" + label,
            f.bound + reserve(changed),
            owner=1,
            error="differs from saved authority",
        )
    for label, mutation, error in (
        (
            "budget",
            "UPDATE gmi.research_cost_control SET limit_units=held_units+spent_units+1;",
            "fee budget unavailable",
        ),
        (
            "risk",
            "UPDATE gmi.model_risk_control SET max_held_units=1;",
            "risk admission unavailable",
        ),
        (
            "ready",
            "UPDATE gmi.model_queue SET state='waiting';",
            "queue permit unavailable",
        ),
        (
            "owner-risk",
            f"INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,stages,prior_state_sha256,held_units) VALUES('news',gen_random_uuid(),'{owner}',ARRAY['extraction'],repeat('a',64),1);",
            "risk admission unavailable",
        ),
    ):
        proof.run(
            "reject-" + label,
            mutation
            + f"SET LOCAL app.current_user_id='{owner}'; SET LOCAL ROLE gmi_auth_function_owner;"
            + f.bound
            + reserve(value),
            role="postgres",
            error=error,
        )
    assert snapshot(proof, "all-reservation-refusals-rolled-back") == before
    assert (
        proof.run("reserve-original-mixed-operation", f.bound + reserve(value), owner=1)
        == binding.sha256
    )
    reserved = snapshot(proof, "independent-reservation-readback")
    assert reserved["owner"]["held_units"] == before["owner"]["held_units"] + total
    assert reserved["control"]["held_units"] == before["control"]["held_units"] + total
    assert reserved["owner"]["active_count"] == before["owner"]["active_count"] + 1
    assert reserved["tickets"][0]["state"] == "running"
    assert reserved["fees"][0]["binding"] == value
    assert (
        reserved["attempts"] == before["attempts"]
        and reserved["web"] == before["web"]
        and reserved["credits"] == before["credits"]
    )
    return verify_lifecycle(proof, f, binding, before, reserved)


def verify_lifecycle(
    proof: Proof,
    f: Any,
    binding: NewsModelBinding,
    before: dict[str, Any],
    reserved: dict[str, Any],
) -> dict[str, Any]:
    owner, operation = binding.owner_user_id, binding.operation_id
    verify_running_guards(proof, f, binding, reserved)

    def command(
        action: str, stage: str | None = None, amount: int | None = None
    ) -> str:
        selected = "NULL" if stage is None else "'" + stage + "'"
        units = "NULL" if amount is None else str(amount)
        return f"SELECT gmi.news_model_cost_command('{owner}','{operation}','{binding.sha256}','{action}',{selected},{units});"

    proof.run(
        "review-before-research-refused",
        f.bound + command("dispatch", "synthesis"),
        owner=1,
        error="dispatch sequence unavailable",
    )
    proof.run(
        "wrong-worker-before-dispatch",
        f.bound
        + f"SET LOCAL app.product_job_worker='{UUID(int=999)}';"
        + command("dispatch", "extraction"),
        owner=1,
        error="execution lease unavailable",
    )
    proof.run(
        "expired-session-before-dispatch",
        f.bound
        + "SET LOCAL app.synthetic_revoked='true';"
        + command("dispatch", "extraction"),
        owner=1,
        error="authentication unavailable",
    )
    assert snapshot(proof, "dispatch-refusals-preserve-reservation") == reserved
    current = f.attempt
    for stage, amount in (("extraction", 1), ("synthesis", 2)):
        request = ModelRequestBinding(
            operation_id=operation,
            stage=stage,
            model=binding.cost.model,
            request_sha256=("a" if stage == "extraction" else "b") * 64,
        )
        claim = current.claim_bound(
            ProductExecutionBinding(kind="news", request=request), datetime.now(UTC)
        )
        record = f"SELECT gmi.record_model_execution('{owner}','news','{operation}','{stage}',{json_sql(request.model_dump(mode='json'))},"
        proof.run(
            stage + "-atomic-dispatch-and-typed-claim",
            f.bound
            + command("dispatch", stage)
            + record
            + "NULL);"
            + write_attempt(claim),
            owner=1,
        )
        proof.run(stage + "-running-read-without-fresh-630", f.query(0), owner=1)
        proof.run(
            stage + "-duplicate-refused",
            f.bound + command("dispatch", stage),
            owner=1,
            error="dispatch sequence unavailable",
        )
        observation = {
            "binding": request.model_dump(mode="json"),
            "response_id": "resp_synthetic_" + stage,
            "status": "completed",
            "response_sha256": "c" * 64,
        }
        current = claim.settle_bound(
            "news", operation, stage, amount, datetime.now(UTC)
        )
        proof.run(
            stage + "-known-receipt-settlement-and-typed-daily",
            f.bound
            + record
            + json_sql(observation)
            + ");"
            + command("settle", stage, amount)
            + write_attempt(current),
            owner=1,
        )
        proof.run(
            stage + "-identical-settlement-idempotent",
            f.bound + command("settle", stage, amount),
            owner=1,
        )
    proof.run("close-both-known", f.bound + command("close"), owner=1)
    proof.run("close-idempotent", f.bound + command("close"), owner=1)
    after = snapshot(proof, "independent-model-closure-readback")
    assert after["owner"]["held_units"] == before["owner"]["held_units"]
    assert after["control"]["held_units"] == before["control"]["held_units"]
    assert after["owner"]["active_count"] == before["owner"]["active_count"]
    assert after["owner"]["spent_units"] == before["owner"]["spent_units"] + 3
    assert after["control"]["spent_units"] == before["control"]["spent_units"] + 3
    assert after["receipts"] == 2 and after["tickets"][0]["state"] == "finished"
    assert after["web"] == before["web"] and after["credits"] == before["credits"]
    assert after["attempts"][0] == current.model_dump(mode="json")
    assert not current.successful_report
    return {
        "status": "passed",
        "operations": len(proof.calls),
        "refusals": sum(c["expected_error"] is not None for c in proof.calls),
        "scope": "mixed-source native fees, two synthetic receipt stages, typed daily fixtures; no whole-runtime or provider acceptance",
    }


def verify_running_guards(
    proof: Proof, f: Any, binding: NewsModelBinding, reserved: dict[str, Any]
) -> None:
    owner, attempt, operation = (
        binding.owner_user_id,
        binding.attempt_id,
        binding.operation_id,
    )
    call = (
        f"SELECT gmi.news_model_cost_command('{owner}','{operation}','{binding.sha256}'"
    )
    prefix = (
        f"SET LOCAL app.current_user_id='{owner}';SET LOCAL ROLE gmi_auth_function_owner;"
        + f.bound
    )
    proof.run(
        "fresh-input-cannot-select-running-mode",
        f.bound + f"SELECT gmi.require_news_model_input('{owner}','{attempt}',0)",
        owner=1,
        error="News model phase unavailable",
    )
    # Synthetic checkpoint validation accepts this extra diagnostic member.
    # The real validator rejects it earlier; equal excerpts still cannot
    # bypass the independent saved-scope comparison exercised here.
    mutation = """UPDATE gmi.product_jobs SET
        execution_checkpoint_content=gmi.news_binding_canonical(
            convert_from(execution_checkpoint_content,'UTF8')::jsonb||'{"diagnostic":"changed"}'::jsonb,0),
        execution_checkpoint_sha256=encode(sha256(gmi.news_binding_canonical(
            convert_from(execution_checkpoint_content,'UTF8')::jsonb||'{"diagnostic":"changed"}'::jsonb,0)),'hex');"""
    proof.run(
        "same-records-changed-scope-refused",
        mutation + prefix + call + ",'check',NULL,NULL);",
        role="postgres",
        error="saved scope changed",
    )
    proof.run(
        "expired-model-clock-does-not-renew",
        "UPDATE gmi.news_model_operations SET created_at=statement_timestamp()-interval '271 seconds',deadline_at=statement_timestamp()-interval '1 second';"
        + prefix
        + call
        + ",'dispatch','extraction',NULL);",
        role="postgres",
        error="continuation binding unavailable",
    )
    result = proof.run(
        "unknown-dispatch-retains-fee-and-active-risk",
        "SAVEPOINT unknown_case;"
        + f.bound
        + call
        + ",'dispatch','extraction',NULL);"
        + call
        + ",'close',NULL,NULL);"
        + "SELECT jsonb_build_object('fee',(SELECT to_jsonb(n)-ARRAY['credential_digest','binding_content'] FROM gmi.news_model_operations n),"
        + f"'owner',(SELECT to_jsonb(c) FROM gmi.research_cost_owners c WHERE owner_user_id='{owner}'));"
        + "ROLLBACK TO SAVEPOINT unknown_case;",
        owner=1,
    )
    held = json.loads(result.splitlines()[-1])
    assert held["fee"]["closed"] and not held["fee"]["slot_released"]
    assert held["fee"]["extraction_state"] == "dispatched"
    assert held["fee"]["extraction_spent"] is None
    assert held["fee"]["synthesis_state"] == "released"
    assert held["owner"]["held_units"] == reserved["owner"][
        "held_units"
    ] - binding.cost.reserve("synthesis")
    assert held["owner"]["active_count"] == reserved["owner"]["active_count"]
    assert snapshot(proof, "running-guard-branches-preserved") == reserved


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof = Proof(args.container, args.output / "operations.json")
    result = verify(proof)
    (args.output / "summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

"""Atomic commercial journal proof in the existing isolated PostgreSQL fixture.

Synthetic parent keys only: this does not prove future product/session admission,
supplier scheduling, report rendering, provider billing or production adoption.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from typing import Any
from uuid import UUID

from gamalytic_allowance_postgresql import Proof, encoded, identity

from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticCollectionBinding,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.gamalytic_detail import (
    GamalyticDetailRequest,
    project_gamalytic_detail,
)
from game_market_intel.storage.postgresql import gamalytic_allowance_schema as allowance
from game_market_intel.storage.postgresql import gamalytic_collection_schema as journal
from game_market_intel.storage.postgresql.news_binding_values import CANONICAL

ROLLBACK = "; DO $proof$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END; $proof$"


def bytea(value: dict[str, Any]) -> str:
    return "decode('" + encoded(value).encode("utf-8").hex() + "','hex')"


def binding(number: int, policy: str) -> GamalyticCollectionBinding:
    now = datetime.now(UTC)
    deadline = now + timedelta(minutes=10)
    return GamalyticCollectionBinding(
        owner_user_id=UUID(int=number),
        attempt_id=UUID(int=1000 + number),
        operation_id=UUID(int=2000 + number),
        request_sha256="a" * 64,
        parent_execution_sha256="b" * 64,
        policy_sha256="c" * 64,
        identity_sha256="d" * 64,
        request=GamalyticDetailRequest(subject_id="subject-0", steam_app_id=12345),
        permission=CollectionPermission(
            authorization_reference="synthetic-journal-only",
            expires_at=deadline,
            retention_until=None,
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            synthetic=True,
        ),
        supplier_allowance_sha256=policy,
        source_charge="explicitly-included-no-incremental-charge",
        created_at=now - timedelta(seconds=1),
        deadline_at=deadline,
    )


def register_sql(value: GamalyticCollectionBinding) -> str:
    return (
        "SELECT gmi.register_gamalytic_collection_internal("
        f"'{value.owner_user_id}',{bytea(value.model_dump(mode='json'))})"
    )


def command_sql(
    record: GamalyticCollectionRecord,
    action: str,
    payload: dict[str, Any] | None = None,
) -> str:
    data = "NULL" if payload is None else bytea(payload)
    return (
        "SELECT gmi.gamalytic_collection_command_internal("
        f"'{record.binding.owner_user_id}','{record.binding.operation_id}',"
        f"'{record.binding.sha256}',{record.revision},'{action}',{data})"
    )


def read_sql(value: GamalyticCollectionBinding) -> str:
    return (
        "SELECT gmi.read_gamalytic_collection_internal("
        f"'{value.owner_user_id}','{value.operation_id}','{value.sha256}')"
    )


def record(raw: str) -> GamalyticCollectionRecord:
    return GamalyticCollectionRecord.model_validate_json(raw)


def bootstrap(proof: Proof) -> None:
    parents = ",".join(
        f"('{identity(i)}','{identity(i + 1000)}')" for i in range(1, 21)
    )
    signatures = (
        *allowance.FUNCTION_SIGNATURES,
        *journal.FUNCTION_SIGNATURES,
        "news_binding_canonical(jsonb,integer)",
    )
    sql = (
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE ROLE gmi_authenticated_runtime NOLOGIN;"
        "CREATE SCHEMA gmi; GRANT USAGE ON SCHEMA gmi TO "
        "gmi_auth_function_owner,gmi_authenticated_runtime;"
        "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;"
        "CREATE TABLE gmi.automatic_research_plans(owner_user_id uuid,"
        "attempt_id uuid,PRIMARY KEY(owner_user_id,attempt_id));"
        f"INSERT INTO gmi.automatic_research_plans VALUES {parents};"
        + allowance.DDL
        + CANONICAL
        + allowance.CONFIGURE
        + allowance.RESERVE
        + allowance.COMMAND
        + journal.DDL
        + journal.READ
        + journal.REGISTER
        + journal.COMMAND
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            for name in signatures
        )
        + ";".join((*allowance.security_statements(), *journal.security_statements()))
        + ";REVOKE ALL ON FUNCTION "
        "gmi.news_binding_canonical(jsonb,integer) FROM PUBLIC;"
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;"
    )
    proof.run("install-private-synthetic-journal", sql, role="postgres")


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bootstrap(proof)
    policy = proof.configure(1, True, 2)
    first = binding(1, policy)

    def start(value: GamalyticCollectionBinding) -> GamalyticCollectionRecord:
        return record(
            proof.run("register", register_sql(value), owner=value.owner_user_id.int)
        )

    def run(
        value: GamalyticCollectionRecord,
        action: str,
        payload: dict[str, Any] | None = None,
    ) -> GamalyticCollectionRecord:
        result = record(
            proof.run(
                action,
                command_sql(value, action, payload),
                owner=value.binding.owner_user_id.int,
            )
        )
        assert result.binding == value.binding
        assert result.revision == value.revision + 1
        return result

    def read(value: GamalyticCollectionBinding) -> GamalyticCollectionRecord:
        return record(
            proof.run("owned-reopen", read_sql(value), owner=value.owner_user_id.int)
        )

    initial = start(first)
    assert initial.allowance.state == "reserved"
    assert start(first) == initial
    proof.run("register-wrong-owner", register_sql(first), owner=2, error="P0001")
    proof.run("read-wrong-owner", read_sql(first), owner=2, error="P0001")
    proof.run(
        "runtime-cannot-register",
        register_sql(first),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "runtime-cannot-read",
        read_sql(first),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "runtime-has-no-table-access",
        "SELECT * FROM gmi.gamalytic_collection_records",
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "dispatch-transaction-rollback",
        command_sql(initial, "dispatch") + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert read(first) == initial
    dispatched = run(initial, "dispatch")
    proof.run(
        "duplicate-dispatch",
        command_sql(initial, "dispatch"),
        owner=1,
        error="P0001",
    )
    body = b'{"steamId":"12345","name":"Synthetic","itemType":"game","copiesSold":123}'
    observed_payload = {
        "status_code": 200,
        "received_bytes": len(body),
        "body_complete": True,
        "elapsed_ms": 25,
    }
    proof.run(
        "observe-transaction-rollback",
        command_sql(dispatched, "observe", observed_payload) + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert read(first) == dispatched
    observed = run(dispatched, "observe", observed_payload)
    assert observed.allowance.state == "finished"
    assert observed.receipt.state == "returned"
    snapshot = project_gamalytic_detail(body, first.request, datetime.now(UTC))
    payload = snapshot.model_dump(mode="json")
    malformed = (
        ("duplicate-field", {**payload, "estimates": payload["estimates"] * 2}),
        ("missing-field", {k: v for k, v in payload.items() if k != "omissions"}),
        ("wrong-unit", {**payload, "monetary_currency": "USD"}),
    )
    for label, invalid in malformed:
        proof.run(
            label,
            command_sql(observed, "publish", invalid),
            owner=1,
            error="P0001",
        )
    assert read(first) == observed
    proof.run(
        "publish-transaction-rollback",
        command_sql(observed, "publish", payload) + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert read(first) == observed
    published = run(observed, "publish", payload)
    assert published.snapshot == snapshot
    assert published.allowance == observed.allowance
    assert start(first) == published
    assert read(first) == published
    proof.run(
        "terminal-no-republication",
        command_sql(published, "publish", payload),
        owner=1,
        error="P0001",
    )

    second = run(start(binding(2, policy)), "dispatch")
    second = run(
        second,
        "observe",
        {**observed_payload, "status_code": 503, "body_complete": False},
    )
    second = run(second, "fail", {"reason": "gamalytic_upstream"})
    assert second.receipt.spent_usd_nano == 0
    assert second.allowance.state == "finished" and second.snapshot is None
    denied_binding = binding(3, policy)
    denied = start(denied_binding)
    assert denied.allowance.state == "denied"
    assert denied.receipt.outcome is not None
    assert denied.receipt.outcome.kind == "allowance_omission"
    assert denied.receipt.dispatched_request_units == 0
    assert denied.receipt.unavailable_request_units == 0
    proof.run(
        "denial-cannot-dispatch",
        command_sql(denied, "dispatch"),
        owner=3,
        error="P0001",
    )

    policy = proof.configure(2, True, 10)
    assert start(denied_binding) == denied
    missing = binding(4, policy)
    proof.run(
        "register-transaction-rollback",
        register_sql(missing) + ROLLBACK,
        owner=4,
        error="synthetic rollback",
    )
    assert (
        proof.run(
            "rollback-created-no-half-record",
            f"SELECT (SELECT count(*) FROM gmi.gamalytic_allowance_requests "
            f"WHERE operation_id='{missing.operation_id}') + "
            f"(SELECT count(*) FROM gmi.gamalytic_collection_records "
            f"WHERE operation_id='{missing.operation_id}') + "
            f"(SELECT count(*) FROM gmi.gamalytic_collection_events "
            f"WHERE operation_id='{missing.operation_id}')",
            role="postgres",
        )
        == "0"
    )

    hard = run(start(binding(5, policy)), "dispatch")
    hard = run(hard, "observe", {**observed_payload, "status_code": 403})
    proof.run(
        "hard-source-rejection-remains-hard",
        command_sql(hard, "fail", {"reason": "gamalytic_response_invalid"}),
        owner=5,
        error="P0001",
    )
    assert read(hard.binding) == hard
    transport = run(start(binding(6, policy)), "dispatch")
    transport = run(transport, "transport_failed", {"reason": "gamalytic_timeout"})
    assert transport.allowance.state == "finished"
    assert transport.receipt.outcome is not None
    assert transport.receipt.outcome.kind == "transport_failure"
    proof.run(
        "transport-not-a-quota-refund",
        command_sql(transport, "release", {"reason": "source_wait_expired"}),
        owner=6,
        error="P0001",
    )

    racing = start(binding(7, policy))
    barrier = Barrier(2)

    def contender(action: str) -> str:
        barrier.wait(timeout=5)
        payload = {"reason": "source_wait_expired"} if action == "release" else None
        return proof.run(
            "dispatch-release-race-" + action,
            command_sql(racing, action, payload),
            owner=7,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(contender, ("dispatch", "release")))
    assert sum(bool(value) for value in results) == 1
    winner = record(next(value for value in results if value))
    assert read(racing.binding) == winner
    assert winner.receipt.state == winner.allowance.state
    assert winner.revision == 2

    unconfirmed = run(start(binding(8, policy)), "dispatch")
    assert read(unconfirmed.binding) == unconfirmed
    assert start(unconfirmed.binding) == unconfirmed
    pending = start(binding(9, policy))
    proof.configure(3, False, 10)
    proof.run(
        "disabled-new-dispatch",
        command_sql(pending, "dispatch"),
        owner=9,
        error="P0001",
    )
    assert read(pending.binding) == pending
    released = run(pending, "release", {"reason": "source_wait_expired"})
    assert released.allowance.state == "released"
    assert read(first) == published

    raw = json.loads(
        proof.run(
            "independent-journal-quota-and-audit",
            """SELECT jsonb_build_object(
                'at',clock_timestamp(),
                'records',(SELECT jsonb_agg(jsonb_build_object(
                    'version','gamalytic-collection-record-v1','binding',r.binding,
                    'revision',r.revision,'receipt',r.receipt,'allowance',to_jsonb(a),
                    'snapshot',r.snapshot) ORDER BY r.operation_id)
                    FROM gmi.gamalytic_collection_records r
                    JOIN gmi.gamalytic_allowance_requests a USING(operation_id)),
                'events',(SELECT jsonb_agg(to_jsonb(e) ORDER BY operation_id,revision)
                    FROM gmi.gamalytic_collection_events e),
                'unmatched',(SELECT count(*) FROM gmi.gamalytic_allowance_requests a
                    LEFT JOIN gmi.gamalytic_collection_records r USING(operation_id)
                    WHERE r.operation_id IS NULL),
                'occupied',(SELECT count(*) FROM gmi.gamalytic_allowance_requests
                    WHERE state IN('reserved','dispatched') OR
                    (state='finished' AND
                        closed_at>clock_timestamp()-interval '24 hours')),
                'rls',(SELECT bool_and(relrowsecurity AND relforcerowsecurity)
                    FROM pg_class WHERE relnamespace='gmi'::regnamespace
                    AND relkind='r' AND relname LIKE 'gamalytic_%'),
                'public_execute',(SELECT bool_or(has_function_privilege(
                    'gmi_authenticated_runtime',oid,'EXECUTE'))
                    FROM pg_proc WHERE pronamespace='gmi'::regnamespace)
            )""",
            role="postgres",
        )
    )
    assert isinstance(raw, dict)
    rows = [
        GamalyticCollectionRecord.model_validate_json(json.dumps(r))
        for r in raw["records"]
    ]
    assert len(rows) == 8 and raw["unmatched"] == 0
    assert raw["rls"] and not raw["public_execute"]
    now = datetime.fromisoformat(raw["at"])
    assert raw["occupied"] == sum(row.allowance.occupies(now) for row in rows)
    for row in rows:
        events = [
            e
            for e in raw["events"]
            if e["operation_id"] == str(row.binding.operation_id)
        ]
        assert [e["revision"] for e in events] == list(range(1, row.revision + 1))
        history = [
            GamalyticCollectionRecord.model_validate_json(
                json.dumps(
                    {
                        **row.model_dump(mode="json"),
                        "revision": event["revision"],
                        "receipt": event["receipt"],
                        "allowance": event["allowance"],
                        "snapshot": row.snapshot.model_dump(mode="json")
                        if event["action"] == "publish" and row.snapshot is not None
                        else None,
                    }
                )
            )
            for event in events
        ]
        assert history[-1] == row
    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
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
    print(
        json.dumps(
            {
                "status": "passed",
                "sql_operations": len(proof.calls),
                "records": len(result["records"]),
                "occupied": result["occupied"],
            }
        )
    )


if __name__ == "__main__":
    main()

"""Networkless PostgreSQL proof of private official-web journal transitions.

Synthetic parent keys only: not full worker, budget, supplier or production proof.
Uses the existing task-owned PostgreSQL fixture; never contacts a web supplier.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from typing import Any
from uuid import UUID

from gamalytic_allowance_postgresql import Proof, encoded, identity

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebSupplierQuote,
)
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
)
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import (
    OfficialWebScope,
    OfficialWebSearch,
)
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.postgresql import official_web_collection_schema as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_binding_values import CANONICAL

ROLLBACK = "; DO $$ BEGIN RAISE EXCEPTION 'synthetic rollback'; END $$"


def initial(number: int, *, seconds: float = 600) -> OfficialWebCollectionRecord:
    now = datetime.now(UTC) - timedelta(seconds=10)
    deadline = datetime.now(UTC) + timedelta(seconds=seconds)
    permission = CollectionPermission(
        authorization_reference="synthetic-offline-web-only",
        expires_at=deadline,
        retention_until=None,
        model_text=True,
        model_metrics=False,
        display=True,
        export=True,
        synthetic=True,
    )
    binding = OfficialWebCollectionBinding(
        owner_user_id=UUID(int=number),
        attempt_id=UUID(int=number + 1000),
        request_sha256="1" * 64,
        parent_execution_sha256="2" * 64,
        policy_sha256="3" * 64,
        operation_id=UUID(int=number + 2000),
        session_id=UUID(int=number + 3000),
        worker_id=UUID(int=number + 4000),
        fence=1,
        request=OfficialWebSearch(
            scope=OfficialWebScope(
                subject_id="target",
                game_title="Synthetic Game",
                identity_sha256="a" * 64,
                official_hosts=("studio.example.com",),
                host_binding_sha256="b" * 64,
            )
        ),
        supplier_quote=WebSupplierQuote(
            account_sha256="4" * 64,
            allowance_sha256="5" * 64,
            pricing_evidence_sha256="6" * 64,
            reserve_usd_nano=100,
            charge_basis="bounded-incremental-charge",
            synthetic=True,
        ),
        provider_permission=permission,
        page_permissions=(),
        created_at=now,
        deadline_at=deadline,
    )
    return OfficialWebCollectionRecord(
        binding=binding, revision=1, state="reserved", updated_at=now
    )


def byte_sql(content: bytes) -> str:
    return f"decode('{content.hex()}','hex')"


def register_sql(value: OfficialWebCollectionRecord) -> str:
    return (
        "SELECT encode(gmi.register_official_web_collection_internal("
        f"'{value.binding.owner_user_id}',{byte_sql(canonical(value))}),'hex')"
    )


def command_sql(
    previous: OfficialWebCollectionRecord,
    action: str,
    result: OfficialWebCollectionRecord | dict[str, Any],
) -> str:
    content = (
        canonical(result)
        if isinstance(result, OfficialWebCollectionRecord)
        else encoded(result).encode()
    )
    b = previous.binding
    return (
        "SELECT encode(gmi.official_web_collection_command_internal("
        f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}',{previous.revision},"
        f"'{action}',{byte_sql(content)}),'hex')"
    )


def parse(raw: str) -> OfficialWebCollectionRecord:
    content = bytes.fromhex(raw)
    value = OfficialWebCollectionRecord.model_validate_json(content)
    assert canonical(value) == content
    return value


def bootstrap(proof: Proof) -> None:
    parents = ",".join(
        f"('{identity(i)}','{identity(i + 1000)}')" for i in range(1, 21)
    )
    signatures = (*sql.FUNCTION_SIGNATURES, "news_binding_canonical(jsonb,integer)")
    setup = (
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE ROLE gmi_authenticated_runtime NOLOGIN;"
        "CREATE SCHEMA gmi; GRANT USAGE ON SCHEMA gmi TO "
        "gmi_auth_function_owner,gmi_authenticated_runtime;"
        "CREATE TABLE gmi.automatic_research_plans(owner_user_id uuid,"
        "attempt_id uuid,PRIMARY KEY(owner_user_id,attempt_id));"
        f"INSERT INTO gmi.automatic_research_plans VALUES {parents};"
        + CANONICAL
        + sql.DDL
        + "".join(sql.FUNCTIONS)
        + "".join(
            f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
            for name in signatures
        )
        + ";".join(sql.security_statements())
        + ";REVOKE ALL ON FUNCTION "
        "gmi.news_binding_canonical(jsonb,integer) FROM PUBLIC;"
    )
    proof.run("install-private-web-journal", setup, role="postgres")


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bootstrap(proof)

    def register(value: OfficialWebCollectionRecord) -> OfficialWebCollectionRecord:
        return parse(
            proof.run(
                "register", register_sql(value), owner=value.binding.owner_user_id.int
            )
        )

    def change(
        old: OfficialWebCollectionRecord, action: str, new: OfficialWebCollectionRecord
    ) -> OfficialWebCollectionRecord:
        result = parse(
            proof.run(
                action,
                command_sql(old, action, new),
                owner=old.binding.owner_user_id.int,
            )
        )
        assert result == new
        return result

    def read(value: OfficialWebCollectionRecord) -> OfficialWebCollectionRecord:
        b = value.binding
        statement = (
            "SELECT encode(gmi.read_official_web_collection_internal("
            f"'{b.owner_user_id}','{b.operation_id}','{b.sha256}'),'hex')"
        )
        return parse(proof.run("reopen", statement, owner=b.owner_user_id.int))

    first = initial(1)
    assert register(first) == first
    assert register(first) == first
    proof.run("wrong-owner", register_sql(first), owner=2, error="P0001")
    proof.run(
        "runtime-no-register",
        register_sql(first),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "runtime-no-table",
        "SELECT * FROM gmi.official_web_collection_records",
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run(
        "owner-no-audit-update",
        "UPDATE gmi.official_web_collection_events SET action='fail'",
        owner=1,
        error="42501",
    )
    proof.run(
        "owner-no-delete",
        "DELETE FROM gmi.official_web_collection_records",
        owner=1,
        error="42501",
    )
    proof.run(
        "repeatable-read-refused",
        register_sql(first),
        owner=1,
        isolation="REPEATABLE READ",
        error="P0001",
    )
    sent = first.dispatch(datetime.now(UTC))
    proof.run(
        "dispatch-rollback",
        command_sql(first, "dispatch", sent) + ROLLBACK,
        owner=1,
        error="synthetic rollback",
    )
    assert read(first) == first
    sent = change(first, "dispatch", sent)
    proof.run(
        "duplicate-dispatch",
        command_sql(first, "dispatch", sent),
        owner=1,
        error="P0001",
    )
    assert register(first) == sent  # A reconnect returns state, not a new dispatch.
    bad = sent.model_dump(mode="json")
    bad["binding"]["fence"] += 1
    proof.run(
        "cannot-rebind-fence",
        command_sql(first, "dispatch", bad),
        owner=1,
        error="P0001",
    )
    proof.run(
        "cannot-release-dispatched",
        command_sql(
            sent,
            "release",
            first.release("cancelled_before_dispatch", datetime.now(UTC)),
        ),
        owner=1,
        error="P0001",
    )

    request = sent.binding.request
    assert isinstance(request, OfficialWebSearch)
    snapshot = project_web_search(
        encoded(
            {"query": request.query, "results": [], "usage": {"credits": 0}}
        ).encode(),
        request,
        datetime.now(UTC),
    )
    observed = sent.observe(
        WebObservation(
            status_code=200,
            received_bytes=snapshot.response_bytes,
            body_complete=True,
            elapsed_ms=2,
        ),
        datetime.now(UTC),
    )
    observed = change(sent, "observe", observed)
    assert change(sent, "observe", observed) == observed  # Exact completion replay.
    finished = change(
        observed, "project", observed.project(snapshot, datetime.now(UTC))
    )
    assert finished.held_usd_nano == 100 and finished.held_credits == 1
    assert finished.actual_usd_nano is None
    assert read(finished) == finished
    money = WebMoneyEvidence(
        binding_sha256=first.binding.sha256,
        evidence_sha256="c" * 64,
        actual_usd_nano=150,
        verified_at=datetime.now(UTC),
    )
    paid = change(finished, "money", finished.verify_money(money, datetime.now(UTC)))
    assert (
        paid.exceeded_quote and paid.actual_usd_nano == 150 and paid.held_credits == 1
    )
    assert change(finished, "money", paid) == paid
    credit = WebCreditEvidence(
        binding_sha256=first.binding.sha256,
        evidence_sha256="d" * 64,
        charged_credits=Decimal("0.5"),
        verified_at=datetime.now(UTC),
    )
    settled = change(paid, "credits", paid.verify_credits(credit, datetime.now(UTC)))
    assert settled.revision == 6
    assert settled.held_usd_nano == 0 and settled.held_credits == 0
    assert read(settled).snapshot == snapshot
    bad = settled.model_dump(mode="json")
    bad["money"]["actual_usd_nano"] = 0
    proof.run(
        "cannot-replace-money",
        command_sql(paid, "credits", bad),
        owner=1,
        error="P0001",
    )

    second = register(initial(2))
    failed_send = change(second, "dispatch", second.dispatch(datetime.now(UTC)))
    failed = change(
        failed_send, "fail", failed_send.fail("web_upstream", datetime.now(UTC))
    )
    failed_readback = read(failed)
    assert failed_readback.actual_usd_nano is None
    assert failed_readback.held_usd_nano == 100
    third = register(initial(3))
    released = change(
        third, "release", third.release("cancelled_before_dispatch", datetime.now(UTC))
    )
    assert read(released).actual_usd_nano == 0 and released.held_credits == 0

    racing = initial(4)
    barrier = Barrier(2)

    def race_register() -> str:
        barrier.wait(timeout=5)
        return proof.run("concurrent-register", register_sql(racing), owner=4)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(race_register) for _ in range(2)]
        assert all(parse(f.result()) == racing for f in futures)
    racing_sent = racing.dispatch(datetime.now(UTC))

    def race_dispatch() -> str:
        barrier.wait(timeout=5)
        return proof.run(
            "concurrent-dispatch",
            command_sql(racing, "dispatch", racing_sent),
            owner=4,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(race_dispatch) for _ in range(2)]
        results = [f.result() for f in futures]
    assert sum(bool(result) for result in results) == 1
    assert read(racing) == racing_sent

    expiring = register(initial(5, seconds=2))
    expired_sent = change(expiring, "dispatch", expiring.dispatch(datetime.now(UTC)))
    expiry_request = expired_sent.binding.request
    assert isinstance(expiry_request, OfficialWebSearch)
    expiry_snapshot = project_web_search(
        encoded({"query": expiry_request.query, "results": []}).encode(),
        expiry_request,
        datetime.now(UTC),
    )
    expiry_observed = expired_sent.observe(
        WebObservation(
            status_code=200,
            received_bytes=expiry_snapshot.response_bytes,
            body_complete=True,
            elapsed_ms=2,
        ),
        datetime.now(UTC),
    )
    expiry_observed = change(expired_sent, "observe", expiry_observed)
    blocked = expiry_observed.project(expiry_snapshot, datetime.now(UTC))
    proof.run(
        "pass-original-execution-deadline", "SELECT pg_sleep(2.1)", role="postgres"
    )
    proof.run(
        "expired-cannot-publish-backdated",
        command_sql(expiry_observed, "project", blocked),
        owner=5,
        error="P0001",
    )
    expired = change(
        expiry_observed, "fail", expiry_observed.fail("web_timeout", datetime.now(UTC))
    )
    late_money = WebMoneyEvidence(
        binding_sha256=expired.binding.sha256,
        evidence_sha256="e" * 64,
        actual_usd_nano=60,
        verified_at=datetime.now(UTC),
    )
    late = change(expired, "money", expired.verify_money(late_money, datetime.now(UTC)))
    assert (
        late.snapshot is None and late.actual_usd_nano == 60 and late.held_credits == 1
    )
    return independent_readback(proof)


def independent_readback(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    raw = proof.run(
        "independent-final-tables",
        "SELECT jsonb_build_object('records',"
        "(SELECT jsonb_agg(record ORDER BY operation_id)"
        " FROM gmi.official_web_collection_records),"
        "'events',(SELECT jsonb_agg(to_jsonb(e) ORDER BY operation_id,revision)"
        " FROM gmi.official_web_collection_events e))",
        role="postgres",
    )
    result: dict[str, Any] = json.loads(raw)
    rows = [
        OfficialWebCollectionRecord.model_validate_json(encoded(row))
        for row in result["records"]
    ]
    assert len(rows) == 5
    for row in rows:
        events = [
            e
            for e in result["events"]
            if e["operation_id"] == str(row.binding.operation_id)
        ]
        assert [e["revision"] for e in events] == list(range(1, row.revision + 1))
        assert events[-1]["record_sha256"] == sha256(canonical(row)).hexdigest()
        assert events[0]["previous_sha256"] is None
        for previous, current in zip(events, events[1:], strict=False):
            assert current["previous_sha256"] == previous["record_sha256"]
        assert events[-1]["receipt"] == {
            k: v
            for k, v in row.model_dump(mode="json").items()
            if k not in {"binding", "snapshot"}
        }
    result["held_usd_nano"] = sum(row.held_usd_nano for row in rows)
    result["held_credits"] = str(sum((row.held_credits for row in rows), Decimal(0)))
    assert result["held_usd_nano"] == 200 and result["held_credits"] == "3"
    assert {row.binding.owner_user_id.int: row.actual_usd_nano for row in rows} == {
        1: 150,
        2: None,
        3: 0,
        4: None,
        5: 60,
    }
    return result


def verify_rejections(proof: Proof) -> dict[str, Any]:
    """Reuse existing rows; every attempted mutation must roll back."""
    before = independent_readback(proof)
    value = next(
        OfficialWebCollectionRecord.model_validate_json(encoded(row))
        for row in before["records"]
        if row["binding"]["owner_user_id"] == identity(4)
    )
    observed = value.observe(
        WebObservation(
            status_code=200, received_bytes=10, body_complete=True, elapsed_ms=1
        ),
        datetime.now(UTC),
    )
    mutations = [
        (("binding", key), replacement)
        for key, replacement in (
            ("owner_user_id", identity(2)),
            ("attempt_id", identity(1002)),
            ("session_id", identity(999)),
            ("worker_id", identity(998)),
            ("fence", 2),
            ("policy_sha256", "f" * 64),
            ("parent_execution_sha256", "f" * 64),
            ("request_sha256", "f" * 64),
        )
    ] + [
        (("observation", "received_bytes"), 262144 + 8193),
    ]
    for (parent, key), replacement in mutations:
        payload = observed.model_dump(mode="json")
        payload[parent][key] = replacement
        proof.run(
            f"reject-{parent}-{key}",
            command_sql(value, "observe", payload),
            owner=4,
            error="P0001",
        )
    for field in ("money", "credits", "observation", "completed_at"):
        payload = observed.model_dump(mode="json")
        del payload[field]
        proof.run(
            f"missing-{field}",
            command_sql(value, "observe", payload),
            owner=4,
            error="P0001",
        )
    payload = observed.model_dump(mode="json")
    payload["updated_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    proof.run(
        "future-clock",
        command_sql(value, "observe", payload),
        owner=4,
        error="P0001",
    )
    denied = value.observe(
        WebObservation(
            status_code=403, received_bytes=0, body_complete=False, elapsed_ms=1
        ),
        datetime.now(UTC),
    ).fail("web_permission", datetime.now(UTC))
    payload = denied.model_dump(mode="json")
    payload["failure"] = "web_timeout"
    proof.run(
        "cannot-downgrade-permission-denial",
        "SELECT gmi.validate_official_web_journal_internal("
        f"convert_from({byte_sql(encoded(payload).encode())},'UTF8')::jsonb)",
        owner=4,
        error="P0001",
    )
    proof.run(
        "cross-account-read",
        "SELECT gmi.read_official_web_collection_internal("
        f"'{identity(2)}','{value.binding.operation_id}','{value.binding.sha256}')",
        owner=2,
        error="P0001",
    )
    acl = proof.run(
        "runtime-no-private-functions",
        "SELECT bool_and(NOT has_function_privilege("
        "'gmi_authenticated_runtime',p.oid,'execute')) FROM pg_proc p"
        " JOIN pg_namespace n ON n.oid=p.pronamespace"
        " WHERE n.nspname='gmi' AND p.proname LIKE '%official_web%'",
        role="postgres",
    )
    assert acl == "t"
    proof.run(
        "observation-rollback",
        command_sql(value, "observe", observed) + ROLLBACK,
        owner=4,
        error="synthetic rollback",
    )
    after = independent_readback(proof)
    assert after == before
    return after


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--readback-only", action="store_true")
    mode.add_argument("--rejections-only", action="store_true")
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        if args.rejections_only:
            result = verify_rejections(proof)
        elif args.readback_only:
            result = independent_readback(proof)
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
    print(
        json.dumps(
            {
                "status": "passed",
                "sql_operations": len(proof.calls),
                "records": len(result["records"]),
            }
        )
    )


if __name__ == "__main__":
    main()

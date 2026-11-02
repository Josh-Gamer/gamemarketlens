"""Networkless phase-registry proof with synthetic parents, never live authority."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from threading import Barrier
from typing import Any
from uuid import uuid5

from gamalytic_allowance_postgresql import Proof, encoded, identity
from gamalytic_collection_postgresql import (
    ROLLBACK,
    binding,
    bootstrap,
    bytea,
    command_sql,
    read_sql,
    record,
)

from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.sources.gamalytic_detail import project_gamalytic_detail
from game_market_intel.storage.postgresql import gamalytic_phase_schema as sql


def fixture(
    owner: int,
    policy: str,
    *,
    comparison: bool = False,
    empty: bool = False,
    started: datetime | None = None,
) -> GamalyticPhaseBinding:
    call = binding(owner, policy)
    start = started or datetime.now(UTC) - timedelta(seconds=1)
    kind = "commercial_comparisons" if comparison else "commercial_target"
    operation = uuid5(
        call.attempt_id, f"gamalytic:{kind}:" + call.parent_execution_sha256
    )
    deadline = start + timedelta(seconds=270 if comparison else 150)
    clock = {"phase": kind, "started_at": start, "deadline_at": deadline}
    template = {
        **call.model_dump(),
        "created_at": start,
        "deadline_at": deadline - timedelta(seconds=30),
        "operation_id": operation,
    }
    preview: dict[str, Any]
    if comparison:
        subjects = []
        for index in range(2):
            number = owner * 10 + index
            subject_id = f"igdb-{number}"
            subjects.append(
                {
                    "igdb_id": number,
                    "identity_sha256": call.identity_sha256,
                    "collection": None
                    if empty
                    else {
                        **template,
                        "operation_id": uuid5(operation, subject_id),
                        "request": {
                            **call.request.model_dump(),
                            "subject_id": subject_id,
                            "steam_app_id": 12345 + index,
                        },
                    },
                    "omission": "profile_unavailable" if empty else None,
                }
            )
        preview = {
            "version": "automatic-gamalytic-comparisons-v1",
            "execution_sha256": call.parent_execution_sha256,
            "original_sha256": "e" * 64,
            "collection_binding_sha256": "f" * 64,
            "collection_run_id": call.operation_id,
            "bundle_sha256": "a" * 64,
            "phase": clock,
            "operation_id": operation,
            "maximum_calls": 2,
            "subjects": tuple(subjects),
            "discovery_unavailable": False,
        }
    else:
        preview = {
            "version": "automatic-gamalytic-target-v1",
            "execution_sha256": call.parent_execution_sha256,
            "command_sha256": "e" * 64,
            "identity_sha256": call.identity_sha256,
            "phase": clock,
            "operation_id": operation,
            "metric_scope": "steam_game",
            "purchase_option_not_measured": False,
            "collection": None if empty else template,
            "omission": "missing_steam_identity" if empty else None,
        }
    return GamalyticPhaseBinding.model_validate(
        {
            "owner_user_id": call.owner_user_id,
            "attempt_id": call.attempt_id,
            "request_sha256": call.request_sha256,
            "execution_sha256": call.parent_execution_sha256,
            "policy_sha256": call.policy_sha256,
            "preview": preview,
        }
    )


def register(value: GamalyticPhaseBinding) -> str:
    return raw_register(value.owner_user_id.int, value.model_dump(mode="json"))


def raw_register(owner: int, payload: dict[str, Any]) -> str:
    return (
        "SELECT encode(gmi.register_gamalytic_phase_internal("
        f"'{identity(owner)}',{bytea(payload)}),'hex')"
    )


def read(value: GamalyticPhaseBinding) -> str:
    return (
        "SELECT encode(gmi.read_gamalytic_phase_internal("
        f"'{value.owner_user_id}','{value.attempt_id}',"
        f"'{value.preview.phase.phase}','{value.sha256}'),'hex')"
    )


def call_register(value: GamalyticPhaseBinding, index: int = 0) -> str:
    return (
        "SELECT gmi.register_gamalytic_phase_call_internal("
        f"'{value.owner_user_id}','{value.sha256}',"
        f"{bytea(value.calls[index].model_dump(mode='json'))})"
    )


def install(proof: Proof) -> None:
    source = sql.DDL + sql.VALIDATE + sql.READ + sql.REGISTER + sql.REGISTER_CALL
    source += "".join(
        f"ALTER FUNCTION gmi.{name} OWNER TO gmi_auth_function_owner;"
        for name in sql.FUNCTION_SIGNATURES
    )
    source += ";".join(sql.security_statements()) + ";"
    proof.run("install-ungranted-phase-registry", source, role="postgres")


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    bootstrap(proof)
    install(proof)
    policy = proof.configure(1, True, 4)
    first = fixture(1, policy)
    proof.run("no-phase-no-allowance", call_register(first), owner=1, error="P0001")
    raw = proof.run("register-target", register(first), owner=1)
    assert bytes.fromhex(raw) == encoded(first.model_dump(mode="json")).encode()
    assert proof.run("read-target", read(first), owner=1) == raw

    barrier = Barrier(8)

    def replay(_: int) -> str:
        barrier.wait(timeout=10)
        return proof.run("concurrent-phase-replay", register(first), owner=1)

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(replay, range(8))) == [raw] * 8

    changed = first.model_dump(mode="json")
    changed["preview"]["operation_id"] = identity(999)
    changed["preview"]["collection"]["operation_id"] = identity(999)
    proof.run(
        "new-uuid-cannot-rebind", raw_register(1, changed), owner=1, error="P0001"
    )
    for name, statement in (
        ("phase", register(first)),
        ("read", read(first)),
        ("call", call_register(first)),
    ):
        proof.run(f"cross-owner-{name}", statement, owner=2, error="P0001")
        proof.run(
            f"runtime-cannot-{name}",
            statement,
            owner=1,
            role="gmi_authenticated_runtime",
            error="42501",
        )
    for operation in ("UPDATE", "DELETE"):
        statement = (
            "UPDATE gmi.gamalytic_collection_phases SET registered_at=clock_timestamp()"
            if operation == "UPDATE"
            else "DELETE FROM gmi.gamalytic_collection_phases"
        )
        proof.run(f"immutable-{operation.lower()}", statement, owner=1, error="42501")
    proof.run(
        "runtime-no-table-access",
        "SELECT * FROM gmi.gamalytic_collection_phases",
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )
    unrelated = first.calls[0].model_dump(mode="json")
    unrelated["request"]["steam_app_id"] = 54321
    proof.run(
        "changed-call-no-reservation",
        "SELECT gmi.register_gamalytic_phase_call_internal("
        f"'{first.owner_user_id}','{first.sha256}',{bytea(unrelated)})",
        owner=1,
        error="P0001",
    )
    initial = record(proof.run("owned-call", call_register(first), owner=1))
    assert (
        record(proof.run("owned-call-replay", call_register(first), owner=1)) == initial
    )
    dispatched = record(
        proof.run("dispatch", command_sql(initial, "dispatch"), owner=1)
    )
    body = b'{"steamId":"12345","name":"Synthetic","itemType":"game","copiesSold":123}'
    observation = {
        "status_code": 200,
        "received_bytes": len(body),
        "body_complete": True,
        "elapsed_ms": 25,
    }
    returned = record(
        proof.run("observe", command_sql(dispatched, "observe", observation), owner=1)
    )
    snapshot = project_gamalytic_detail(
        body, first.calls[0].request, retrieved_at=datetime.now(UTC)
    )
    completed = record(
        proof.run(
            "publish",
            command_sql(returned, "publish", snapshot.model_dump(mode="json")),
            owner=1,
        )
    )
    assert completed.snapshot == snapshot and completed.receipt.state == "settled"
    assert (
        record(proof.run("reopen-complete", read_sql(first.calls[0]), owner=1))
        == completed
    )

    empty = fixture(2, policy, empty=True)
    proof.run("empty-target", register(empty), owner=2)
    assert (
        GamalyticPhaseBinding.model_validate_json(
            bytes.fromhex(proof.run("reopen-empty-target", read(empty), owner=2))
        ).calls
        == ()
    )
    comparison = fixture(3, policy, comparison=True)
    proof.run("comparison-phase", register(comparison), owner=3)
    for index in range(2):
        item = record(
            proof.run(f"comparison-{index}", call_register(comparison, index), owner=3)
        )
        assert item.binding == comparison.calls[index]
    empty_comparison = fixture(4, policy, comparison=True, empty=True)
    proof.run("comparison-omissions", register(empty_comparison), owner=4)
    for owner in (5, 6):
        value = fixture(owner, policy)
        proof.run("capacity-phase", register(value), owner=owner)
        item = record(proof.run("capacity-call", call_register(value), owner=owner))
        assert item.allowance.state == ("reserved" if owner == 5 else "denied")

    rollback = fixture(7, policy)
    proof.run(
        "phase-rollback",
        register(rollback) + ROLLBACK,
        owner=7,
        error="synthetic rollback",
    )
    proof.run("rolled-back-phase-absent", read(rollback), owner=7, error="P0001")

    race = fixture(8, policy)
    alternatives = [race.model_dump(mode="json"), race.model_dump(mode="json")]
    alternatives[1]["preview"]["command_sha256"] = "0" * 64
    race_barrier = Barrier(2)

    def compete(payload: dict[str, Any]) -> str:
        race_barrier.wait(timeout=10)
        return proof.run(
            "competing-phase-inventories",
            raw_register(8, payload),
            owner=8,
            may_conflict=True,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(compete, alternatives))
    assert len([value for value in outputs if value]) == 1

    malformed = fixture(9, policy).model_dump(mode="json")
    mutations: tuple[tuple[tuple[str, ...], Any], ...] = (
        (("extra",), "synthetic-secret"),
        (("preview", "extra"), "synthetic-secret"),
        (("preview", "phase", "extra"), 1),
        (("preview", "collection", "extra"), "synthetic-secret"),
        (("preview", "collection", "request", "extra"), "synthetic-secret"),
        (("preview", "collection", "permission", "extra"), "synthetic-secret"),
        (("preview", "collection", "permission", "storage"), "true"),
        (("preview", "collection", "permission", "expires_at"), None),
        (("preview", "collection", "identity_sha256"), None),
        (("preview", "collection", "supplier_allowance_sha256"), None),
        (("preview", "collection", "request", "steam_app_id"), 0),
        (("preview", "collection", "request_sha256"), "0" * 64),
        (("preview", "omission"), "missing_steam_identity"),
        (("preview", "phase", "deadline_at"), "infinity"),
    )
    for index, (path, replacement) in enumerate(mutations):
        changed = json.loads(json.dumps(malformed))
        node = changed
        for part in path[:-1]:
            node = node[part]
        node[path[-1]] = replacement
        proof.run(
            f"malformed-inventory-{index}",
            raw_register(9, changed),
            owner=9,
            error="P0001",
        )

    check_comparison_shapes(proof, policy)

    # Permit old immutable reads; never renew a phase or call its supplier again.
    expiring = fixture(
        10,
        policy,
        empty=True,
        started=datetime.now(UTC) - timedelta(seconds=149),
    )
    proof.run("short-original-window", register(expiring), owner=10)
    proof.run("observe-original-expiry", "SELECT pg_sleep(1.1)", owner=10)
    proof.run(
        "expired-phase-cannot-register", register(expiring), owner=10, error="P0001"
    )
    assert (
        GamalyticPhaseBinding.model_validate_json(
            bytes.fromhex(proof.run("expired-phase-readable", read(expiring), owner=10))
        )
        == expiring
    )
    proof.run(
        "unsupported-isolation",
        register(first),
        owner=1,
        isolation="REPEATABLE READ",
        error="P0001",
    )
    return independent_readback(proof)


def check_comparison_shapes(proof: Proof, policy: str) -> None:
    original = fixture(11, policy, comparison=True).model_dump(mode="json")
    subjects = original["preview"]["subjects"]
    changes: tuple[tuple[tuple[str | int, ...], Any], ...] = (
        (("preview", "subjects", 0, "igdb_id"), 0),
        (("preview", "subjects", 0, "omission"), "unknown-reason"),
        (("preview", "subjects", 0, "extra"), "synthetic-extra"),
        (("preview", "subjects", 1, "igdb_id"), subjects[0]["igdb_id"]),
        (
            ("preview", "subjects", 1, "collection", "operation_id"),
            subjects[0]["collection"]["operation_id"],
        ),
        (
            ("preview", "subjects", 1, "collection", "request", "steam_app_id"),
            subjects[0]["collection"]["request"]["steam_app_id"],
        ),
        (("preview", "discovery_unavailable"), True),
        (("preview", "maximum_calls"), "2"),
        (("preview", "subjects", 0, "collection", "owner_user_id"), identity(2)),
    )
    for index, (path, replacement) in enumerate(changes):
        changed = json.loads(json.dumps(original))
        node = changed
        for part in path[:-1]:
            node = node[part]
        node[path[-1]] = replacement
        proof.run(
            f"comparison-shape-{index}",
            "SELECT gmi.gamalytic_phase_calls_internal(" + bytea(changed) + ")",
            owner=11,
            error="P0001",
        )


def independent_readback(proof: Proof) -> dict[str, Any]:
    raw = proof.run(
        "independent-phase-and-allowance-readback",
        "SELECT jsonb_build_object("
        "'phases',(SELECT jsonb_agg(jsonb_build_object('content',encode(content,'hex'),"
        "'sha256',sha256,'registered_at',registered_at)) "
        "FROM gmi.gamalytic_collection_phases),"
        "'records',(SELECT jsonb_agg(jsonb_build_object("
        "'version','gamalytic-collection-record-v1','binding',r.binding,"
        "'revision',r.revision,'receipt',r.receipt,'allowance',to_jsonb(a),"
        "'snapshot',r.snapshot)) FROM gmi.gamalytic_collection_records r "
        "JOIN gmi.gamalytic_allowance_requests a USING(operation_id)),"
        "'occupied',(SELECT count(*) FROM gmi.gamalytic_allowance_requests WHERE state "
        "IN('reserved','dispatched','finished')),"
        "'events',(SELECT count(*) FROM gmi.gamalytic_collection_events),"
        "'rls',(SELECT relrowsecurity AND relforcerowsecurity FROM pg_class "
        "WHERE oid='gmi.gamalytic_collection_phases'::regclass))",
        role="postgres",
    )
    result = json.loads(raw)
    assert isinstance(result, dict)
    phases = []
    for item in result["phases"]:
        content = bytes.fromhex(item["content"])
        assert sha256(content).hexdigest() == item["sha256"]
        phases.append(GamalyticPhaseBinding.model_validate_json(content))
    records = [
        GamalyticCollectionRecord.model_validate_json(json.dumps(r))
        for r in result["records"]
    ]
    assert len(phases) == 8 and len(records) == 5
    assert result["occupied"] == 4 and result["events"] == 8 and result["rls"] is True
    assert sum(r.receipt.state == "settled" for r in records) == 1
    assert sum(r.allowance.state == "denied" for r in records) == 1
    for item in records:
        assert sum(item.binding in p.calls for p in phases) == 1
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert args.container.startswith("gml-gamalytic-allowance-")
    assert not args.output.exists()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    proof = Proof(args.container, args.output)
    try:
        result = verify(proof)
    except BaseException as exc:
        args.output.write_text(
            json.dumps(
                {"status": "failed", "error": type(exc).__name__, "calls": proof.calls},
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {
                "status": "passed",
                "calls": proof.calls,
                "readback": result,
                "scope": (
                    "private phase primitives and journal; synthetic parent keys only"
                ),
                "provider_calls": 0,
                "production_changes": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "sql_operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

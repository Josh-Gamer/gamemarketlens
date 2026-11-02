"""Offline allowance SQL proof in an explicitly task-owned, networkless database.

Uses a minimal synthetic parent-key table, not the full product admission schema.
No provider calls, production connection strings, installation or runtime grants.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from threading import Barrier, Lock
from time import monotonic
from typing import Any
from uuid import UUID

from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowancePolicy,
    GamalyticAllowanceReservation,
)
from game_market_intel.storage.postgresql import gamalytic_allowance_schema as sql
from game_market_intel.storage.postgresql.news_binding_values import CANONICAL


def encoded(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def identity(number: int) -> str:
    return str(UUID(int=number))


class Proof:
    def __init__(self, container: str, output: Path) -> None:
        self.container = container
        self.output = output
        self.log_lock = Lock()
        self.calls: list[dict[str, Any]] = []

    def docker(
        self, *args: str, input_text: str = ""
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["docker", *args],
            input=input_text.encode("utf-8"),
            capture_output=True,
            timeout=30,
            check=False,
        )
        return subprocess.CompletedProcess(
            result.args,
            result.returncode,
            result.stdout.decode("utf-8"),
            result.stderr.decode("utf-8"),
        )

    def check_container(self) -> None:
        result = self.docker("inspect", self.container)
        if result.returncode:
            raise RuntimeError("Task container inspection failed.")
        value = json.loads(result.stdout)[0]
        host = value["HostConfig"]
        assert value["Config"]["Labels"]["gml.task"] == "c-commercial-allowance"
        assert value["Config"]["Image"] == "postgres:18.6"
        assert value["State"]["Running"]
        assert host["NetworkMode"] == "none"
        assert not host["PortBindings"]
        assert host["NanoCpus"] == 1_000_000_000
        assert host["Memory"] == 512 * 1024 * 1024

    def run(
        self,
        name: str,
        statement: str,
        *,
        owner: int | None = None,
        role: str = "gmi_auth_function_owner",
        error: str | None = None,
        isolation: str = "READ COMMITTED",
        may_conflict: bool = False,
    ) -> str:
        assert role in {
            "postgres",
            "gmi_auth_function_owner",
            "gmi_authenticated_runtime",
        }
        assert isolation in {"READ COMMITTED", "REPEATABLE READ"}
        assert not (may_conflict and error is not None)
        prefix = f"BEGIN ISOLATION LEVEL {isolation};"
        prefix += "SET LOCAL statement_timeout='5s'; SET LOCAL lock_timeout='1s';"
        prefix += f"SET LOCAL ROLE {role};"
        if owner is not None:
            prefix += f"SET LOCAL app.current_user_id='{identity(owner)}';"
        script = prefix + statement + "; COMMIT;"
        started = monotonic()
        result = self.docker(
            "exec",
            "-i",
            self.container,
            "psql",
            "-X",
            "-q",
            "-A",
            "-t",
            "-v",
            "ON_ERROR_STOP=1",
            "-v",
            "VERBOSITY=verbose",
            "-U",
            "postgres",
            input_text=script,
        )
        record = {
            "case": name,
            "sql_sha256": sha256(script.encode()).hexdigest(),
            "seconds": monotonic() - started,
            "exit_code": result.returncode,
            "expected_error": error,
            "may_conflict": may_conflict,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
        with self.log_lock:
            self.calls.append(record)
            self.output.write_text(
                json.dumps({"status": "running", "calls": self.calls}, indent=2),
                encoding="utf-8",
            )
        if error is not None:
            assert result.returncode != 0 and error in result.stderr, record
        elif may_conflict and result.returncode != 0:
            assert result.returncode == 3 and "P0001" in result.stderr, record
        else:
            assert result.returncode == 0, record
        return result.stdout.strip()

    def configure(self, revision: int, enabled: bool, cap: int) -> str:
        policy = GamalyticAllowancePolicy(
            revision=revision,
            enabled=enabled,
            request_limit=cap,
            authorization_reference="synthetic-only-not-a-production-entitlement",
        )
        content = encoded(policy.model_dump(mode="json")).encode().hex()
        value = self.run(
            f"configure-{revision}",
            f"SELECT gmi.configure_gamalytic_allowance({revision - 1},"
            f"decode('{content}','hex'))",
        )
        assert value == policy.sha256
        return value

    @staticmethod
    def reserve_sql(number: int, policy: str) -> str:
        return (
            "SELECT gmi.reserve_gamalytic_allowance("
            f"'{identity(number)}','{identity(1000 + number)}',"
            f"'{identity(2000 + number)}','{'a' * 64}','{policy}')"
        )

    def reserve(
        self,
        number: int,
        policy: str,
        *,
        error: str | None = None,
    ) -> dict[str, Any]:
        value = self.run(
            f"reserve-{number}",
            self.reserve_sql(number, policy),
            owner=number,
            error=error,
        )
        return json.loads(value) if error is None else {}

    def command(
        self,
        number: int,
        revision: int,
        action: str,
        *,
        error: str | None = None,
    ) -> dict[str, Any]:
        value = self.run(
            f"{action}-{number}",
            "SELECT gmi.gamalytic_allowance_command("
            f"'{identity(number)}','{identity(2000 + number)}',"
            f"'{'a' * 64}',{revision},'{action}')",
            owner=number,
            error=error,
        )
        return json.loads(value) if error is None else {}

    def burst(self, numbers: list[int], policy: str) -> list[dict[str, Any]]:
        barrier = Barrier(len(numbers))

        def one(number: int) -> dict[str, Any]:
            barrier.wait(timeout=20)
            return self.reserve(number, policy)

        with ThreadPoolExecutor(max_workers=len(numbers)) as pool:
            return list(pool.map(one, numbers))

    def readback(self, label: str, occupied: int) -> dict[str, Any]:
        value = json.loads(
            self.run(
                label,
                """SELECT jsonb_build_object(
                'at', clock_timestamp(),
                'rows', (SELECT COALESCE(
                    jsonb_agg(to_jsonb(r) ORDER BY operation_id),'[]')
                    FROM gmi.gamalytic_allowance_requests r),
                'policies', (SELECT jsonb_agg(policy ORDER BY revision)
                    FROM gmi.gamalytic_allowance_policies),
                'occupied', (SELECT count(*) FROM gmi.gamalytic_allowance_requests
                    WHERE state IN('reserved','dispatched')
                        OR (state='finished'
                            AND closed_at>clock_timestamp()-interval '24 hours'))
            )""",
                role="postgres",
            )
        )
        assert isinstance(value, dict)
        now = datetime.fromisoformat(value["at"])
        receipts = [
            GamalyticAllowanceReservation.model_validate_json(json.dumps(row))
            for row in value["rows"]
        ]
        assert value["occupied"] == occupied
        assert sum(row.occupies(now) for row in receipts) == occupied
        assert len({row.operation_id for row in receipts}) == len(receipts)
        return value


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    parents = ",".join(
        f"('{identity(i)}','{identity(i + 1000)}')" for i in range(1, 41)
    )
    owners = "\n".join(
        f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
        for signature in (
            *sql.FUNCTION_SIGNATURES,
            "news_binding_canonical(jsonb,integer)",
        )
    )
    bootstrap = (
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE ROLE gmi_authenticated_runtime NOLOGIN;"
        "CREATE SCHEMA gmi;"
        "GRANT USAGE ON SCHEMA gmi TO "
        "gmi_auth_function_owner,gmi_authenticated_runtime;"
        "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;"
        "CREATE TABLE gmi.automatic_research_plans("
        "owner_user_id uuid,attempt_id uuid,PRIMARY KEY(owner_user_id,attempt_id));"
        f"INSERT INTO gmi.automatic_research_plans VALUES {parents};"
        + sql.DDL
        + CANONICAL
        + sql.CONFIGURE
        + sql.RESERVE
        + sql.COMMAND
        + owners
        + ";".join(sql.security_statements())
        + ";REVOKE ALL ON FUNCTION "
        "gmi.news_binding_canonical(jsonb,integer) FROM PUBLIC;"
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;"
    )
    proof.run("atomic-synthetic-install", bootstrap, role="postgres")
    proof.reserve(1, "b" * 64, error="P0001")
    for statement in (
        "SELECT * FROM gmi.gamalytic_allowance_requests",
        proof.reserve_sql(1, "b" * 64),
    ):
        proof.run(
            "runtime-denied", statement, role="gmi_authenticated_runtime", error="42501"
        )
    catalog = json.loads(
        proof.run(
            "independent-acl",
            """SELECT jsonb_build_object(
            'rls', (SELECT bool_and(relrowsecurity AND relforcerowsecurity)
                FROM pg_class WHERE relnamespace='gmi'::regnamespace
                AND relkind='r' AND relname LIKE 'gamalytic_allowance_%'),
            'runtime_execute', (SELECT bool_or(has_function_privilege(
                'gmi_authenticated_runtime',oid,'EXECUTE'))
                FROM pg_proc WHERE pronamespace='gmi'::regnamespace),
            'runtime_table', has_table_privilege('gmi_authenticated_runtime',
                'gmi.gamalytic_allowance_requests','SELECT,INSERT,UPDATE,DELETE')
        )""",
            role="postgres",
        )
    )
    assert catalog == {"rls": True, "runtime_execute": False, "runtime_table": False}
    first = proof.configure(1, True, 3)
    proof.run(
        "old-snapshot-isolation-rejected",
        proof.reserve_sql(1, first),
        owner=1,
        isolation="REPEATABLE READ",
        error="P0001",
    )
    duplicates = proof.burst([1] * 12, first)
    assert all(row == duplicates[0] for row in duplicates)
    assert duplicates[0]["state"] == "reserved"
    proof.readback("duplicate-one-unit", 1)
    burst = proof.burst(list(range(2, 14)), first)
    accepted = [
        int(UUID(row["owner_user_id"])) for row in burst if row["state"] == "reserved"
    ]
    denied = [
        int(UUID(row["owner_user_id"])) for row in burst if row["state"] == "denied"
    ]
    assert len(accepted) == 2 and len(denied) == 10
    proof.readback("burst-exact-capacity", 3)
    proof.run(
        "cross-owner-reserve-rejected",
        proof.reserve_sql(1, first),
        owner=2,
        error="P0001",
    )
    proof.run(
        "different-binding-rejected",
        proof.reserve_sql(1, first).replace("a" * 64, "c" * 64),
        owner=1,
        error="P0001",
    )
    proof.command(1, 1, "release")
    assert proof.reserve(denied[0], first) == next(
        row for row in burst if row["owner_user_id"] == identity(denied[0])
    )
    assert proof.reserve(14, first)["state"] == "reserved"
    proof.command(accepted[0], 1, "dispatch")
    proof.command(accepted[0], 1, "dispatch", error="P0001")
    proof.command(accepted[0], 2, "release", error="P0001")
    proof.command(accepted[0], 2, "finish")
    proof.command(14, 1, "dispatch")
    proof.readback("completed-usage-still-held", 3)
    second = proof.configure(2, False, 3)
    proof.command(accepted[1], 1, "dispatch", error="P0001")
    proof.reserve(15, second, error="P0001")
    proof.command(accepted[1], 1, "release")
    proof.command(14, 2, "finish")
    third = proof.configure(3, True, 2)
    assert proof.reserve(15, third)["state"] == "denied"
    proof.readback("revision-does-not-reset-usage", 2)
    for changes in (
        {"request_limit": 2501},
        {"request_limit": True},
        {"request_limit": 1.5},
        {"window_seconds": 3600},
        {"supplier_billing_remaining": 2500},
        {"enabled": "true"},
    ):
        value = GamalyticAllowancePolicy(
            revision=4,
            enabled=True,
            request_limit=2,
            authorization_reference="synthetic",
        ).model_dump(mode="json")
        value.update(changes)
        content = encoded(value).encode().hex()
        proof.run(
            "invalid-policy-rejected",
            f"SELECT gmi.configure_gamalytic_allowance(3,decode('{content}','hex'))",
            error="P0001",
        )
    proof.run(
        "age-known-completion-only",
        "UPDATE gmi.gamalytic_allowance_requests SET "
        "created_at=created_at-interval '2 days',"
        "updated_at=updated_at-interval '2 days',"
        "dispatched_at=dispatched_at-interval '2 days',"
        "closed_at=closed_at-interval '2 days'"
        f" WHERE operation_id='{identity(2000 + accepted[0])}'",
        role="postgres",
    )
    proof.readback("known-aged-history-retained", 1)
    assert proof.reserve(16, third)["state"] == "reserved"
    proof.command(16, 1, "dispatch")
    proof.run(
        "age-unresolved-fixture",
        "UPDATE gmi.gamalytic_allowance_requests SET "
        "created_at=created_at-interval '2 days',"
        "updated_at=updated_at-interval '2 days',"
        "dispatched_at=dispatched_at-interval '2 days'"
        f" WHERE operation_id='{identity(2016)}'",
        role="postgres",
    )
    assert proof.reserve(17, third)["state"] == "denied"
    final = proof.readback("final-independent-conservation", 2)
    assert len(final["policies"]) == 3
    assert len(final["rows"]) == 17
    assert sum(row["state"] == "finished" for row in final["rows"]) == 2
    assert sum(row["state"] == "released" for row in final["rows"]) == 2
    assert sum(row["state"] == "dispatched" for row in final["rows"]) == 1
    assert sum(row["state"] == "denied" for row in final["rows"]) == 12
    race = verify_command_race(proof, revision=4, cap=3, number=18, occupied=2)
    return {"catalog": catalog, "final_readback": final, "command_race": race}


def verify_command_race(
    proof: Proof, *, revision: int, cap: int, number: int, occupied: int
) -> dict[str, Any]:
    policy = proof.configure(revision, True, cap)
    assert proof.reserve(number, policy)["state"] == "reserved"
    barrier = Barrier(2)

    def one(action: str) -> dict[str, Any] | None:
        barrier.wait(timeout=20)
        result = proof.run(
            f"race-{action}",
            "SELECT gmi.gamalytic_allowance_command("
            f"'{identity(number)}','{identity(2000 + number)}',"
            f"'{'a' * 64}',1,'{action}')",
            owner=number,
            may_conflict=True,
        )
        return json.loads(result) if result else None

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(one, ("dispatch", "release")))
    winners = [row for row in outcomes if row is not None]
    assert len(winners) == 1
    winner = winners[0]
    assert winner["state"] in {"dispatched", "released"}
    used = int(winner["state"] == "dispatched")
    final = proof.readback("command-race-conservation", occupied + used)
    stored = next(
        row for row in final["rows"] if row["operation_id"] == identity(2000 + number)
    )
    assert stored == winner
    assert (stored["dispatched_at"] is not None) == bool(used)
    return {"outcomes": outcomes, "final_readback": final}


def main() -> None:
    parser = argparse.ArgumentParser()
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
                {
                    "status": "failed",
                    "failure_class": type(exc).__name__,
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {
                "status": "passed",
                "scope": "isolated allowance primitives, synthetic parents",
                "live_provider_calls": 0,
                "production_changes": False,
                "calls": proof.calls,
                **result,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "sql_checks": len(proof.calls)}))


if __name__ == "__main__":
    main()

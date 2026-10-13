"""Real PostgreSQL source-receipt component acceptance; no runtime adoption.

Only an empty, labelled task container is accepted. The synthetic schema, role
and candidate functions are rolled back. Parent/session/scheduler admission and
durable owning commands require separate integration acceptance.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import URL, Connection, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import (
    CAPS,
    SECONDS,
    CollectionCall,
    CollectionStage,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.storage.postgresql.competition_collection_rules import (
    FUNCTIONS,
    SIGNATURES,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

BACKEND = Path(__file__).resolve().parents[2]
type Rows = list[dict[str, Any]]


def inventory(profiles: int = 1, histories: int = 1) -> Rows:
    rows = []
    for index in range(profiles):
        for stage in ("token", "validate", "games", "revoke"):
            rows.append(receipt(f"igdb-{100 + index}-{stage}", stage, index))
    for index in range(histories):
        rows.append(receipt(f"history-{index}", "history", index + 10))
    return rows


def receipt(call_id: str, stage: CollectionStage, seed: int) -> dict[str, Any]:
    call = CollectionCall(
        call_id=call_id,
        stage=stage,
        request_sha256=f"{seed:064x}",
        response_bytes=CAPS[stage],
        timeout_seconds=SECONDS[stage],
    )
    return CollectionReceipt(call=call).model_dump(mode="json")


class Cases:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection
        self.passed: list[str] = []

    def sql(self, function: str, rows: Any, **values: Any) -> Any:
        tail = ",:call,:state,CAST(:observation AS jsonb)" if values else ""
        return self.connection.scalar(
            text(f"SELECT gmi.{function}(CAST(:rows AS jsonb){tail})"),
            {"rows": json.dumps(rows), **values},
        )

    def reject(self, name: str, function: str, rows: Any, **values: Any) -> None:
        try:
            with self.connection.begin_nested():
                self.sql(function, rows, **values)
        except DBAPIError as exc:
            assert getattr(exc.orig, "sqlstate", None) in {
                "P0001",
                "22P02",
                "22003",
            }, name
        else:
            raise AssertionError(f"Invalid receipt accepted: {name}")
        self.passed.append(name)

    def advance(
        self,
        rows: Rows,
        call: str,
        state: CollectionState,
        *,
        code: int = 200,
        complete: bool = True,
    ) -> Rows:
        observation = (
            CollectionObservation(
                status_code=code,
                received_bytes=8,
                body_complete=complete,
                elapsed_ms=100,
            )
            if state == "returned"
            else None
        )
        result: Rows = self.sql(
            "competition_receipt_advance",
            rows,
            call=call,
            state=state,
            observation=observation.model_dump_json() if observation else None,
        )
        expected = [
            (
                CollectionReceipt.model_validate(row).advance(
                    state, observation=observation
                )
                if row["call"]["call_id"] == call
                else CollectionReceipt.model_validate(row)
            ).model_dump(mode="json")
            for row in rows
        ]
        assert result == expected
        assert self.sql("competition_receipts_unresolved", result) == (
            collection_unresolved(
                tuple(CollectionReceipt.model_validate(row) for row in result)
            )
        )
        return result

    def settle(
        self, rows: Rows, call: str, *, code: int = 200, complete: bool = True
    ) -> Rows:
        for state in ("dispatched", "returned", "settled"):
            rows = self.advance(rows, call, state, code=code, complete=complete)
        return rows

    def deny_dispatch(self, name: str, rows: Rows, call: str) -> None:
        self.reject(
            name,
            "competition_receipt_advance",
            rows,
            call=call,
            state="dispatched",
            observation=None,
        )

    def validate_shapes(self) -> None:
        for profiles, histories in ((0, 1), (1, 0), (1, 1), (6, 6)):
            rows = inventory(profiles, histories)
            self.sql("competition_receipts_validate", rows)
            assert self.sql("competition_receipts_unresolved", rows) is False
        self.passed.append("minimum_and_maximum_inventory")
        invalid: list[tuple[str, Any]] = [
            ("null_inventory", None),
            ("object_inventory", {}),
            ("empty_inventory", []),
            ("duplicate_call", inventory() + [inventory()[0]]),
            ("missing_cleanup", inventory()[0:3]),
            ("history_index_gap", [receipt("history-1", "history", 10)]),
            ("too_many_calls", inventory(7, 6)),
        ]
        for name, path, value in (
            ("unknown_field", ("secret",), "synthetic-forbidden"),
            ("missing_call", ("call",), None),
            ("wrong_call_type", ("call",), []),
            ("wrong_hash", ("call", "request_sha256"), "x" * 64),
            ("wrong_protocol_cap", ("call", "response_bytes"), 8193),
            ("string_protocol_cap", ("call", "response_bytes"), "8192"),
            ("wrong_timeout", ("call", "timeout_seconds"), 5),
            ("wrong_call_stage", ("call", "stage"), "history"),
            ("invalid_profile_id", ("call", "call_id"), "igdb-0-token"),
            ("overflow_profile_id", ("call", "call_id"), "igdb-9999999999-token"),
            ("unknown_state", ("state",), "paid"),
            ("unearned_zero", ("spent_usd_nano",), 0),
            ("premature_observation", ("observation",), {}),
        ):
            rows = inventory()
            target = rows[0]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            invalid.append((name, rows))
        rows = inventory()
        rows[1]["call"]["request_sha256"] = "f" * 64
        invalid.append(("mixed_profile_binding", rows))
        for name, rows in invalid:
            self.reject(name, "competition_receipts_validate", rows)
        settled = self.settle(inventory(), "igdb-100-token")
        for field, value in (
            ("status_code", "200"),
            ("status_code", 600),
            ("received_bytes", 8193),
            ("received_bytes", True),
            ("elapsed_ms", 300001),
            ("body_complete", 1),
            ("body", "synthetic-forbidden"),
        ):
            rows = deepcopy(settled)
            rows[0]["observation"][field] = value
            self.reject(
                f"observation_{field}_{value}",
                "competition_receipts_validate",
                rows,
            )
        rows = inventory()
        for row in rows[:4]:
            row["call"]["request_sha256"] = int("1" * 64)
        self.reject("numeric_request_binding", "competition_receipts_validate", rows)

    def validate_lifecycle(self) -> None:
        initial = inventory(2, 1)
        for stage in ("validate", "games", "revoke"):
            self.deny_dispatch(f"out_of_order_{stage}", initial, f"igdb-100-{stage}")
        rows = self.advance(initial, "igdb-100-token", "dispatched")
        self.deny_dispatch("duplicate_dispatch", rows, "igdb-100-token")
        self.deny_dispatch("overlapping_profile", rows, "igdb-101-token")
        self.deny_dispatch("overlapping_history", rows, "history-0")
        rows = self.advance(rows, "igdb-100-token", "returned")
        self.deny_dispatch("unsettled_token", rows, "igdb-100-validate")
        rows = self.advance(rows, "igdb-100-token", "settled")
        self.deny_dispatch("token_without_cleanup", rows, "history-0")
        for stage in ("validate", "games", "revoke"):
            rows = self.settle(rows, f"igdb-100-{stage}")
        assert self.sql("competition_receipts_unresolved", rows) is False
        rows = self.settle(rows, "history-0")
        self.deny_dispatch("settled_call_no_replay", rows, "history-0")
        self.passed.append("ordered_success_matches_python_receipts")
        denied = self.settle(initial, "igdb-100-token", code=401)
        self.deny_dispatch("rejected_token", denied, "igdb-100-validate")
        self.passed.append("provider_rejection_is_not_collection_authority")
        for code, complete in ((200, True), (200, False), (500, True)):
            rows = self.advance(initial, "igdb-100-token", "dispatched")
            rows = self.settle(rows, "igdb-100-revoke", code=code, complete=complete)
            assert self.sql("competition_receipts_unresolved", rows) is True
        self.passed.append("cleanup_does_not_resolve_unknown_token_dispatch")
        rows = self.settle(initial, "igdb-100-token")
        rows = self.settle(rows, "igdb-100-revoke", code=500)
        assert self.sql("competition_receipts_unresolved", rows) is True
        self.passed.append("failed_cleanup_retains_uncertainty")
        for function, values in (
            ("competition_receipt_advance", dict(call=None, state="released")),
            ("competition_receipt_advance", dict(call="unknown", state="released")),
            ("competition_receipt_advance", dict(call="history-0", state=None)),
            ("competition_receipt_advance", dict(call="history-0", state="settled")),
        ):
            self.reject(
                f"invalid_transition_{values}",
                function,
                initial,
                observation=None,
                **values,
            )

    def validate_release(self) -> None:
        rows = inventory(6, 6)
        rows = self.settle(rows, "history-0")
        rows = self.advance(rows, "history-1", "dispatched")
        rows = self.advance(rows, "history-1", "returned")
        # Independent malformed worker snapshots must still preserve every
        # already-recorded state during release, not silently repair history.
        rows[-1]["state"] = "dispatched"
        rows[-2]["state"] = "released"
        released = self.sql("competition_receipts_release_unused", rows)
        expected = deepcopy(rows)
        for row in expected:
            if row["state"] == "reserved":
                row["state"] = "released"
        assert released == expected
        assert self.sql("competition_receipts_release_unused", released) == released
        assert self.sql("competition_receipts_unresolved", released) is True
        self.passed.append("bulk_release_preserves_order_unknown_and_settled")
        self.passed.append("bulk_release_is_idempotent_without_zero_settlement")


def task_engine(container: str) -> Any:
    observed = subprocess.check_output(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .Config.Labels}}|{{json .State.Running}}|"
            "{{json .NetworkSettings.Ports}}",
            container,
        ],
        encoding="utf-8",
        timeout=15,
    )
    labels_raw, running, ports_raw = observed.strip().split("|")
    labels, ports = json.loads(labels_raw), json.loads(ports_raw)
    suffix = UUID(labels["gmi.task"]).hex[:12]
    assert labels["gmi.slice"] == "competition-receipt-component"
    assert container == "gmi-b-receipts-" + suffix
    assert json.loads(running) is True
    (binding,) = ports["5432/tcp"]
    assert binding["HostIp"] == "127.0.0.1"
    url = URL.create(
        "postgresql+psycopg",
        username="gmi_g16w_admin_" + suffix,
        password="synthetic-b-receipts-" + suffix,
        host="127.0.0.1",
        port=int(binding["HostPort"]),
        database="gmi_g16w_" + suffix,
        query={"connect_timeout": "5", "sslmode": "disable"},
    )
    engine = pg.create_postgresql_engine(url)
    try:
        with engine.connect() as connection:
            pg._assert_task_cluster_ownership(connection, url, suffix)
            pg._assert_initial_database_empty(connection)
            assert pg._read_server_version(connection) == 180006
    except BaseException:
        engine.dispose()
        raise
    return engine


def verify(container: str) -> None:
    engine = task_engine(container)
    try:
        with engine.connect() as connection:
            transaction = connection.begin()
            try:
                connection.exec_driver_sql("SET LOCAL statement_timeout='5s'")
                connection.exec_driver_sql("CREATE SCHEMA gmi")
                for function in FUNCTIONS:
                    connection.exec_driver_sql(function)
                connection.exec_driver_sql(
                    "CREATE ROLE gmi_competition_receipt_probe NOLOGIN NOSUPERUSER "
                    "NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS"
                )
                connection.exec_driver_sql(
                    "GRANT USAGE ON SCHEMA gmi TO gmi_competition_receipt_probe"
                )
                for signature in SIGNATURES:
                    connection.exec_driver_sql(
                        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
                    )
                    connection.exec_driver_sql(
                        f"GRANT EXECUTE ON FUNCTION gmi.{signature} "
                        "TO gmi_competition_receipt_probe"
                    )
                catalog = connection.exec_driver_sql(
                    "SELECT prosecdef,provolatile,proparallel FROM pg_proc "
                    "WHERE pronamespace='gmi'::regnamespace"
                ).all()
                assert catalog == [(False, "i", "s")] * 4
                connection.exec_driver_sql(
                    "SET LOCAL ROLE gmi_competition_receipt_probe"
                )
                cases = Cases(connection)
                cases.validate_shapes()
                cases.validate_lifecycle()
                cases.validate_release()
            finally:
                transaction.rollback()
            pg._assert_initial_database_empty(connection)
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_roles "
                        "WHERE rolname='gmi_competition_receipt_probe'"
                    )
                )
                == 0
            )
        print(
            json.dumps(
                {
                    "component": "competition-source-receipts",
                    "postgresql": 180006,
                    "cases": cases.passed,
                    "passed": len(cases.passed),
                    "rollback_verified": True,
                    "owning_command_tested": False,
                    "production_adoption": False,
                    "live_provider_calls": 0,
                }
            ),
            flush=True,
        )
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.competition_collection_pg",
                "--container",
                args.container,
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=180,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        verify(args.container)


if __name__ == "__main__":
    main()

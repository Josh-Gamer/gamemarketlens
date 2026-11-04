"""Native wait-history/ACL constraints; synthetic parent keys, no execution proof.

Uses a new database inside the existing task-labelled networkless PostgreSQL.
Tests real table/trigger definitions, not full worker, fee, migration or provider
admission. No production input, live collection or installed runtime interface.
"""

# Recorded synthetic SQL keeps each operation independently inspectable.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
    WebAccountingReference,
)
from game_market_intel.storage.postgresql import official_web_wait_schema as sql
from game_market_intel.storage.postgresql.news_binding_values import CANONICAL, TIME
from tools.verification.gamalytic_allowance_postgresql import Proof, identity

DATABASE = "official_web_wait_history_" + uuid4().hex


class HistoryProof(Proof):
    def docker(
        self, *args: str, input_text: str = ""
    ) -> subprocess.CompletedProcess[str]:
        if args[:2] == ("exec", "-i") and "psql" in args:
            args = (*args, "-d", DATABASE)
        return super().docker(*args, input_text=input_text)


def install(proof: HistoryProof) -> None:
    proof.check_container()
    created = proof.docker(
        "exec", proof.container, "createdb", "-U", "postgres", DATABASE
    )
    if created.returncode:
        raise RuntimeError("A new isolated history database is required.")
    proof.run(
        "verify-existing-no-login-fixture-role",
        "DO $$ BEGIN IF (SELECT count(*) FROM pg_roles WHERE rolname IN "
        "('gmi_auth_function_owner','gmi_authenticated_runtime') AND NOT rolcanlogin "
        "AND NOT rolsuper AND NOT rolbypassrls)<>2 THEN RAISE EXCEPTION 'Fixture roles differ.'; END IF; END $$;",
        role="postgres",
    )
    proof.run(
        "install-real-wait-history-constraints",
        "CREATE SCHEMA gmi;GRANT USAGE ON SCHEMA gmi TO gmi_auth_function_owner,gmi_authenticated_runtime;"
        "CREATE TABLE gmi.product_jobs(owner_user_id uuid,request_id uuid,PRIMARY KEY(owner_user_id,request_id));"
        + CANONICAL
        + TIME
        + sql.DDL
        + "".join(body for _, body in sql.FUNCTIONS)
        + ";".join(sql.security_statements())
        + ";"
        + sql.TRIGGERS
        + "REVOKE ALL ON FUNCTION gmi.news_binding_canonical(jsonb,integer) FROM PUBLIC;"
        "REVOKE ALL ON FUNCTION gmi.news_binding_time(timestamp with time zone) FROM PUBLIC;"
        "GRANT EXECUTE ON FUNCTION gmi.news_binding_canonical(jsonb,integer),"
        "gmi.news_binding_time(timestamp with time zone) TO gmi_auth_function_owner;",
        role="postgres",
    )


def seed(
    proof: HistoryProof, number: int, *, age: int = 30, sources: int = 1
) -> OfficialWebAccountingWait:
    opened = datetime.now(UTC) - timedelta(seconds=age)
    value = OfficialWebAccountingWait(
        owner_user_id=UUID(int=number),
        request_id=UUID(int=100 + number),
        request_sha256="a" * 64,
        plan_sha256="b" * 64,
        checkpoint_sha256="c" * 64,
        news_run_id=UUID(int=200 + number),
        news_collection_sha256="d" * 64,
        sources=tuple(
            WebAccountingReference(
                operation_id=UUID(int=1000 + number * 10 + i),
                binding_sha256=str(i + 1) * 64,
                content_sha256=str(i + 3) * 64,
                endpoint="search" if i == 0 else "extract",
            )
            for i in range(sources)
        ),
        opened_at=opened,
        deadline_at=opened + timedelta(seconds=1800),
    )
    raw = (
        value.model_dump_json(exclude={"lookups", "closed_at", "close_reason"})
        .encode()
        .hex()
    )
    proof.run(
        "seed-synthetic-parent-" + str(number),
        f"INSERT INTO gmi.product_jobs VALUES('{value.owner_user_id}','{value.request_id}');",
        role="postgres",
    )
    proof.run(
        "seal-wait-" + str(number),
        "INSERT INTO gmi.official_web_accounting_waits(owner_user_id,request_id,scope_content,scope_sha256,scope,"
        "original_worker_id,original_fence,opened_at,deadline_at) SELECT "
        f"'{value.owner_user_id}','{value.request_id}',body,encode(sha256(body),'hex'),convert_from(body,'UTF8')::jsonb,"
        f"'{identity(900)}',7,'{value.opened_at.isoformat()}','{value.deadline_at.isoformat()}' FROM "
        f"(SELECT gmi.news_binding_canonical(convert_from(decode('{raw}','hex'),'UTF8')::jsonb,0) AS body) canonical;",
    )
    return value


def read(
    proof: HistoryProof, value: OfficialWebAccountingWait, name: str
) -> OfficialWebAccountingWait:
    encoded = proof.run(
        name,
        f"SELECT encode(gmi.read_official_web_accounting_wait_internal('{value.owner_user_id}','{value.request_id}'),'hex')",
    )
    return OfficialWebAccountingWait.model_validate_json(bytes.fromhex(encoded))


def predicate(value: OfficialWebAccountingWait) -> str:
    return f"owner_user_id='{value.owner_user_id}' AND request_id='{value.request_id}'"


def claim_sql(
    value: OfficialWebAccountingWait,
    ordinal: int,
    *,
    offset: int = 0,
    worker: int = 950,
) -> str:
    claimed = value.opened_at + timedelta(seconds=offset)
    return (
        "INSERT INTO gmi.official_web_accounting_lookups(owner_user_id,request_id,ordinal,lookup_id,worker_id,claimed_at,lease_expires_at) VALUES("
        f"'{value.owner_user_id}','{value.request_id}',{ordinal},'{identity(3000 + int(value.request_id) * 10 + ordinal)}',"
        f"'{identity(worker)}','{claimed.isoformat()}','{(claimed + timedelta(seconds=100)).isoformat()}')"
    )


def complete_sql(
    value: OfficialWebAccountingWait,
    ordinal: int,
    *,
    matched: bool = False,
    offset: int = 1,
) -> str:
    ending = (value.opened_at + timedelta(seconds=offset)).isoformat()
    evidence = (
        ",log_response_sha256='"
        + "e" * 64
        + "',matched_operations=ARRAY["
        + ",".join(f"'{r.operation_id}'::uuid" for r in value.sources)
        + "]"
        if matched
        else ""
    )
    return (
        f"UPDATE gmi.official_web_accounting_lookups SET finished_at='{ending}',outcome='{'matched' if matched else 'missing'}'"
        + evidence
        + f" WHERE {predicate(value)} AND ordinal={ordinal}"
    )


def verify(proof: HistoryProof) -> dict[str, Any]:
    install(proof)
    acl = json.loads(
        proof.run(
            "independent-private-acl",
            "SELECT jsonb_build_object('private',(SELECT bool_and(relrowsecurity AND relforcerowsecurity "
            "AND NOT has_table_privilege('gmi_authenticated_runtime',oid,'SELECT,INSERT,UPDATE,DELETE')) "
            "FROM pg_class WHERE relnamespace='gmi'::regnamespace AND relname IN "
            "('official_web_accounting_waits','official_web_accounting_lookups')),"
            "'runtime_helpers',(SELECT bool_or(has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE')) "
            "FROM pg_proc WHERE pronamespace='gmi'::regnamespace),"
            "'owner_schema_create',has_schema_privilege('gmi_auth_function_owner','gmi','CREATE'))",
            role="postgres",
        )
    )
    assert acl == dict(private=True, runtime_helpers=False, owner_schema_create=False)
    first = seed(proof, 1)
    assert read(proof, first, "independent-original-scope") == first
    for table in sql.TABLES:
        proof.run(
            "runtime-direct-denied-" + table,
            f"SELECT * FROM gmi.{table}",
            role="gmi_authenticated_runtime",
            error="42501",
        )
    proof.run(
        "runtime-private-helper-denied",
        f"SELECT gmi.read_official_web_accounting_wait_internal('{first.owner_user_id}','{first.request_id}')",
        role="gmi_authenticated_runtime",
        error="42501",
    )
    proof.run("first-committed-claim", claim_sql(first, 1))
    claimed = read(proof, first, "claim-readback")
    assert len(claimed.lookups) == 1 and claimed.lookups[0].finished_at is None
    proof.run(
        "unfinished-claim-cannot-get-next-ordinal",
        claim_sql(first, 2, worker=951),
        error="bounded history",
    )
    proof.run(
        "active-lookup-prevents-wait-closure",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='cancelled' WHERE {predicate(first)}",
        error="unresolved lookup",
    )
    second = seed(proof, 2)
    proof.run(
        "worker-cannot-own-two-pending-lookups", claim_sql(second, 1), error="23505"
    )
    proof.run(
        "scope-cannot-be-rewritten",
        f"UPDATE gmi.official_web_accounting_waits SET original_fence=8 WHERE {predicate(first)}",
        role="postgres",
        error="rewrites scope",
    )
    proof.run(
        "lookup-identity-cannot-be-rewritten",
        f"UPDATE gmi.official_web_accounting_lookups SET worker_id='{identity(951)}' WHERE {predicate(first)}",
        role="postgres",
        error="rewrites history",
    )
    proof.run("ordinary-missing-completion", complete_sql(first, 1))
    proof.run(
        "finished-history-cannot-be-rewritten",
        complete_sql(first, 1, matched=True),
        error="rewrites history",
    )
    proof.run(
        "no-catch-up-after-completion",
        claim_sql(first, 2, offset=2, worker=951),
        error="fixed schedule",
    )
    proof.run(
        "missing-receipt-not-ready",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='ready' WHERE {predicate(first)}",
        error="unresolved lookup",
    )
    proof.run(
        "unexpired-wait-cannot-expire",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='expired' WHERE {predicate(first)}",
        error="unresolved lookup",
    )
    proof.run(
        "bounded-cancel-close",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='cancelled' WHERE {predicate(first)}",
    )
    proof.run(
        "closed-wait-cannot-reopen",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=NULL,close_reason=NULL WHERE {predicate(first)}",
        error="rewrites scope",
    )
    proof.run(
        "closed-wait-cannot-be-deleted",
        f"DELETE FROM gmi.official_web_accounting_waits WHERE {predicate(first)}",
        role="postgres",
        error="rewrites scope",
    )
    proof.run(
        "lookup-history-cannot-be-deleted",
        f"DELETE FROM gmi.official_web_accounting_lookups WHERE {predicate(first)}",
        role="postgres",
        error="immutable",
    )
    # Backdated synthetic claims avoid waiting real minutes without changing SQL clocks.
    schedule = seed(proof, 3, age=1600)
    for ordinal, offset in enumerate((0, 301, 900, 1500), 1):
        proof.run(
            f"scheduled-claim-{ordinal}", claim_sql(schedule, ordinal, offset=offset)
        )
        proof.run(
            f"scheduled-completion-{ordinal}",
            complete_sql(schedule, ordinal, offset=offset + 1),
        )
    proof.run(
        "no-fifth-lookup", claim_sql(schedule, 5, offset=1502), error="bounded history"
    )
    assert len(read(proof, schedule, "four-ordinals-retained").lookups) == 4
    crashed = seed(proof, 4, age=500)
    proof.run("simulate-lost-process-claim", claim_sql(crashed, 1))
    proof.run(
        "no-replay-of-lost-ordinal",
        claim_sql(crashed, 2, offset=300, worker=951),
        error="bounded history",
    )
    proof.run(
        "record-expired-claim-not-free-call",
        f"UPDATE gmi.official_web_accounting_lookups SET finished_at=clock_timestamp(),outcome='abandoned' WHERE {predicate(crashed)}",
    )
    now_offset = int((datetime.now(UTC) - crashed.opened_at).total_seconds())
    proof.run(
        "restart-cannot-catch-up-immediately",
        claim_sql(crashed, 2, offset=now_offset, worker=951),
        error="fixed schedule",
    )
    history = read(proof, crashed, "lost-claim-retained")
    assert (
        history.lookups[0].outcome == "abandoned" and history.next_lookup_at is not None
    )
    ended = history.lookups[0].finished_at
    assert ended is not None
    assert history.next_lookup_at >= ended + timedelta(seconds=300)
    ready = seed(proof, 5, sources=2)
    proof.run("two-source-claim", claim_sql(ready, 1, worker=951))
    proof.run(
        "unknown-operation-rejected",
        f"UPDATE gmi.official_web_accounting_lookups SET finished_at=clock_timestamp(),outcome='matched',log_response_sha256='{'e' * 64}',matched_operations=ARRAY['{identity(8888)}'::uuid] WHERE {predicate(ready)}",
        error="differ from scope",
    )
    proof.run(
        "duplicate-operation-rejected",
        f"UPDATE gmi.official_web_accounting_lookups SET finished_at=clock_timestamp(),outcome='matched',log_response_sha256='{'e' * 64}',matched_operations=ARRAY['{ready.sources[0].operation_id}'::uuid,'{ready.sources[0].operation_id}'::uuid] WHERE {predicate(ready)}",
        error="differ from scope",
    )
    proof.run("record-exact-matches", complete_sql(ready, 1, matched=True))
    proof.run(
        "close-metadata-ready",
        f"UPDATE gmi.official_web_accounting_waits SET closed_at=clock_timestamp(),close_reason='ready' WHERE {predicate(ready)}",
    )
    assert read(proof, ready, "ready-history-readback").close_reason == "ready"
    counts = json.loads(
        proof.run(
            "independent-history-counts",
            "SELECT jsonb_build_object('waits',(SELECT count(*) FROM gmi.official_web_accounting_waits),'lookups',(SELECT count(*) FROM gmi.official_web_accounting_lookups),'closed',(SELECT count(*) FROM gmi.official_web_accounting_waits WHERE closed_at IS NOT NULL))",
        )
    )
    assert counts == dict(waits=5, lookups=7, closed=2)
    return dict(
        database=DATABASE,
        acl=acl,
        retained=counts,
        native_checks=len(proof.calls),
        full_migration=False,
        fee_or_model_readiness=False,
        provider_calls=0,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new output in an existing evidence directory.")
    proof = HistoryProof(args.container, args.output)
    try:
        result = verify(proof)
    except BaseException as error:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    failure_class=type(error).__name__,
                    calls=proof.calls,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(dict(status="passed", summary=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

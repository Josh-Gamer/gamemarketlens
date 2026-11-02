"""Native shared-web queue proof; synthetic saved plans and authentication.

Actual source queue, original-proof and job lease/phase bodies execute. Full
checkpoint derivation and login issuance are fixture boundaries, not acceptance.
No HTTP/model, provider key, production connection or source dispatch occurs.
"""

# Fixed synthetic SQL and bounded parameter values only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from gamalytic_allowance_postgresql import Proof, encoded, identity
from official_web_collection_postgresql import byte_sql, initial, parse
from official_web_completion_postgresql import context, seed_job
from official_web_completion_postgresql import install as completion_install
from official_web_money_recovery_postgresql import readback
from official_web_product_postgresql import seed, statement

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import WebPagePermission
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_request import (
    OfficialWebExtract,
    OfficialWebSearch,
    WebCandidate,
)
from game_market_intel.storage.postgresql import official_web_source_schedule as web
from game_market_intel.storage.postgresql import product_job_phase_schema as checkpoint
from game_market_intel.storage.postgresql import product_job_phase_source as phase
from game_market_intel.storage.postgresql import source_schedule_schema as queue

if TYPE_CHECKING:
    from test_official_web_source_schedule import PREDECESSORS
else:
    from tests.unit.test_official_web_source_schedule import PREDECESSORS


def definitions() -> tuple[tuple[str, str], ...]:
    return (
        (web.REQUIRE_SIGNATURE, web.REQUIRE),
        *(
            (signature, transform(previous))
            for signature, transform, previous in PREDECESSORS
        ),
    )


def install(proof: Proof) -> None:
    completion_install(proof)
    proof.run(
        "install-shared-source-successor",
        checkpoint.DDL
        + queue.DDL
        + web.DDL
        + """
CREATE ROLE gmi_operator_runtime NOLOGIN;
CREATE TABLE gmi.uniform_research_policies(revision integer PRIMARY KEY,sha256 text UNIQUE,content bytea,policy jsonb);
CREATE TABLE gmi.uniform_research_control(singleton integer PRIMARY KEY,revision integer,enabled boolean);
CREATE TABLE gmi.competition_collection_runs(run_id uuid);
CREATE TABLE gmi.news_collection_runs(run_id uuid);
CREATE TABLE gmi.gamalytic_collection_records(operation_id uuid);
CREATE TABLE gmi.gamalytic_collection_phases(operation_id uuid);
CREATE FUNCTION gmi.validate_product_job_checkpoint(job gmi.product_jobs,content bytea)
RETURNS jsonb LANGUAGE plpgsql AS $$ BEGIN
 IF content IS DISTINCT FROM job.execution_checkpoint_content
 OR encode(sha256(content),'hex') IS DISTINCT FROM job.execution_checkpoint_sha256
 THEN RAISE EXCEPTION 'Synthetic checkpoint mismatch.'; END IF;
 RETURN convert_from(content,'UTF8')::jsonb; END $$;
CREATE FUNCTION gmi.product_job_authorization_state(job gmi.product_jobs,p_fresh boolean)
RETURNS text LANGUAGE sql AS $$ SELECT 'authorized'::text $$;
"""
        + phase.PHASE
        + ";".join(queue.security_statements())
        + ";"
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            for signature, _ in definitions()
        )
        + f"GRANT EXECUTE ON FUNCTION gmi.{queue.SIGNATURE} TO gmi_authenticated_runtime;"
        "GRANT SELECT ON gmi.uniform_research_policies,gmi.uniform_research_control,"
        "gmi.competition_collection_runs,gmi.news_collection_runs,"
        "gmi.gamalytic_collection_records,gmi.gamalytic_collection_phases TO gmi_auth_function_owner;",
        role="postgres",
    )


def candidate(number: int) -> OfficialWebCollectionRecord:
    raw = initial(number)
    b = raw.binding
    quote = b.supplier_quote.model_copy(update={"reserve_usd_nano": 40})
    request = b.request
    permissions = b.page_permissions
    if number == 3:
        assert isinstance(request, OfficialWebSearch)
        url = "https://studio.example.com/update"
        request = OfficialWebExtract(
            search=request,
            search_response_sha256="b" * 64,
            pages=(WebCandidate(ordinal=0, title="Synthetic page", url=url),),
        )
        permissions = (WebPagePermission(url=url, permission=b.provider_permission),)
    bound = b.model_validate(
        {
            **b.model_dump(),
            "supplier_quote": quote,
            "request": request,
            "page_permissions": permissions,
        }
    )
    return raw.model_validate({**raw.model_dump(), "binding": bound})


def seed_call(
    proof: Proof,
    number: int,
    policy: dict[str, Any],
    *,
    journal: OfficialWebCollectionRecord | None = None,
) -> OfficialWebCollectionRecord:
    # 75 inherited + 3*40 synthetic held units fit the unchanged 225 risk ceiling.
    # Build the exact plan before the initial immutable product INSERT.
    before, journal = seed(
        proof,
        number,
        journal if journal is not None else candidate(number),
        policy=policy,
        plan_version="automatic-research-plan-v7",
    )
    b = journal.binding
    checkpoint_value = {
        "current": {
            "phase": "news",
            "started_at": b.created_at.isoformat(),
            "deadline_at": b.deadline_at.isoformat(),
        },
    }
    seed_job(proof, journal)
    proof.run(
        "seed-synthetic-current-phase",
        f"UPDATE gmi.product_jobs SET execution_checkpoint_content={byte_sql(encoded(checkpoint_value).encode())},"
        f"execution_checkpoint_sha256='{fingerprint(checkpoint_value)}',"
        f"lease_expires_at=clock_timestamp()+interval '5 minutes' WHERE owner_user_id='{b.owner_user_id}';",
        role="postgres",
    )
    command, _ = statement(before, 1, journal, "register")
    saved = proof.run(
        "register-with-original-proof", context(journal) + command, owner=number
    )
    assert parse(saved) == journal
    return journal


def turn(
    journal: OfficialWebCollectionRecord,
    action: str,
    *,
    step: str | None = None,
) -> str:
    b = journal.binding
    if step is None:
        step = (
            "official-web-search"
            if isinstance(b.request, OfficialWebSearch)
            else "official-web-extract"
        )
    return context(journal) + (
        f"SELECT gmi.source_turn_command('{b.owner_user_id}','{identity(9000 + b.owner_user_id.int)}',"
        f"'{b.operation_id}','tavily','report','{step}','{action}',120000)"
    )


def verify(proof: Proof) -> dict[str, Any]:
    install(proof)
    sample = candidate(1).binding
    policy = {
        "version": "uniform-research-policy-v9",
        "starts_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
        "expires_at": None,
        "official_web": {
            "provider_permission": {
                **sample.provider_permission.model_dump(mode="json"),
                "expires_at": None,
            },
            "search_quote": sample.supplier_quote.model_dump(mode="json"),
            "extract_quote": sample.supplier_quote.model_dump(mode="json"),
        },
    }
    content = encoded(policy).encode()
    proof.run(
        "seed-synthetic-current-policy",
        f"INSERT INTO gmi.uniform_research_policies VALUES(1,'{fingerprint(policy)}',{byte_sql(content)},"
        f"convert_from({byte_sql(content)},'UTF8')::jsonb);"
        "INSERT INTO gmi.uniform_research_control VALUES(1,1,true)",
        role="postgres",
    )
    a, b, c = (seed_call(proof, n, policy) for n in (1, 2, 3))
    baseline = readback(proof, "before-queue")
    for label, sql, owner, error in (
        (
            "foreign-owner",
            turn(a, "enter"),
            2,
            "Product source context unavailable.",
        ),
        (
            "wrong-source-step",
            turn(a, "enter", step="official-web-extract"),
            1,
            "Web source step unavailable.",
        ),
        (
            "revoked-session",
            "SET LOCAL app.synthetic_revoked='true';" + turn(a, "enter"),
            1,
            "Product execution authentication unavailable.",
        ),
        (
            "old-worker",
            context(a)
            + f"SET LOCAL app.product_job_worker='{identity(99)}';SELECT gmi.require_official_web_source_turn('{a.binding.owner_user_id}','{a.binding.operation_id}')",
            1,
            "Product job execution lease unavailable.",
        ),
    ):
        proof.run(label, sql, owner=owner, error=error)
    assert readback(proof, "refusals-preserve-accounting") == baseline

    def expect(
        label: str, record: OfficialWebCollectionRecord, action: str, outcome: str
    ) -> None:
        result = proof.run(
            label,
            turn(record, action),
            owner=record.binding.owner_user_id.int,
            role="gmi_authenticated_runtime",
        )
        assert json.loads(result)["outcome"] == outcome

    expect("first-account-running", a, "enter", "running")
    expect("second-account-waits-same-supplier", b, "enter", "waiting")
    expect("third-account-waits-same-supplier", c, "enter", "waiting")
    expect("duplicate-does-not-admit", a, "enter", "source_queue_duplicate")
    proof.run(
        "revoked-policy-refuses-claim",
        "UPDATE gmi.uniform_research_control SET enabled=false;" + turn(b, "claim"),
        owner=2,
        role="postgres",
        error="Web source phase or original authority unavailable.",
    )
    proof.run(
        "takeover-refuses-old-claim",
        f"UPDATE gmi.product_jobs SET worker_id='{identity(99)}',fence=fence+1 WHERE owner_user_id='{b.binding.owner_user_id}';"
        + turn(b, "claim"),
        owner=2,
        role="postgres",
        error="Web source phase or original authority unavailable.",
    )
    proof.run(
        "lease-expiry-refuses-claim",
        f"UPDATE gmi.product_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE owner_user_id='{b.binding.owner_user_id}';"
        + turn(b, "claim"),
        owner=2,
        role="postgres",
        error="Product job execution lease unavailable.",
    )
    closed = proof.run(
        "cancellation-can-close-under-revocation",
        "SET LOCAL app.synthetic_revoked='true';" + turn(a, "cancel"),
        owner=1,
        role="gmi_authenticated_runtime",
    )
    assert json.loads(closed)["outcome"] == "closed"
    expect("fair-next-owner", b, "claim", "running")
    expect("remaining-owner-still-waits", c, "claim", "waiting")
    expect("finish-second", b, "finish", "closed")
    expect("fair-final-owner", c, "claim", "running")
    expect("finish-third", c, "finish", "closed")
    assert readback(proof, "queue-never-dispatches-or-changes-money") == baseline
    rows = json.loads(
        proof.run(
            "independent-queue-state",
            "SELECT jsonb_agg(jsonb_build_object('owner',owner_user_id,'state',state,"
            "'provider',provider,'service_seconds',service_seconds,'parent_deadline',parent_deadline,"
            "'lease_until',lease_until) ORDER BY owner_user_id) FROM gmi.source_turns",
            role="postgres",
        )
    )
    assert [row["state"] for row in rows] == ["cancelled", "finished", "finished"]
    assert all(
        row["provider"] == "tavily" and row["service_seconds"] == 30 for row in rows
    )
    bodies = definitions()
    stored = json.loads(
        proof.run(
            "independent-definition-readback",
            "SELECT jsonb_agg(jsonb_build_object('name',p.oid::regprocedure::text,'body',prosrc,"
            "'owner',pg_get_userbyid(proowner),'config',proconfig,'definer',prosecdef,"
            "'runtime',has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')))"
            " FROM pg_proc p WHERE p.oid IN("
            + ",".join(f"'gmi.{sig}'::regprocedure" for sig, _ in bodies)
            + ")",
            role="postgres",
        )
    )
    assert len(stored) == len(bodies)
    for signature, body in bodies:
        actual = next(row for row in stored if row["name"] == "gmi." + signature)
        match = re.search(r"AS \$([a-z_]+)\$(.*?)\$\1\$;", body, re.S)
        assert match is not None and actual["body"] == match.group(2)
        assert actual["owner"] == "gmi_auth_function_owner"
        assert actual["config"] == ["search_path=pg_catalog, gmi, pg_temp"]
        assert actual["runtime"] is (signature == queue.SIGNATURE)
    return {
        "accounting": baseline,
        "queue": rows,
        "definitions": stored,
        "scope": "real queue/job/lease/phase bodies; synthetic checkpoint derivation, parents and password authority",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    proof.check_container()
    try:
        result = verify(proof)
    except Exception:
        args.output.write_text(
            json.dumps({"status": "failed", "calls": proof.calls}, indent=2),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps(
            {"status": "passed", "calls": proof.calls, "readback": result}, indent=2
        ),
        encoding="utf-8",
    )
    print(json.dumps({"status": "passed", "operations": len(proof.calls)}))


if __name__ == "__main__":
    main()

"""Networkless atomic mixed absence proof with explicit synthetic parents.

Actual source chains, posted money, publication, immutable absence, handoff and
saved readback run in PostgreSQL. Login/original admission and the fixture's
checkpoint/state validators are synthetic; typed Python checks independently
validate before/after. Full worker and production acceptance remain separate.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.event_absence import (
    EventAbsenceEvidence,
    EventAbsenceSeal,
    SavedEventAbsence,
)
from game_market_intel.research_reports.saved_events import SavedEventWeb
from game_market_intel.sources.official_web_projection import project_web_search
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.storage.postgresql import daily_product_schema as daily
from game_market_intel.storage.postgresql import event_absence_publication as sql
from game_market_intel.storage.postgresql import news_absence_publication as legacy
from game_market_intel.storage.postgresql import product_job_news_handoff as handoff
from game_market_intel.storage.postgresql.news_outcome import RawEventPublicationCapture
from tools.verification import event_runtime_postgresql as runtime_sql
from tools.verification.event_model_fees_postgresql import install
from tools.verification.event_model_records_postgresql import Fixture
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.official_web_collection_postgresql import byte_sql

# Fixed synthetic fixture statements only.
# ruff: noqa: E501


def install_publication(proof: Proof) -> None:
    definitions = (*sql.definitions(), (handoff.SIGNATURE, handoff.HANDOFF))
    immutable = sql.immutable(legacy.immutable(daily.IMMUTABLE))
    immutable = immutable[: immutable.index("REVOKE ALL")].replace(
        "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1
    )
    proof.run(
        "install-private-absence-and-explicit-parent-fixture-gaps",
        sql.DDL
        + """
ALTER TABLE gmi.automatic_reports ADD COLUMN lifecycle_state text DEFAULT 'active';
CREATE TABLE gmi.automatic_report_artifacts(owner_user_id uuid,report_id text,artifact_kind text,sha256 text,content bytea);
CREATE TABLE gmi.application_sessions(session_id uuid,user_id uuid,idle_expires_at timestamptz,absolute_expires_at timestamptz);
GRANT SELECT ON gmi.automatic_reports,gmi.automatic_report_artifacts,gmi.application_sessions TO gmi_auth_function_owner;
GRANT INSERT ON gmi.product_job_events TO gmi_auth_function_owner;
GRANT UPDATE(collection_receipts,state,revision,updated_at,closed_at)
    ON gmi.news_collection_runs TO gmi_auth_function_owner;
-- This fixture does not claim whole checkpoint validation. Before/after values
-- are independently checked by ProductJobCheckpoint in the verifier.
CREATE OR REPLACE FUNCTION gmi.validate_product_job_checkpoint(job gmi.product_jobs,content bytea)
RETURNS jsonb LANGUAGE plpgsql AS $$ DECLARE v jsonb:=convert_from(content,'UTF8')::jsonb; BEGIN
IF v->>'version' IS DISTINCT FROM 'product-job-checkpoint-v3'
THEN RAISE EXCEPTION 'Synthetic typed checkpoint version differs.'; END IF;
RETURN v; END $$;
"""
        + "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in definitions
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in definitions
        )
        + immutable,
        role="postgres",
    )


def snapshot(proof: Proof, name: str) -> dict[str, Any]:
    return json.loads(
        proof.run(
            name,
            "SELECT jsonb_build_object("
            "'attempt',(SELECT state FROM gmi.daily_product_attempts),"
            "'usage',(SELECT usage FROM gmi.daily_product_days),"
            "'reports',(SELECT count(*) FROM gmi.saved_news_outcomes),"
            "'audit',(SELECT count(*) FROM gmi.daily_product_events),"
            "'job',(SELECT jsonb_build_object('state',state,'fence',fence,'revision',revision,"
            "'checkpoint',convert_from(execution_checkpoint_content,'UTF8')::jsonb) FROM gmi.product_jobs),"
            "'sources',(SELECT jsonb_agg(encode(content,'hex') ORDER BY operation_id) FROM gmi.official_web_collection_records),"
            "'model_operations',(SELECT count(*) FROM gmi.news_model_operations))",
            role="postgres",
        )
    )


def catalog(proof: Proof) -> None:
    for signature, body in sql.definitions():
        actual = json.loads(
            proof.run(
                "catalog-" + signature.split("(")[0],
                "SELECT jsonb_build_object('body',prosrc,'owner',pg_get_userbyid(proowner),'definer',prosecdef,"
                "'config',proconfig,'runtime',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE')) "
                f"FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure",
                role="postgres",
            )
        )
        match = re.search(r"AS \$(\w+)\$(.*?)\$\1\$", body, re.S)
        assert match is not None
        assert actual == {
            "body": match.group(2),
            "owner": "gmi_auth_function_owner",
            "definer": False,
            "config": ["search_path=pg_catalog, gmi, pg_temp"],
            "runtime": False,
        }


def verify(proof: Proof, *, usable: bool, runtime: bool = False) -> dict[str, Any]:
    install(proof)
    install_publication(proof)
    if runtime:
        runtime_sql.install(proof)
    f = Fixture(proof)
    owner, attempt, run = f.attempt.owner_user_id, f.attempt.attempt_id, f.steam.run_id
    original = f.captured.original_bytes
    original_hash = f.attempt.original.content_sha256 if f.attempt.original else ""
    auth = f.probe.worker.authorization
    proof.run(
        "seed-owned-original-and-original-session",
        f"UPDATE gmi.product_jobs SET report_id='{f.steam.report_id}' WHERE owner_user_id='{owner}';"
        f"INSERT INTO gmi.automatic_report_artifacts VALUES('{owner}','{f.steam.report_id}','json','{original_hash}',{byte_sql(original)});"
        f"INSERT INTO gmi.application_sessions VALUES('{auth.session}','{owner}',"
        f"'{auth.admission_deadline.isoformat()}','{auth.admission_deadline.isoformat()}');",
        role="postgres",
    )
    absence_input = f"SELECT encode(gmi.read_event_absence_input_internal('{owner}','{attempt}'),'hex')"
    proof.run(
        "missing-source-cannot-publish",
        f.bound + absence_input,
        owner=1,
        error="expected source inventory",
    )
    if usable:
        f.collect()
        before = snapshot(proof, "substantive-before")
        proof.run(
            "usable-web-cannot-be-omitted",
            f.bound + absence_input,
            owner=1,
            error="requires usable unique substantive evidence",
        )
        assert snapshot(proof, "substantive-after") == before
        catalog(proof)
        return {
            "usable_refused": True,
            "models": before["model_operations"],
            "reports": before["reports"],
        }
    f.advance(f.journal, "register")
    f.advance(f.journal.dispatch(datetime.now(UTC)), "dispatch")
    request = f.journal.binding.request
    assert isinstance(request, OfficialWebSearch)
    body = encoded({"query": request.query, "results": []}).encode()
    f.observed(body)
    f.advance(
        f.journal.project(
            project_web_search(body, request, datetime.now(UTC)), datetime.now(UTC)
        ),
        "project",
    )
    proof.run(
        "unknown-money-is-not-empty-success",
        f.bound + absence_input,
        owner=1,
        error="source accounting unavailable",
    )
    f.settle()
    evidence = EventAbsenceEvidence(
        before=f.captured,
        policy=f.captured.execution.policy,
        quote=f.probe.quote,
        checkpoint=f.probe.checkpoint,
        worker=f.probe.worker,
        journal=f.steam,
        projections=f.projections,
        web=(f.journal,),
        attempt=f.attempt,
    )
    stamp = datetime.now(UTC)
    if runtime:
        raw = proof.run(
            "runtime-known-absence-capture",
            f.bound
            + f"SELECT gmi.capture_event_publication('{owner}','{run}',{f.steam.revision},false)",
            owner=1,
            role="gmi_authenticated_runtime",
        )
        captured = RawEventPublicationCapture(
            raw.encode(), f.steam, f.projections, False
        ).validate()
        assert captured.web == evidence.web and captured.ledger.attempt == f.attempt
        assert captured.ledger.completion is None
        stamp = captured.ledger.captured_at
    saved = SavedEventAbsence.capture(evidence, now=stamp)
    payload = saved.to_bytes()
    publish_name = (
        "publish_news_absence" if runtime else "publish_event_absence_internal"
    )
    publish = f"SELECT gmi.{publish_name}('{owner}','{run}',{f.steam.revision},{byte_sql(payload)})"
    before = snapshot(proof, "before-publication")
    assert json.loads(
        proof.run(
            "metadata-parity",
            f"SELECT gmi.saved_event_web_metadata_internal('{owner}','{attempt}')",
            owner=1,
        )
    ) == [SavedEventWeb.capture(f.journal).model_dump(mode="json")]
    proof.run(
        "runtime-cannot-call-private-publication",
        f.bound
        + publish.replace(
            "gmi.publish_news_absence(", "gmi.publish_event_absence_internal("
        ),
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )
    proof.run(
        "wrong-owner", f.bound + publish, owner=2, error="publication unavailable"
    )
    proof.run(
        "revoked-session",
        f.bound + "SET LOCAL app.synthetic_revoked='true';" + publish,
        owner=1,
        error="execution authentication unavailable",
    )
    proof.run(
        "stale-worker",
        f.bound + "SET LOCAL app.product_job_fence='999';" + publish,
        owner=1,
        error="execution lease unavailable",
    )
    changed = saved.model_dump(mode="json")
    changed["proof"]["collection_sha256"] = "0" * 64
    altered = f"SELECT gmi.{publish_name}('{owner}','{run}',{f.steam.revision},{byte_sql(encoded(changed).encode())})"
    proof.run("changed-proof", f.bound + altered, owner=1, error="independent capture")
    # A failure after the save and daily updates must roll the entire transaction back.
    proof.run(
        "inject-post-write-handoff-failure",
        """
CREATE FUNCTION gmi.probe_reject_handoff() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF current_setting('app.probe_handoff_failure',true)='true' THEN RAISE EXCEPTION 'Injected handoff failure'; END IF; RETURN NEW; END $$;
CREATE TRIGGER probe_reject_handoff BEFORE UPDATE ON gmi.product_jobs FOR EACH ROW EXECUTE FUNCTION gmi.probe_reject_handoff();
""",
        role="postgres",
    )
    proof.run(
        "atomic-handoff-failure",
        f.bound + "SET LOCAL app.probe_handoff_failure='true';" + publish,
        owner=1,
        error="Injected handoff failure",
    )
    assert snapshot(proof, "rollback-preserves-all") == before
    result = json.loads(
        proof.run(
            "publish-known-mixed-absence",
            f.bound + publish,
            owner=1,
            role="gmi_authenticated_runtime" if runtime else "gmi_auth_function_owner",
        )
    )
    assert EventAbsenceSeal.model_validate_json(
        encoded(result["seal"])
    ) == saved.validate_creation(evidence)
    checkpoint = ProductJobCheckpoint.model_validate_json(encoded(result["checkpoint"]))
    assert checkpoint.completed[-1].reference.kind == "news_absence"
    after = snapshot(proof, "independent-published-readback")
    actual = ProductAttempt.model_validate_json(encoded(after["attempt"]))
    assert actual == f.attempt.accept_news_absence(saved.proof)
    usage = DailyUsage.from_attempts(actual.owner_user_id, actual.window, (actual,))
    assert after["usage"] == usage.model_dump(mode="json")
    assert after["sources"] == before["sources"] and after["model_operations"] == 0
    assert after["reports"] == 1 and after["audit"] == before["audit"] + 1
    assert usage.paid_attempts == 1 and usage.successful_reports == 0
    replay = json.loads(proof.run("publication-replay", f.bound + publish, owner=1))
    assert replay == result and snapshot(proof, "replay-preserves-all") == after
    read_name = (
        "read_saved_news_outcome" if runtime else "read_saved_event_absence_internal"
    )
    query = f"SELECT jsonb_build_object('content',encode(content,'hex'),'seal',seal) FROM gmi.{read_name}('{owner}','{saved.proof.original.report_id}','{run}')"
    read = json.loads(
        proof.run(
            "owned-saved-read",
            query,
            owner=1,
            role="gmi_authenticated_runtime" if runtime else "gmi_auth_function_owner",
        )
    )
    assert bytes.fromhex(read["content"]) == payload
    assert (
        SavedEventAbsence.model_validate_json(
            bytes.fromhex(read["content"])
        ).validate_read(
            original,
            context=f.probe.worker.product,
            seal=EventAbsenceSeal.model_validate_json(encoded(read["seal"])),
            attempt=actual,
            now=datetime.now(UTC),
        )
        == saved
    )
    proof.run("cross-owner-read", query, owner=2, error="read unavailable")
    proof.run(
        "revoked-read",
        "SET LOCAL app.synthetic_revoked='true';" + query,
        owner=1,
        error="read unavailable",
    )
    proof.run(
        "sealed-proof-immutable",
        f"UPDATE gmi.daily_product_attempts SET state=state||'{encoded({'news_absence': None})}'::jsonb,revision=revision+1,updated_at=clock_timestamp() WHERE owner_user_id='{owner}'",
        role="postgres",
        error="News absence proof is immutable",
    )
    # Historical reference proves no execution clock is required; no clock is
    # renewed or task reset. The normal reader's privacy guard stays independent.
    proof.run(
        "historical-reference",
        f"SELECT gmi.event_absence_reference_internal('{owner}','{attempt}','{(actual.expires_at + timedelta(days=365)).isoformat()}')",
        owner=1,
    )
    catalog(proof)
    if runtime:
        runtime_sql.catalog(proof)
    return {
        "runtime_wrappers": runtime,
        "published": 1,
        "model_operations": 0,
        "attempts": usage.paid_attempts,
        "successful_reports": usage.successful_reports,
        "held_before": before["usage"]["held_units"],
        "held_after": usage.held_units,
        "spent": usage.spent_units,
        "unknown_credit_preserved": f.journal.credits is None,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--usable", action="store_true")
    parser.add_argument("--runtime", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof = Proof(args.container, args.output / "calls.json")
    proof.check_container()
    result = verify(proof, usable=args.usable, runtime=args.runtime)
    (args.output / "result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"calls": len(proof.calls), **result}))


if __name__ == "__main__":
    main()

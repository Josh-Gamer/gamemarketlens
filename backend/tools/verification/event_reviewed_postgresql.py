"""Native reviewed mixed publication with synthetic parents and model responses.

Real source/money/model-ledger functions, atomic save/handoff and historical
reading run in a networkless database. Login/original admission, checkpoint/state
validators and model outputs are synthetic; this is not full-worker acceptance.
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
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.event_wording import EventWording
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.news_events import NewsEventQuote
from game_market_intel.research_reports.news_review import (
    NewsEventDecision,
    NewsEventDraft,
    NewsEventReview,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.saved_events import (
    EventJournalSeal,
    SavedEventOutcome,
    SavedEventWeb,
)
from game_market_intel.research_reports.saved_news import NewsModelCompletion
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.postgresql import event_reviewed_publication as sql
from tests.unit.test_news_agents import Client
from tests.unit.test_official_web_evidence import candidate, words
from tools.verification import event_runtime_postgresql as runtime_sql
from tools.verification.event_absence_postgresql import install_publication
from tools.verification.event_absence_postgresql import snapshot as publication_snapshot
from tools.verification.event_model_completion_postgresql import (
    install as install_completion,
)
from tools.verification.event_model_fees_postgresql import snapshot as fee_snapshot
from tools.verification.event_model_fees_postgresql import verify as closed_fixture
from tools.verification.gamalytic_allowance_postgresql import Proof, encoded
from tools.verification.official_web_collection_postgresql import byte_sql
from tools.verification.official_web_completion_postgresql import context

# Only fixed statements and synthetic test identities.
# ruff: noqa: E501


def install(proof: Proof) -> None:
    install_completion(proof)
    install_publication(proof)
    proof.run(
        "install-private-reviewed-publication",
        "".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in sql.definitions()
        )
        + "".join(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC,gmi_authenticated_runtime;"
            for signature, _ in sql.definitions()
        ),
        role="postgres",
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


def verify_saved_guards(
    proof: Proof, owner: str, attempt: str, query: str, reference_at: datetime
) -> None:
    """Reuse the retained result; injected writes must fail and roll back."""
    prefix = f"SET LOCAL app.current_user_id='{owner}';SET LOCAL ROLE gmi_auth_function_owner;"
    proof.run(
        "settled-daily-fee-is-immutable",
        "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{stages,2,actual_units}','999'::jsonb),revision=revision+1,updated_at=clock_timestamp();"
        + prefix
        + query,
        role="postgres",
        error="Daily product evidence is immutable",
    )
    proof.run(
        "changed-model-fee-cannot-read",
        "UPDATE gmi.news_model_operations SET extraction_spent=999;" + prefix + query,
        role="postgres",
        error="sealed completion",
    )
    proof.run(
        "historical-reference-after-execution-deadline",
        f"SELECT gmi.reviewed_event_reference_internal('{owner}','{attempt}','{reference_at.isoformat()}')",
        owner=1,
    )


def verify(
    proof: Proof, *, runtime: bool = False, isolate_quote: bool = False
) -> dict[str, Any]:
    """Publish synthetic reviewed results through the selected SQL boundary."""
    prior = closed_fixture(proof)
    install(proof)
    if runtime:
        runtime_sql.install(proof)
    return verify_prepared(
        proof, prior, runtime=runtime, seed=True, isolate_quote=isolate_quote
    )


def verify_prepared(
    proof: Proof,
    prior: dict[str, Any],
    *,
    runtime: bool,
    seed: bool = False,
    isolate_quote: bool = False,
) -> dict[str, Any]:
    """Continue an intact fixture without new calls, clocks or settlement."""
    before = fee_snapshot(proof, "reviewed-before-publication")
    fee = before["fees"][0]
    owner, attempt = fee["owner_user_id"], fee["attempt_id"]
    web = tuple(
        OfficialWebCollectionRecord.model_validate_json(bytes.fromhex(raw))
        for raw in before["web"]
    )
    web = tuple(
        sorted(
            web,
            key=lambda row: (
                0 if row.binding.request.version == "official-web-search-v1" else 1
            ),
        )
    )
    raw = json.loads(
        proof.run(
            "independent-original-input",
            f"SELECT input FROM gmi.synthetic_web_input WHERE owner_user_id='{owner}'",
            role="postgres",
        )
    )
    captured = AutomaticNewsInput.capture(raw)
    parent = json.loads(
        proof.run(
            "original-job-and-known-collection",
            "SELECT jsonb_build_object('session',j.session_id,'deadline',gmi.news_binding_time(j.session_deadline),"
            "'collection',(to_jsonb(n)-ARRAY['binding_content','session_id','credential_digest','session_policy'])"
            "||jsonb_build_object('version','news-collection-run-v1','created_at',gmi.news_binding_time(n.created_at),"
            "'updated_at',gmi.news_binding_time(n.updated_at),'source_deadline_at',gmi.news_binding_time(n.source_deadline_at),"
            "'closed_at',gmi.news_binding_time(n.closed_at))) "
            f"FROM gmi.product_jobs j JOIN gmi.news_collection_runs n ON n.owner_user_id=j.owner_user_id AND n.attempt_id=j.request_id WHERE j.owner_user_id='{owner}'",
            role="postgres",
        )
    )
    collection = NewsCollectionRun.model_validate_json(encoded(parent["collection"]))
    run = collection.run_id
    if seed:
        proof.run(
            "seed-owned-original-and-current-session",
            f"UPDATE gmi.product_jobs SET report_id='{collection.report_id}' WHERE owner_user_id='{owner}';"
            f"INSERT INTO gmi.automatic_report_artifacts VALUES('{owner}','{collection.report_id}','json','{collection.original_sha256}',{byte_sql(captured.original_bytes)});"
            f"INSERT INTO gmi.application_sessions VALUES('{parent['session']}','{owner}','{parent['deadline']}','{parent['deadline']}');",
            role="postgres",
        )
    bound = context(web[0]) + f"SET LOCAL app.password_deadline='{parent['deadline']}';"
    completion = NewsCompletionInput.model_validate_json(
        proof.run(
            "independent-completed-input",
            bound + f"SELECT gmi.capture_news_model_completion('{owner}','{attempt}')",
            owner=1,
        )
    )
    if runtime:
        completion = runtime_sql.capture(proof, collection, bound, completion)
    events = tuple(
        candidate(row, f"event-{i}") for i, row in enumerate(completion.records)
    )
    draft = NewsEventDraft(
        events=events, limitations=words("Synthetic source-reported update.")
    )
    review = NewsEventReview(
        decisions=tuple(
            NewsEventDecision(
                event_id=e.event_id,
                status="limited",
                reason=EventWording.model_validate(
                    words("Synthetic review; actual quality is not proved.")
                ),
                checked_record_sha256=tuple(q.record_sha256 for q in e.quotes),
            )
            for e in events
        ),
        checked_record_sha256=tuple(r.sha256 for r in completion.records),
        coverage="complete_for_retained_input",
        omitted_record_sha256=(),
        limitations=words("Missing pages remain unknown."),
    )
    if isolate_quote:
        bad_quote = "This synthetic quote is absent from the retained body."
        assert all(
            bad_quote not in row.evidence(owner, completion.closed_at).statement
            for row in completion.records
        )
        excluded = events[0].model_copy(
            update={
                "event_id": "excluded-quote",
                "quotes": (
                    NewsEventQuote(
                        record_sha256=completion.records[0].sha256, text=bad_quote
                    ),
                ),
            }
        )
        draft = draft.model_copy(update={"events": (*draft.events, excluded)})
    client = Client((draft, review))
    # The unmodified two receipts bind the original and reduced review input.
    artifact = generate_news_events(
        completion.records,
        owner_user_id=owner,
        product_request_id=attempt,
        synthetic=True,
        analysis_id=completion.binding.operation_id,
        client=client,
        model=completion.binding.cost.model,
        clock=lambda: completion.closed_at,
        check=lambda: None,
    )
    assert len(client.calls) == 2
    saved = SavedEventOutcome(
        collection=collection,
        web=tuple(SavedEventWeb.capture(r) for r in web),
        model=completion.binding,
        artifact=artifact,
        completed_at=completion.captured_at,
    )
    model_completion = completion.complete(artifact)
    seal = saved._seal(model_completion)
    payload = saved.to_bytes()
    publish_name = (
        "publish_reviewed_news" if runtime else "publish_reviewed_events_internal"
    )
    publish = f"SELECT gmi.{publish_name}('{owner}','{run}',{collection.revision},{byte_sql(payload)})"
    baseline = publication_snapshot(proof, "before-reviewed-save")
    for name, actor, extra, error in (
        ("wrong-owner", 2, "", "publication unavailable"),
        (
            "revoked-session",
            1,
            "SET LOCAL app.synthetic_revoked='true';",
            "authentication unavailable",
        ),
        (
            "stale-worker",
            1,
            "SET LOCAL app.product_job_fence='999';",
            "execution lease unavailable",
        ),
    ):
        proof.run(name, bound + extra + publish, owner=actor, error=error)
    proof.run(
        "runtime-cannot-call-reviewed-private",
        bound
        + publish.replace(
            "gmi.publish_reviewed_news(", "gmi.publish_reviewed_events_internal("
        ),
        owner=1,
        role="gmi_authenticated_runtime",
        error="permission denied",
    )
    for name, changed, error in (
        (
            "extra-envelope-field",
            saved.model_dump(mode="json") | {"untrusted": True},
            "envelope differs",
        ),
        (
            "different-source-coverage",
            saved.model_dump(mode="json") | {"web": []},
            "envelope differs",
        ),
        (
            "wrong-model-binding",
            saved.model_dump(mode="json")
            | {
                "model": saved.model.model_dump(mode="json")
                | {"records_sha256": "0" * 64}
            },
            "envelope differs",
        ),
        (
            "altered-artifact-input",
            saved.model_dump(mode="json")
            | {"artifact": saved.artifact.model_dump(mode="json") | {"records": []}},
            "artifact or completion differs",
        ),
    ):
        command = f"SELECT gmi.{publish_name}('{owner}','{run}',{collection.revision},{byte_sql(encoded(changed).encode())})"
        proof.run(name, bound + command, owner=1, error=error)
    proof.run(
        "inject-post-save-handoff-failure",
        """
CREATE FUNCTION gmi.probe_reviewed_handoff() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF current_setting('app.probe_handoff_failure',true)='true' THEN RAISE EXCEPTION 'Injected reviewed handoff failure'; END IF; RETURN NEW; END $$;
CREATE TRIGGER probe_reviewed_handoff BEFORE UPDATE ON gmi.product_jobs FOR EACH ROW EXECUTE FUNCTION gmi.probe_reviewed_handoff();
""",
        role="postgres",
    )
    proof.run(
        "reviewed-atomic-rollback",
        bound + "SET LOCAL app.probe_handoff_failure='true';" + publish,
        owner=1,
        error="Injected reviewed handoff failure",
    )
    assert publication_snapshot(proof, "failed-reviewed-save-preserves-all") == baseline
    assert fee_snapshot(proof, "failed-reviewed-save-preserves-fees") == before
    result = json.loads(
        proof.run(
            "publish-reviewed-with-page-gap",
            bound + publish,
            owner=1,
            role="gmi_authenticated_runtime" if runtime else "gmi_auth_function_owner",
        )
    )
    assert EventJournalSeal.model_validate_json(encoded(result["seal"])) == seal
    checkpoint = ProductJobCheckpoint.model_validate_json(encoded(result["checkpoint"]))
    assert checkpoint.completed[-1].reference.kind == "news"
    after = publication_snapshot(proof, "independent-reviewed-readback")
    assert (
        after["reports"] == 1
        and after["attempt"] == baseline["attempt"]
        and after["usage"] == baseline["usage"]
    )
    assert after["sources"] == baseline["sources"] and after["model_operations"] == 1
    assert fee_snapshot(proof, "publication-does-not-settle-again") == before
    assert (
        json.loads(proof.run("reviewed-exact-replay", bound + publish, owner=1))
        == result
    )
    assert publication_snapshot(proof, "reviewed-replay-preserves-all") == after
    read_name = (
        "read_saved_news_outcome" if runtime else "read_saved_reviewed_events_internal"
    )
    query = f"SELECT jsonb_build_object('content',encode(content,'hex'),'seal',seal,'completion',model_completion) FROM gmi.{read_name}('{owner}','{collection.report_id}','{run}')"
    read = json.loads(
        proof.run(
            "owned-reviewed-read",
            query,
            owner=1,
            role="gmi_authenticated_runtime" if runtime else "gmi_auth_function_owner",
        )
    )
    assert bytes.fromhex(read["content"]) == payload
    attempt_state = ProductAttempt.model_validate_json(encoded(after["attempt"]))
    independent = StoredEventSnapshot.capture(
        bytes.fromhex(read["content"]),
        owner=attempt_state.owner_user_id,
        report_id=collection.report_id,
        context=saved.context,
        seal=EventJournalSeal.model_validate_json(encoded(read["seal"])),
        attempt=attempt_state,
        model_completion=NewsModelCompletion.model_validate_json(
            encoded(read["completion"])
        ),
    )
    assert independent.validate(captured.original_bytes, now=datetime.now(UTC)) == saved
    usage = DailyUsage.from_attempts(
        attempt_state.owner_user_id, attempt_state.window, (attempt_state,)
    )
    assert (
        after["usage"] == usage.model_dump(mode="json")
        and usage.paid_attempts == 1
        and usage.successful_reports == 0
    )
    assert any(p.status == "provider_failed" for row in saved.web for p in row.pages)
    assert len(saved.artifact.records) == 1
    assert len(saved.artifact.draft.events) == 1 + int(isolate_quote)
    assert saved.artifact.excluded_candidate_count == int(isolate_quote)
    assert len(saved.artifact.reviewable_events) == 1
    assert len(saved.artifact.review.decisions) == 1
    proof.run("cross-owner-reviewed-read", query, owner=2, error="read unavailable")
    proof.run(
        "revoked-reviewed-read",
        "SET LOCAL app.synthetic_revoked='true';" + query,
        owner=1,
        error="read unavailable",
    )
    prefix = f"SET LOCAL app.current_user_id='{owner}';SET LOCAL ROLE gmi_auth_function_owner;"
    proof.run(
        "missing-model-observation-cannot-read",
        "DELETE FROM gmi.model_executions WHERE stage='synthesis';" + prefix + query,
        role="postgres",
        error="sealed completion",
    )
    verify_saved_guards(
        proof, owner, attempt, query, attempt_state.expires_at + timedelta(days=365)
    )
    assert publication_snapshot(proof, "read-and-refusals-preserve-all") == after
    assert fee_snapshot(proof, "final-fees-and-unknown-credits") == before
    catalog(proof)
    if runtime:
        runtime_sql.catalog(proof)
    return {
        "runtime_wrappers": runtime,
        "status": "passed",
        "predecessor": prior,
        "calls": len(proof.calls),
        "published": 1,
        "local_quote_exclusions": saved.artifact.excluded_candidate_count,
        "product_attempts": usage.paid_attempts,
        "complete_successes": usage.successful_reports,
        "real_model_calls": 0,
        "synthetic_model_receipts": 2,
        "source_records": len(saved.artifact.records),
        "page_gap_preserved": True,
        "fees_unchanged": True,
        "unknown_credits_preserved": all(c is None for c in before["credits"]),
        "limits": "Synthetic login/original/checkpoint/state parents and model text; no full worker, installer or production.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--runtime", action="store_true")
    parser.add_argument("--isolate-quote", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    proof = Proof(args.container, args.output / "calls.json")
    proof.check_container()
    result = verify(proof, runtime=args.runtime, isolate_quote=args.isolate_quote)
    (args.output / "result.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

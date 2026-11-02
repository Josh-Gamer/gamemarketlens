"""Networkless commercial progress through actual SC43 successor guards.

Tests initial checkpoint, target handoff, root publication and B handoff against
the actual transition trigger. Saved root/B rows and target seals are synthetic;
password/fee admission uses the existing explicit fixture stubs. No complete
worker, full schema migration, downstream news/model lifecycle or provider runs.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import (
    competition_collection_rules as receipts,
)
from game_market_intel.storage.postgresql import history_transport_rules as transport
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import (
    product_job_collection_handoff as collection,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_progress as progress,
)
from game_market_intel.storage.postgresql import product_job_phase_handoff as research
from game_market_intel.storage.postgresql import product_job_phase_start as start
from game_market_intel.storage.postgresql import product_job_publication as publication
from game_market_intel.storage.postgresql import product_job_reads as reads
from game_market_intel.storage.postgresql import product_job_schema as jobs
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_checkpoint_postgresql import install_seal_fixture
from tools.verification.gamalytic_comparison_owned_postgresql import (
    fixture,
    literal,
    seed_saved_evidence,
)
from tools.verification.gamalytic_handoff_postgresql import (
    JOBS,
    advance,
    install,
    old_case,
    where,
)
from tools.verification.gamalytic_input_postgresql import context, seed
from tools.verification.gamalytic_target_postgresql import binding, bytea

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs
    from test_automatic_news_planning import attempt
    from test_commercial_product_phases import checkpoint
    from test_gamalytic_presentation import saved
else:
    from tests.unit.test_automatic_gamalytic_target import Inputs
    from tests.unit.test_automatic_news_planning import attempt
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_gamalytic_presentation import saved

DEFINITIONS = (
    (
        start.SIGNATURE,
        progress.initialize(start.INITIALIZE),
        "$initialize_job_checkpoint$",
    ),
    (research.SIGNATURE, progress.research(research.HANDOFF), "$handoff_job_research$"),
    (
        collection.SIGNATURE,
        progress.collection(collection.HANDOFF),
        "$handoff_job_collection$",
    ),
    (
        collection.REFERENCE_SIGNATURE,
        progress.collection_reference(collection.REFERENCE),
        "$job_collection_reference$",
    ),
    (
        "product_job_transition_guard()",
        progress.transition(
            news.TRANSFORMS["product_job_transition_guard()"](jobs.IMMUTABLE)
        ),
        "$product_job_transition$",
    ),
    (publication.REQUIRE_SIGNATURE, publication.REQUIRE, "$job_report$"),
    (publication.CHECKPOINT_SIGNATURE, publication.CHECKPOINT, "$job_checkpoint$"),
    (reads.PUBLIC_SIGNATURE, reads.PUBLIC, "$product_job_public$"),
    (
        "competition_receipts_validate(jsonb)",
        transport.validator(receipts.VALIDATE),
        "$competition_validate$",
    ),
    (
        "competition_receipts_unresolved(jsonb)",
        receipts.UNRESOLVED,
        "$competition_unresolved$",
    ),
)


def install_progress(proof: Proof) -> None:
    proof.run(
        "progress-fixture-columns",
        """ALTER TABLE gmi.automatic_reports ADD COLUMN safe_operation_metadata jsonb,
            ADD COLUMN regeneration_descriptor jsonb, ADD COLUMN parent_report_id text,
            ADD COLUMN refinement_kind text;
        ALTER TABLE gmi.daily_product_operations ADD COLUMN kind text, ADD COLUMN operation_id uuid;
        CREATE TABLE gmi.news_collection_runs(owner_user_id uuid,attempt_id uuid);
        CREATE TABLE gmi.model_executions(owner_user_id uuid,operation_id uuid);
        GRANT SELECT ON gmi.news_collection_runs,gmi.model_executions TO gmi_auth_function_owner;
        DROP FUNCTION gmi.product_job_collection_reference(gmi.product_jobs,timestamptz);
        """,
        role="postgres",
    )
    for signature, definition, _ in DEFINITIONS:
        proof.run(
            "install-progress-helper",
            definition
            + (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;"
            ),
            role="postgres",
        )
    proof.run("install-real-transition", jobs.TRIGGER, role="postgres")


def invoke(proof: Proof, case: Inputs, name: str, *, error: str | None = None) -> str:
    return proof.run(
        name,
        context(case)
        + f"SELECT encode(gmi.{name}('{case.context.owner_user_id}','{case.context.attempt_id}'),'hex')",
        owner=case.context.owner_user_id.int,
        error=error,
    )


def parsed(raw: str, before: Inputs, *, initial: bool = False) -> Inputs:
    cp = ProductJobCheckpoint.model_validate_json(bytes.fromhex(raw))
    cp.require_bound(before.context, before.quote, before.execution, before.attempt)
    if not initial:
        cp.require_continuation(before.checkpoint)
    return replace(before, checkpoint=cp)


def no_collection(base: Inputs) -> Inputs:
    data = base.current_policy.model_dump()
    data.update(
        revision=data["revision"] + 2,
        profile_permission=None,
        history_permission=None,
        source_charge=None,
        maximum_comparisons=0,
    )
    data["gamalytic"]["maximum_comparison_details"] = 0
    data["news"]["maximum_subjects"] = 1
    policy = UniformResearchPolicy.model_validate(data)
    plan = AutomaticResearchPlan.model_validate(
        {**base.execution.model_dump(), "policy": policy}
    )
    return replace(
        base,
        execution=plan,
        current_policy=policy,
        attempt=attempt(plan),
        quote=ProductJobQuote.automatic(plan),
        checkpoint=checkpoint(plan),
    )


def root_rows(proof: Proof, case: Inputs, original: bytes) -> Inputs:
    """Publish synthetic settled root rows; actual checkpoint validates their custody."""
    now = datetime.now(UTC)
    state = case.attempt
    for name in ("extraction", "synthesis"):
        assert name == "extraction" or name == "synthesis"
        state = state.dispatch(name, now).settle(name, 1, now)
    document = json.loads(original)
    report_id = document["report"]["report_id"]
    state = state.bind_original(report_id, sha256(original).hexdigest(), now)
    command = case.stored.model_dump(mode="json")["command"]
    metadata = {
        "run_id": identity(990),
        "manifest_id": command["identity"]["manifest_id"],
    }
    descriptor = {
        "scope": command["identity"]["scope"],
        "report_language": command["report_language"],
    }
    markdown = b"# Synthetic settled original\n"
    proof.run(
        "synthetic-root-publication",
        f"""UPDATE gmi.daily_product_attempts SET state=convert_from({bytea(state.model_dump(mode="json"))},'UTF8')::jsonb
            WHERE owner_user_id='{case.context.owner_user_id}' AND attempt_id='{case.context.attempt_id}';
        INSERT INTO gmi.daily_product_operations VALUES(
            '{case.context.owner_user_id}','{case.context.attempt_id}','research','{identity(990)}');
        INSERT INTO gmi.automatic_reports VALUES(
            '{case.context.owner_user_id}','{report_id}','active','joint_game_evidence',
            {literal(metadata)},{literal(descriptor)},NULL,'initial');
        INSERT INTO gmi.automatic_report_artifacts VALUES(
            '{case.context.owner_user_id}','{report_id}','json',{literal(original)},
            '{sha256(original).hexdigest()}',{len(original)}),(
            '{case.context.owner_user_id}','{report_id}','markdown',{literal(markdown)},
            '{sha256(markdown).hexdigest()}',{len(markdown)});
        """,
        role="postgres",
    )
    return replace(case, attempt=state)


def independent(proof: Proof) -> dict[str, Any]:
    catalog: dict[str, Any] = {}
    for signature, definition, tag in DEFINITIONS:
        observed = json.loads(
            proof.run(
                "independent-progress-catalog",
                f"""SELECT jsonb_build_object('body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
                'owner',pg_get_userbyid(proowner),'definer',prosecdef,
                'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
                'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
                FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure""",
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            owner="gmi_auth_function_owner",
            definer=signature
            in {publication.REQUIRE_SIGNATURE, publication.CHECKPOINT_SIGNATURE},
            runtime_execute=False,
            public_execute=False,
        )
        catalog[signature] = observed
    trigger = proof.run(
        "independent-transition-trigger",
        """SELECT count(*) FROM pg_trigger WHERE tgrelid='gmi.product_jobs'::regclass
            AND tgname='product_job_transition_guard' AND tgenabled='O'
            AND tgfoid='gmi.product_job_transition_guard()'::regprocedure""",
        role="postgres",
    )
    assert trigger == "1"
    return catalog


def verify(
    proof: Proof,
    *,
    observe: Callable[[Proof, Inputs], None] | None = None,
    complete_comparisons: Callable[[Proof, Inputs], Inputs] | None = None,
    prepare_allowance: Callable[[Proof], str] | None = None,
    observe_initial: bool = False,
) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    allowance_hash = "d" * 64 if prepare_allowance is None else prepare_allowance(proof)
    now = datetime.now(UTC) - timedelta(seconds=10)
    fixture_rows = [fixture(n, now, allowance_hash) for n in (1, 2, 3)]
    cases = [
        replace(
            current,
            attempt=attempt(current.execution),
            checkpoint=checkpoint(current.execution),
        )
        for _, current, _ in fixture_rows
    ]
    cases[1] = no_collection(cases[1])
    cases[2] = old_case(no_collection(cases[2]))
    for case in cases:
        seed(proof, case)
        proof.run(
            "synthetic-pre-initialization-state",
            f"""UPDATE gmi.product_jobs SET execution_checkpoint_content=NULL,
                execution_checkpoint_sha256=NULL WHERE {where(case)};
            INSERT INTO gmi.application_sessions VALUES(
                '{identity(400)}','{case.context.owner_user_id}','{(now + timedelta(hours=2)).isoformat()}',
                '{(now + timedelta(hours=2)).isoformat()}');""",
            role="postgres",
        )
    install_progress(proof)
    reached: list[Inputs] = []
    for case, (source, _, _) in zip(cases, fixture_rows, strict=True):
        raw = invoke(proof, case, "initialize_product_job_checkpoint")
        case = parsed(raw, case, initial=True)
        assert invoke(proof, case, "initialize_product_job_checkpoint") == raw
        if observe_initial and observe is not None:
            observe(proof, case)
        if case.execution.version == "automatic-research-plan-v6":
            bound = binding(case, now)
            with patch(
                "tests.unit.test_gamalytic_presentation.phase", return_value=bound
            ):
                outcome = saved(
                    states=("failure",) if case.context.owner_user_id.int == 2 else ()
                )
            install_seal_fixture(proof, outcome)
            raw = proof.run(
                "commercial-target-handoff",
                advance(case),
                owner=case.context.owner_user_id.int,
            )
            case = parsed(raw, case)
            assert (
                case.checkpoint.current and case.checkpoint.current.phase == "research"
            )
        if observe is not None:
            observe(proof, case)
        assert source.source.original_bytes
        case = root_rows(proof, case, source.source.original_bytes)
        before = proof.run("before-invalid-root", JOBS, role="postgres")
        proof.run(
            "root-corruption-is-atomic",
            f"""UPDATE gmi.automatic_report_artifacts SET byte_count=0
                WHERE owner_user_id='{case.context.owner_user_id}' AND artifact_kind='markdown';
            SET LOCAL ROLE gmi_auth_function_owner;
            SET LOCAL app.current_user_id='{case.context.owner_user_id}';"""
            + context(case)
            + f"SELECT gmi.handoff_product_job_research('{case.context.owner_user_id}','{case.context.attempt_id}')",
            role="postgres",
            error="Saved product artifacts or journal differ",
        )
        assert proof.run("rejected-root-readback", JOBS, role="postgres") == before
        raw = invoke(proof, case, "handoff_product_job_research")
        case = parsed(raw, case)
        assert invoke(proof, case, "handoff_product_job_research") == raw
        assert case.checkpoint.current
        expected = (
            "competition_collection" if case.context.owner_user_id.int == 1 else "news"
        )
        assert case.checkpoint.current.phase == expected
        if observe is not None:
            observe(proof, case)
        reached.append(case)
    case = reached[0]
    source = fixture_rows[0][0]
    assert source.source.collection and source.source.bundle and case.checkpoint.current
    phase = case.checkpoint.current
    closed = datetime.now(UTC)
    bundle = CompetitionBundle.model_validate(
        {**source.source.bundle.model_dump(), "collected_at": closed}
    )
    receipt = AutomaticCollectionRun.model_validate(
        {
            **source.source.collection.model_dump(),
            "created_at": phase.started_at,
            "updated_at": closed,
            "closed_at": closed,
            "deadline_at": phase.deadline_at,
            "bundle_sha256": bundle.sha256,
        }
    )
    source = replace(
        source, source=replace(source.source, collection=receipt, bundle=bundle)
    )
    # Preserve the root publication bytes and both artifacts while adding B.
    owner = str(case.context.owner_user_id)
    seed_saved_evidence(proof, source, include_root=False)
    assert case.attempt.original
    proof.run(
        "finish-synthetic-B-custody",
        f"""INSERT INTO gmi.daily_product_operations VALUES(
            '{owner}','{case.context.attempt_id}','strategy','{source.source.run_id}');""",
        role="postgres",
    )
    before = proof.run("before-invalid-B", JOBS, role="postgres")
    proof.run(
        "missing-B-artifact-rejected",
        f"DELETE FROM gmi.competition_collection_artifacts WHERE owner_user_id='{owner}';"
        "SET LOCAL ROLE gmi_auth_function_owner;"
        + f"SET LOCAL app.current_user_id='{owner}';"
        + context(case)
        + f"SELECT gmi.handoff_product_job_collection('{owner}','{case.context.attempt_id}')",
        role="postgres",
        error="Collection checkpoint custody unavailable",
    )
    assert proof.run("rejected-B-readback", JOBS, role="postgres") == before
    raw = invoke(proof, case, "handoff_product_job_collection")
    reached[0] = parsed(raw, case)
    assert (
        reached[0].checkpoint.current
        and reached[0].checkpoint.current.phase == "commercial_comparisons"
    )
    assert invoke(proof, reached[0], "handoff_product_job_collection") == raw
    if observe is not None:
        observe(proof, reached[0])
    if complete_comparisons is not None:
        reached[0] = complete_comparisons(proof, reached[0])
    # A prior handoff cannot be replayed after another phase has finished.
    invoke(
        proof,
        reached[0],
        "handoff_product_job_research",
        error="Research phase was not entered",
    )
    final_jobs = json.loads(proof.run("final-independent-jobs", JOBS, role="postgres"))
    states = json.loads(
        proof.run(
            "final-independent-attempts",
            "SELECT jsonb_agg(state ORDER BY owner_user_id) FROM gmi.daily_product_attempts",
            role="postgres",
        )
    )
    for value, row, current in zip(states, final_jobs, reached, strict=True):
        stored = ProductAttempt.model_validate_json(json.dumps(value))
        assert stored == current.attempt and not stored.successful_report
        assert stored.original and stored.result is None and stored.closed_at is None
        assert (
            DailyUsage.from_attempts(
                stored.owner_user_id, stored.window, (stored,)
            ).successful_reports
            == 0
        )
        assert (
            row["report"] == stored.original.report_id and row["state"] == "processing"
        )
        assert row["fence"] == 1 and row["reserved_units"] == current.quote.risk_units
        assert (
            datetime.fromisoformat(row["execution_deadline"])
            == current.checkpoint.execution_deadline
        )
    return {
        "status": "passed",
        "jobs": final_jobs,
        "attempts": states,
        "catalog": independent(proof),
        "scope": __doc__,
        "full_worker_migration_or_production": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    try:
        result = verify(proof)
    except Exception as error:
        args.output.write_text(
            json.dumps(
                {
                    "status": "failed",
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "calls": proof.calls,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        raise
    args.output.write_text(
        json.dumps({**result, "calls": proof.calls}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()

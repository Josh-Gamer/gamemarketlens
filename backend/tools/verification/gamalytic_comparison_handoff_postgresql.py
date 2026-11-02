"""Networkless B/commercial/news handoff with actual checkpoint guards.

B rows and commercial seals are typed synthetic upstream publications. The
capture/derivation and handoff/transition functions are real. No provider,
model, full publisher, complete resume lifecycle or production acceptance.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    bind_gamalytic_comparisons,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    present_gamalytic_phase,
)
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.gamalytic_checkpoint_postgresql import install_seal_fixture
from tools.verification.gamalytic_handoff_postgresql import JOBS, SNAPSHOT, where
from tools.verification.gamalytic_input_postgresql import context
from tools.verification.gamalytic_progress_postgresql import invoke, parsed
from tools.verification.gamalytic_progress_postgresql import verify as progress

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import Inputs
    from test_gamalytic_presentation import saved
else:
    from tests.unit.test_gamalytic_presentation import saved


class Completion:
    def __init__(self) -> None:
        self.result: dict[str, Any] | None = None

    def __call__(self, proof: Proof, case: Inputs) -> Inputs:
        plan = case.execution
        owner = case.context.owner_user_id.int
        captured = json.loads(
            proof.run(
                "comparison-after-real-B-handoff",
                context(case)
                + f"SELECT gmi.read_automatic_gamalytic_comparison_input('{plan.owner_user_id}','{plan.attempt_id}','{plan.sha256}')",
                owner=owner,
            )
        )
        source = AutomaticNewsInput.capture(captured["collection_input"])
        assert source.execution == plan and source.attempt == case.attempt
        preview = bind_gamalytic_comparisons(
            source,
            case.context,
            case.current_policy,
            case.quote,
            case.checkpoint,
            authorization=case.authorization,
            now=datetime.now(UTC),
        )
        bound = GamalyticPhaseBinding.bind(plan, preview)
        assert len(bound.calls) == 3
        assert all(c.request.steam_app_id != 1000 for c in bound.calls)
        # The ordinary middle failure preserves the two independent successes.
        with patch("tests.unit.test_gamalytic_presentation.phase", return_value=bound):
            result = saved(
                "comparisons", states=("projection", "failure", "projection")
            )
        install_seal_fixture(proof, result)
        # Fixture completion is six seconds after real phase entry; never move
        # the database clock or backdate publication merely to make it pass.
        published = result.completed_at + timedelta(seconds=1)
        delay = max(0.0, (published - datetime.now(UTC)).total_seconds())
        assert delay <= 6
        if delay:
            time.sleep(delay)
        material = present_gamalytic_phase(
            result,
            owner_user_id=plan.owner_user_id,
            channel="web",
            now=datetime.now(UTC),
            check=lambda: None,  # Synthetic reader admission; no private web path.
        )
        assert [s.state for s in material.subjects] == [
            "available",
            "failed",
            "available",
        ]
        before = proof.run("comparison-before-handoff", JOBS, role="postgres")
        before_state = proof.run("comparison-state-before", SNAPSHOT, role="postgres")
        call = (
            f"gmi.handoff_product_job_commercial('{plan.owner_user_id}',"
            f"'{plan.attempt_id}','commercial_comparisons')"
        )
        proof.run(
            "comparison-bad-seal-rejected",
            f"""UPDATE gmi.gamalytic_collection_phases SET result_sha256=repeat('0',64)
            WHERE owner_user_id='{plan.owner_user_id}' AND phase='commercial_comparisons';
            SET LOCAL ROLE gmi_auth_function_owner;
            SET LOCAL app.current_user_id='{plan.owner_user_id}';"""
            + context(case)
            + "SELECT "
            + call,
            role="postgres",
            error='violates check constraint "gamalytic_phase_result_seal"',
        )
        proof.run(
            "comparison-future-publication-rejected",
            f"""UPDATE gmi.gamalytic_collection_phases
            SET published_at=clock_timestamp()+interval '30 seconds'
            WHERE owner_user_id='{plan.owner_user_id}' AND phase='commercial_comparisons';
            SET LOCAL ROLE gmi_auth_function_owner;
            SET LOCAL app.current_user_id='{plan.owner_user_id}';"""
            + context(case)
            + "SELECT "
            + call,
            role="postgres",
            error="Commercial handoff has no prior sealed result",
        )
        assert (
            proof.run("comparison-rejected-seal-state", SNAPSHOT, role="postgres")
            == before_state
        )
        proof.run(
            "comparison-pauses-before-uncovered-news",
            f"""UPDATE gmi.application_sessions SET idle_expires_at=clock_timestamp()+interval '1 second'
            WHERE user_id='{plan.owner_user_id}';
            SET LOCAL ROLE gmi_auth_function_owner;
            SET LOCAL app.current_user_id='{plan.owner_user_id}';"""
            + context(case)
            + f"""DO $pause$ DECLARE v jsonb; j gmi.product_jobs; BEGIN
            v:=convert_from({call},'UTF8')::jsonb;
            SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
            IF j.state<>'awaiting_auth' OR j.fence<>2 OR j.worker_id IS NOT NULL
                OR j.lease_expires_at IS NOT NULL OR v->'current'<>'null'::jsonb
                OR jsonb_array_length(v->'completed')<>4
                OR v#>>'{{completed,3,phase}}'<>'commercial_comparisons'
                OR v#>>'{{completed,3,reference,content_sha256}}'<>'{result.sha256}'
                OR j.reserved_units<>{case.quote.risk_units}
            THEN RAISE EXCEPTION 'Commercial pause changed custody or retained execution'; END IF;
            RAISE EXCEPTION 'Commercial pause verified; rollback only';
            END; $pause$""",
            role="postgres",
            error="Commercial pause verified; rollback only",
        )
        assert (
            proof.run("comparison-paused-rollback-jobs", JOBS, role="postgres")
            == before
        )
        assert (
            proof.run("comparison-paused-rollback-state", SNAPSHOT, role="postgres")
            == before_state
        )
        # Valid references cannot justify changed completion or future entry.
        for label, completion_shift, start_shift in (
            ("altered-completion", 0.001, 0),
            ("future-next-start", 0, 1),
        ):
            proof.run(
                "comparison-" + label + "-rejected",
                context(case)
                + f"""DO $clock$ DECLARE j gmi.product_jobs; v jsonb; done jsonb;
                    published timestamptz; stamp timestamptz; content bytea;
                BEGIN
                    SELECT * INTO j FROM gmi.product_jobs WHERE {where(case)};
                    v:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
                    SELECT published_at INTO published FROM gmi.gamalytic_collection_phases
                        WHERE owner_user_id=j.owner_user_id AND attempt_id=j.request_id
                            AND phase='commercial_comparisons';
                    stamp:=clock_timestamp()+make_interval(secs=>{start_shift});
                    done:=(v->'current') || jsonb_build_object(
                        'completed_at',gmi.news_binding_time(published+make_interval(secs=>{completion_shift})),
                        'reference',gmi.product_job_commercial_reference(j,v->'current',published));
                    v:=v || jsonb_build_object('completed',(v->'completed') || jsonb_build_array(done),
                        'current',jsonb_build_object('phase','news',
                            'started_at',gmi.news_binding_time(stamp),
                            'deadline_at',gmi.news_binding_time(stamp+make_interval(
                                secs=>(v#>>'{{inventory,phases,4,seconds}}')::integer))));
                    content:=convert_to(v::text,'UTF8');
                    UPDATE gmi.product_jobs SET revision=revision+1,
                        execution_checkpoint_content=content,
                        execution_checkpoint_sha256=encode(sha256(content),'hex')
                        WHERE owner_user_id=j.owner_user_id AND request_id=j.request_id;
                END; $clock$""",
                owner=owner,
                error="Checkpoint phase handoff rewrites history or ownership",
            )
        assert (
            proof.run("comparison-clock-refusals-preserve-jobs", JOBS, role="postgres")
            == before
        )
        raw = proof.run(  # Valid handoff still succeeds after both refusals.
            "commercial-comparison-handoff",
            context(case) + f"SELECT encode({call},'hex')",
            owner=owner,
        )
        assert parsed(raw, case).checkpoint.completed[-1].completed_at == published
        updated = parsed(raw, case)
        assert updated.checkpoint.current and updated.checkpoint.current.phase == "news"
        assert (
            updated.checkpoint.completed[-1].reference.content_sha256 == result.sha256
        )
        assert updated.checkpoint.completed[:-1] == case.checkpoint.completed
        after = proof.run("comparison-after-handoff", JOBS, role="postgres")
        assert (
            proof.run(
                "commercial-comparison-exact-replay",
                context(case) + f"SELECT encode({call},'hex')",
                owner=owner,
            )
            == raw
        )
        assert proof.run("comparison-replay-jobs", JOBS, role="postgres") == after
        invoke(
            proof,
            updated,
            "handoff_product_job_collection",
            error="Collection phase was not entered",
        )
        stored = json.loads(
            proof.run(
                "comparison-independent-seal",
                f"""SELECT jsonb_build_object('content',convert_from(result_content,'UTF8')::jsonb,
                'hash',result_sha256,'hash_valid',result_sha256=encode(sha256(result_content),'hex'))
                FROM gmi.gamalytic_collection_phases
                WHERE owner_user_id='{plan.owner_user_id}' AND phase='commercial_comparisons'""",
                role="postgres",
            )
        )
        assert stored["content"] == result.model_dump(mode="json")
        assert stored["hash"] == result.sha256 and stored["hash_valid"]
        assert (
            proof.run("comparison-product-journal-preserved", SNAPSHOT, role="postgres")
            == before_state
        )
        self.result = {
            "phase_sha256": bound.sha256,
            "result_sha256": result.sha256,
            "ordinary_failure_preserves_valid_material": [
                s.state for s in material.subjects
            ],
            "next_phase": updated.checkpoint.current.phase,
            "paused_without_new_clock": True,
            "replay_exact": True,
            "supplier_calls": 0,
            "model_calls": 0,
        }
        return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    complete = Completion()
    try:
        result = progress(proof, complete_comparisons=complete)
        assert complete.result
        result.update(comparison_handoff=complete.result, scope=__doc__)
    except Exception as error:
        args.output.write_text(
            json.dumps(
                dict(
                    status="failed",
                    error_type=type(error).__name__,
                    error=str(error),
                    calls=proof.calls,
                ),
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

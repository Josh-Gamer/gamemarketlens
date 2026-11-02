"""Networkless commercial timing and sealed-reference SQL checks.

Upstream phase seals and B originals are typed synthetic fixtures. Their earlier
publication proof is reused; this does not retest dispatch or prove full handoff.
"""

# Fixed synthetic SQL; no live database or provider input.
# ruff: noqa: E501
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import patch

from game_market_intel.product_job_checkpoint import (
    CommercialTargetPhaseReference,
    ProductPhaseReference,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as seals
from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as inventory,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_reference as reference,
)
from game_market_intel.storage.postgresql import product_job_phase_schema as previous
from tools.verification.gamalytic_allowance_postgresql import Proof, identity
from tools.verification.gamalytic_comparison_owned_postgresql import (
    fixture,
    install,
    seed_saved,
)
from tools.verification.gamalytic_input_postgresql import seed
from tools.verification.gamalytic_target_postgresql import (
    CONSERVATION,
    binding,
    build,
    bytea,
)

if TYPE_CHECKING:
    from test_automatic_research_planning import compile
    from test_commercial_product_phases import commercial_policy
    from test_gamalytic_presentation import saved
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_gamalytic_presentation import saved
    from tests.unit.test_strategy_core import NOW


def policies() -> list[tuple[dict[str, Any], bool, dict[str, Any]]]:
    rows = []
    for profiles in (0, 1, 4, 6):
        for history in (False, True):
            for translated in (False, True):
                for commercial in (False, True):
                    counts = (0, profiles - 1) if commercial and profiles > 1 else (0,)
                    for details in counts:
                        data = commercial_policy(0).model_dump()
                        data.update(
                            version="uniform-research-policy-v8"
                            if commercial
                            else "uniform-research-policy-v7",
                            maximum_comparisons=max(0, profiles - 1),
                        )
                        if not profiles:
                            data["profile_permission"] = None
                        if not history:
                            data["history_permission"] = None
                        if not profiles and not history:
                            data["source_charge"] = None
                        data["news"]["maximum_subjects"] = max(1, profiles)
                        if commercial:
                            data["gamalytic"]["maximum_comparison_details"] = details
                        else:
                            data["gamalytic"] = None
                        policy = UniformResearchPolicy.model_validate(data)
                        plan = compile(policy, translate=translated)
                        expected = ProductJobPhaseInventory.automatic(plan).model_dump(
                            mode="json"
                        )
                        rows.append(
                            (policy.model_dump(mode="json"), translated, expected)
                        )
    return rows


def timing(
    proof: Proof, rows: list[tuple[dict[str, Any], bool, dict[str, Any]]]
) -> str:
    commands = [
        "SELECT gmi.product_job_phase_inventory("
        f"convert_from({bytea(policy)},'UTF8')::jsonb,{'true' if translated else 'false'})"
        for policy, translated, _ in rows
    ]
    output = proof.run("timing-python-sql-parity", ";".join(commands), role="postgres")
    assert [json.loads(line) for line in output.splitlines()] == [
        row[2] for row in rows
    ]
    return output


def query(
    result: GamalyticPhaseResult,
    *,
    clock: dict[str, Any] | None = None,
    at: str | None = None,
) -> str:
    phase = result.binding.preview.phase
    clock = phase.model_dump(mode="json") if clock is None else clock
    at = at or (result.completed_at + timedelta(seconds=2)).isoformat()
    return (
        "SELECT gmi.product_job_commercial_reference(j,"
        f"convert_from({bytea(clock)},'UTF8')::jsonb,'{at}'::timestamptz)"
        " FROM gmi.product_jobs j WHERE "
        f"owner_user_id='{result.binding.owner_user_id}' AND request_id='{result.binding.attempt_id}'"
    )


def install_seal_fixture(proof: Proof, result: GamalyticPhaseResult) -> None:
    bound = result.binding
    content = bytea(bound.model_dump(mode="json"))
    sealed = bytea(result.model_dump(mode="json"))
    began = bound.preview.phase.started_at.isoformat()
    published = (result.completed_at + timedelta(seconds=1)).isoformat()
    proof.run(
        "typed-synthetic-upstream-seal",
        f"""INSERT INTO gmi.gamalytic_collection_phases(
            owner_user_id,attempt_id,phase,operation_id,content,sha256,binding,
            registered_at,result_content,result_sha256,published_at)
        VALUES('{bound.owner_user_id}','{bound.attempt_id}','{bound.preview.phase.phase}',
            '{bound.preview.operation_id}',{content},'{bound.sha256}',
            convert_from({content},'UTF8')::jsonb,'{began}',
            {sealed},'{result.sha256}','{published}')""",
        role="postgres",
    )


def catalog(proof: Proof) -> dict[str, Any]:
    readback = {}
    for signature, definition, tag, volatility in (
        (inventory.SIGNATURE, inventory.INVENTORY, "$job_phase_inventory$", "i"),
        (reference.SIGNATURE, reference.REFERENCE, "$job_commercial_reference$", "s"),
    ):
        observed = json.loads(
            proof.run(
                "independent-function-catalog",
                f"""SELECT jsonb_build_object(
            'body_sha256',encode(sha256(convert_to(prosrc,'UTF8')),'hex'),
            'owner',pg_get_userbyid(proowner),'definer',prosecdef,'volatility',provolatile,
            'config',proconfig,
            'runtime_execute',has_function_privilege('gmi_authenticated_runtime',oid,'EXECUTE'),
            'public_execute',EXISTS(SELECT 1 FROM aclexplode(proacl) WHERE grantee=0))
            FROM pg_proc WHERE oid='gmi.{signature}'::regprocedure""",
                role="postgres",
            )
        )
        assert observed == dict(
            body_sha256=sha256(definition.split(tag)[1].encode()).hexdigest(),
            owner="gmi_auth_function_owner",
            definer=False,
            volatility=volatility,
            config=["search_path=pg_catalog, gmi, pg_temp"],
            runtime_execute=False,
            public_execute=False,
        )
        readback[signature] = observed
    return readback


def verify(proof: Proof) -> dict[str, Any]:
    proof.check_container()
    install(proof)
    rows = policies()
    old_rows = [
        row for row in rows if row[0]["version"] == "uniform-research-policy-v7"
    ]
    proof.run("predecessor-timing", previous.INVENTORY, role="postgres")
    old = timing(proof, old_rows)
    proof.run(
        "candidate-definitions",
        seals.DDL + inventory.INVENTORY + reference.REFERENCE,
        role="postgres",
    )
    commands = []
    for signature in (inventory.SIGNATURE, reference.SIGNATURE):
        commands += [
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
        ]
    proof.run("private-functions", ";".join(commands), role="postgres")
    assert timing(proof, old_rows) == old
    timing(proof, rows)
    base = commercial_policy().model_dump(mode="json")
    for field, changed in (
        ("gamalytic", None),
        ("gamalytic", {}),
        ("version", "uniform-research-policy-v9"),
        ("maximum_comparisons", 0),
    ):
        policy = {**base, field: changed}
        proof.run(
            "invalid-policy-timing",
            "SELECT gmi.product_job_phase_inventory("
            f"convert_from({bytea(policy)},'UTF8')::jsonb,true)",
            role="postgres",
            error="P0001",
        )
    for bad_count in (None, -1, 6, "3", 1.5, True):
        policy = deepcopy(base)
        policy["gamalytic"]["maximum_comparison_details"] = bad_count
        proof.run(
            "invalid-commercial-count",
            "SELECT gmi.product_job_phase_inventory("
            f"convert_from({bytea(policy)},'UTF8')::jsonb,true)",
            role="postgres",
            error="P0001",
        )

    source, comparison, compared = fixture(2, NOW, "d" * 64)
    target = build(comparison.current_policy, NOW, 1)
    empty = build(comparison.current_policy, NOW, 3, empty=True)
    seed(proof, target)
    seed(proof, empty)
    seed_saved(proof, source, comparison)
    assert source.source.attempt.original is not None
    report = source.source.attempt.original.report_id
    proof.run(
        "synthetic-saved-root-link",
        f"UPDATE gmi.product_jobs SET report_id='{report}' WHERE owner_user_id='{identity(2)}'",
        role="postgres",
    )
    results = []
    variants: tuple[
        tuple[Literal["target", "comparisons"], GamalyticPhaseBinding, tuple[str, ...]],
        ...,
    ] = (
        ("target", binding(target, NOW), ()),
        ("comparisons", compared, ("projection", "failure", "queue")),
        ("target", binding(empty, NOW), ()),
    )
    for kind, bound, states in variants:
        with patch("tests.unit.test_gamalytic_presentation.phase", return_value=bound):
            value = saved(kind, states=states)
        results.append(value)
        # An existing phase without a seal cannot authorize checkpoint completion.
        if bound.owner_user_id.int == 1:
            proof.run("missing-seal", query(value), owner=1, error="P0001")
        install_seal_fixture(proof, value)

    return {
        **verify_references(proof, tuple(results), report),
        "timing_cases": len(rows),
        "old_timing_cases": len(old_rows),
    }


def verify_references(
    proof: Proof, results: tuple[GamalyticPhaseResult, ...], report: str
) -> dict[str, Any]:
    """Resume only affected read checks against already sealed fixture bytes."""
    before = proof.run("independent-parent-before", CONSERVATION, role="postgres")
    seal_query = "SELECT jsonb_agg(to_jsonb(s) ORDER BY owner_user_id,phase) FROM gmi.gamalytic_collection_phases s"
    sealed_before = proof.run("independent-seals-before", seal_query, role="postgres")
    references = []
    for result in results:
        owner = result.binding.owner_user_id.int
        actual = json.loads(proof.run("sealed-reference", query(result), owner=owner))
        expected: dict[str, Any] = dict(
            kind=result.binding.preview.phase.phase,
            operation_id=str(result.binding.preview.operation_id),
            content_sha256=result.sha256,
        )
        if owner == 2:
            expected["report_id"] = report
            ProductPhaseReference.model_validate_json(json.dumps(actual))
        else:
            CommercialTargetPhaseReference.model_validate_json(json.dumps(actual))
        assert actual == expected
        references.append(actual)
        assert (
            json.loads(proof.run("exact-reference-replay", query(result), owner=owner))
            == expected
        )
        equivalent = result.binding.preview.phase.model_dump(mode="json")
        for field in ("started_at", "deadline_at"):
            equivalent[field] = getattr(result.binding.preview.phase, field).isoformat(
                timespec="microseconds"
            )
        assert (
            json.loads(
                proof.run(
                    "same-utc-instant", query(result, clock=equivalent), owner=owner
                )
            )
            == expected
        )
        changed_clock = result.binding.preview.phase.model_dump(mode="json")
        changed_clock["deadline_at"] = (
            result.binding.preview.phase.deadline_at + timedelta(seconds=1)
        ).isoformat()
        proof.run(
            "clock-cannot-renew",
            query(result, clock=changed_clock),
            owner=owner,
            error="P0001",
        )
        proof.run(
            "before-publication",
            query(result, at=result.completed_at.isoformat()),
            owner=owner,
            error="P0001",
        )
        proof.run(
            "at-phase-deadline",
            query(result, at=result.binding.preview.phase.deadline_at.isoformat()),
            owner=owner,
            error="P0001",
        )
    # Owner mismatch is checked by the function even if an internal caller has a
    # row visible for another purpose. This is separate from the table's RLS.
    proof.run(
        "foreign-reference",
        "SET LOCAL ROLE postgres;" + query(results[0]),
        owner=2,
        role="postgres",
        error="P0001",
    )
    proof.run(
        "ungranted-reference",
        query(results[0]),
        owner=1,
        role="gmi_authenticated_runtime",
        error="42501",
    )

    for mutation in (
        "UPDATE gmi.product_jobs SET request_sha256=repeat('0',64)",
        "UPDATE gmi.product_jobs SET execution_seconds=1,execution_deadline=execution_started_at+interval '1 second'",
        "UPDATE gmi.automatic_research_plans SET policy_revision=999",
        "UPDATE gmi.gamalytic_collection_phases SET result_content=NULL,result_sha256=NULL,published_at=NULL",
        "UPDATE gmi.automatic_report_artifacts SET content=convert_to('{}','UTF8')",
        "UPDATE gmi.daily_product_attempts SET state=jsonb_set(state,'{original,content_sha256}',to_jsonb(repeat('0',64))) WHERE owner_user_id='"
        + identity(2)
        + "'",
    ):
        proof.run(
            "mutated-parent-refused",
            "SET LOCAL ROLE postgres;" + mutation + ";" + query(results[1]),
            owner=2,
            role="postgres",
            error="P0001",
        )
    proof.run(
        "ended-execution-historical-reference",
        "SAVEPOINT live; SET LOCAL ROLE postgres;"
        "UPDATE gmi.product_jobs SET closed_at=clock_timestamp(),state='failed',"
        "worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL,"
        "command_content=NULL,quote_content=NULL,credential_digest=NULL;"
        "SET LOCAL ROLE gmi_auth_function_owner;"
        + query(results[0])
        + ";ROLLBACK TO live",
        owner=1,
    )
    assert (
        proof.run("independent-parent-after", CONSERVATION, role="postgres") == before
    )
    assert (
        proof.run("independent-seals-after", seal_query, role="postgres")
        == sealed_before
    )
    return dict(
        status="passed",
        sealed_references=references,
        catalog=catalog(proof),
        operations=len(proof.calls),
        expected_rejections=sum(
            row["expected_error"] is not None for row in proof.calls
        ),
        parent_fee_and_seal_conservation=True,
        fixture_boundary="typed synthetic upstream seals and B originals; no publication rerun",
        full_checkpoint_handoff_or_runtime_or_live_acceptance=False,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    proof = Proof(args.container, args.output)
    result = verify(proof)
    args.output.write_text(
        json.dumps({"summary": result, "calls": proof.calls}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()

"""Offline native SQL/Python waiting-budget parity, not full queue adoption.

Only a fresh labelled networkless fixture may be used. No provider or credential
input, production connection, complete-schema installation or runtime grant.
"""
# Fixed SQL literals keep auditable function signatures and query structure.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql import official_web_wait_plan_rules as wait
from tools.verification.commercial_admission_postgresql import FIXTURE, value_sql
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.official_web_admission_postgresql import (
    current_policy,
    definitions,
    quote_call,
    sample,
    setup,
)


def install(proof: Proof) -> None:
    original = definitions()
    proof.run(
        "synthetic-parent-fixture",
        "CREATE ROLE gmi_auth_function_owner NOLOGIN;"
        "CREATE ROLE gmi_authenticated_runtime NOLOGIN;" + FIXTURE,
        role="postgres",
    )
    proof.run("actual-sc48-plan-definitions", "\n".join(body for _, body in original))
    raw = current_policy(comparisons=3, ongoing=True, included=False).model_dump(
        mode="json"
    )
    raw["official_web"]["accounting_wait"] = "official-web-accounting-wait-v1"
    proof.run(
        "old-policy-explicitly-refuses-wait",
        f"SELECT gmi.validate_uniform_research_policy({value_sql(raw)})",
        error="P0001",
    )
    transforms = {
        "official_web_policy_reservations(jsonb)": wait.reservations,
        "automatic_product_seconds(jsonb)": wait.seconds,
        "product_job_phase_inventory(jsonb,boolean)": wait.inventory,
        "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": wait.finite_plan,
        "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": wait.quote,
    }
    selected = [(key, body) for key, body in original if key in transforms]
    assert len(selected) == len(transforms)
    bodies = [
        *wait.FUNCTIONS,
        *((key, transforms[key](body)) for key, body in selected),
    ]
    proof.run(
        "install-inactive-value-successors",
        "\n".join(
            body.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1)
            for _, body in bodies
        )
        + "\n"
        + "\n".join(
            f"REVOKE ALL ON FUNCTION gmi.{key} FROM PUBLIC;" for key, _ in bodies
        ),
    )


def parity(proof: Proof) -> dict[str, Any]:
    observations = []
    for ongoing in (False, True):
        for comparisons in (0, 3, 5):
            for translated in (False, True):
                baseline = current_policy(
                    comparisons=comparisons, ongoing=ongoing, included=False
                )
                old, _, _ = sample(baseline, translated=translated)
                for enabled in (False, True):
                    raw = baseline.model_dump(mode="json")
                    if enabled:
                        raw["official_web"]["accounting_wait"] = (
                            "official-web-accounting-wait-v1"
                        )
                    policy = UniformResearchPolicy.model_validate_json(json.dumps(raw))
                    plan, command, quote = sample(policy, translated=translated)
                    argument = value_sql(policy.model_dump(mode="json"))
                    result = json.loads(
                        proof.run(
                            f"value-{ongoing}-{comparisons}-{translated}-{enabled}",
                            setup(plan)
                            + f"SELECT gmi.validate_uniform_research_policy({argument});"
                            + f"SELECT jsonb_build_object('model',gmi.automatic_strategy_plan('{plan.owner_user_id}',{argument},'{plan.created_at.isoformat()}'),"
                            + f"'seconds',gmi.automatic_product_seconds({value_sql(plan.budget.model_dump(mode='json'))}),"
                            + f"'inventory',gmi.product_job_phase_inventory({argument},{str(translated).lower()}),"
                            + f"'risk',{quote_call(plan, command, quote)})",
                            owner=1,
                        )
                    )
                    assert result == dict(
                        model=plan.model_plan.model_dump(mode="json"),
                        seconds=plan.deadline_seconds,
                        inventory=ProductJobPhaseInventory.automatic(plan).model_dump(
                            mode="json"
                        ),
                        risk=plan.reserved_usd_nano,
                    )
                    assert plan.deadline_seconds == old.deadline_seconds + (
                        1800 if enabled else 0
                    )
                    assert plan.model_calls == old.model_calls
                    assert plan.reserved_usd_nano == old.reserved_usd_nano
                    assert plan.source_charges == old.source_charges
                    observations.append(
                        dict(
                            ongoing=ongoing,
                            comparisons=comparisons,
                            translated=translated,
                            waiting=enabled,
                            seconds=plan.deadline_seconds,
                            model_calls=plan.model_calls,
                            risk=plan.reserved_usd_nano,
                        )
                    )
    return dict(parity_cases=len(observations), observations=observations)


def rejects(proof: Proof) -> dict[str, int]:
    base = current_policy(comparisons=3, ongoing=True, included=False).model_dump(
        mode="json"
    )
    invalid_modes: tuple[Any, ...] = (
        None,
        True,
        1800,
        "1800",
        {},
        "official-web-accounting-wait-v2",
    )
    for index, bad in enumerate(invalid_modes):
        raw = deepcopy(base)
        raw["official_web"]["accounting_wait"] = bad
        proof.run(
            f"refuse-invalid-wait-{index}",
            f"SELECT gmi.validate_uniform_research_policy({value_sql(raw)})",
            error="P0001",
        )
    plan, command, quote = sample(
        UniformResearchPolicy.model_validate_json(json.dumps(base)), translated=True
    )
    proof.run("wrong-quote-parents", setup(plan), owner=1)
    altered = dict(quote, execution_seconds=quote["execution_seconds"] + 1800)
    proof.run(
        "old-plan-cannot-inherit-new-wait",
        "SELECT " + quote_call(plan, command, altered),
        owner=1,
        error="P0001",
    )
    raw = deepcopy(base)
    raw["official_web"]["accounting_wait"] = "official-web-accounting-wait-v1"
    new, new_command, new_quote = sample(
        UniformResearchPolicy.model_validate_json(json.dumps(raw)), translated=True
    )
    proof.run("new-quote-parents", setup(new), owner=1)
    new_quote["execution_seconds"] -= 1800
    proof.run(
        "new-plan-cannot-use-old-time-quote",
        "SELECT " + quote_call(new, new_command, new_quote),
        owner=1,
        error="P0001",
    )
    return dict(invalid_waits=6, cross_version_quote_refusals=2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.output.parent.is_dir():
        raise SystemExit("Use a new output in the existing evidence directory.")
    args.output.write_text('{"status":"prepared","calls":[]}', encoding="utf-8")
    proof = Proof(args.container, args.output)
    proof.check_container()
    install(proof)
    result = {**parity(proof), **rejects(proof)}
    counts = json.loads(
        proof.run(
            "independent-no-execution-or-fees",
            """
SELECT jsonb_build_object('attempts',(SELECT count(*) FROM gmi.daily_product_attempts),
    'plans',(SELECT count(*) FROM gmi.automatic_research_plans),
    'jobs',(SELECT count(*) FROM gmi.product_jobs))
""",
        )
    )
    assert counts == dict(attempts=0, plans=0, jobs=0)
    result.update(
        no_runtime_admission_or_dispatch=counts,
        full_migration=False,
        durable_worker=False,
    )
    args.output.write_text(
        json.dumps(dict(status="passed", summary=result, calls=proof.calls), indent=2),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {key: value for key, value in result.items() if key != "observations"}
        )
    )


if __name__ == "__main__":
    main()

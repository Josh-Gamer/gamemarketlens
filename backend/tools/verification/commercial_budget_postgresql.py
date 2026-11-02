"""Actual SQL budget/deadline proof; no policy admission or runtime migration.

Called before the continuation fixture starts observing requests. Historical
budgets retain their clocks; the new budget agrees with Python and the actual
phase inventory for every permitted source count. No live calls or clock grants.
"""

# Fixed synthetic SQL only.
# ruff: noqa: E501
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.storage.postgresql import automatic_research_commands as original
from game_market_intel.storage.postgresql import automatic_research_install as automatic
from game_market_intel.storage.postgresql import commercial_product_budget as commercial
from game_market_intel.storage.postgresql import competition_product_deadline as legacy
from game_market_intel.storage.postgresql import news_execution_rules as news_execution
from game_market_intel.storage.postgresql import news_policy_rules as news
from game_market_intel.storage.postgresql import (
    semantic_validation_policy_rules as semantic,
)
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as timing
from tools.verification.gamalytic_allowance_postgresql import Proof
from tools.verification.gamalytic_target_postgresql import bytea

OLD_STATE = news_execution.state(semantic.state(timing.state(original.STATE)))
OLD_SECONDS = news.seconds(timing.seconds(original.SECONDS))
OLD_DEADLINE = news_execution.budget_branch(
    timing.budget_branch(automatic.deadline_body(legacy.DEADLINE))
)
DEFINITIONS = (
    (
        original.SECONDS_SIGNATURE,
        commercial.seconds(OLD_SECONDS),
        "$automatic_seconds$",
    ),
    (
        legacy.DEADLINE_SIGNATURE,
        commercial.budget_branch(OLD_DEADLINE),
        "$product_deadline$",
    ),
    (original.STATE_SIGNATURE, commercial.state(OLD_STATE), "$automatic_state$"),
)


def budgets() -> list[AutomaticProductBudget]:
    result: list[AutomaticProductBudget] = []
    for version in (
        "automatic-product-v1",
        "automatic-product-v3",
        "automatic-product-v4",
        "automatic-product-v5",
    ):
        for profiles in range(7):
            for histories in range(2):
                subjects = (
                    range(1, max(1, profiles) + 1)
                    if version.endswith(("4", "5"))
                    else (None,)
                )
                details = (
                    range(1, max(1, profiles) + 1) if version.endswith("5") else (None,)
                )
                for subject in subjects:
                    for detail in details:
                        result.append(
                            AutomaticProductBudget.model_validate(
                                dict(
                                    version=version,
                                    policy_revision=2_147_483_647,
                                    plan_sha256="a" * 64,
                                    profiles=profiles,
                                    histories=histories,
                                    news_subjects=subject,
                                    gamalytic_details=detail,
                                )
                            )
                        )
    assert len(result) == 256
    return result


def sql_json(value: Any) -> str:
    return f"convert_from({bytea(value)},'UTF8')::jsonb"


def calculated(proof: Proof, label: str, values: list[dict[str, Any]]) -> list[int]:
    observed = json.loads(
        proof.run(
            label,
            f"""SELECT jsonb_agg(gmi.automatic_product_seconds(v) ORDER BY ord)
            FROM jsonb_array_elements({sql_json(values)}) WITH ORDINALITY a(v,ord)""",
        )
    )
    assert isinstance(observed, list) and len(observed) == len(values)
    return observed


def invalid_budgets(base: dict[str, Any]) -> list[dict[str, Any]]:
    values = [
        {key: value for key, value in base.items() if key != missing}
        for missing in base
    ]
    values.append({**base, "unexpected": 1})
    for field, changed in (
        ("gamalytic_details", (None, 0, 7, -1, "1", True, 1.5)),
        ("news_subjects", (None, 0, 7, -1, "1", True, 1.5)),
        ("profiles", (None, -1, 7, "1", True, 1.5)),
        ("histories", (None, -1, 2, "1", True, 0.5)),
        ("policy_revision", (None, 0, 2_147_483_648, "1", True, 1.5)),
        ("plan_sha256", (None, "x" * 64, "a" * 63, int("1" * 64), True)),
    ):
        values.extend({**base, field: value} for value in changed)
    values.extend(
        (
            {**base, "profiles": 0, "gamalytic_details": 2},
            {**base, "profiles": 0, "news_subjects": 2},
            {**base, "version": "automatic-product-v4"},
            {**base, "version": "automatic-product-v3"},
        )
    )
    for value in values:
        try:
            AutomaticProductBudget.model_validate_json(json.dumps(value))
        except ValidationError:
            continue
        raise AssertionError("Negative budget unexpectedly accepted by Python.")
    return values


def verify_state(
    proof: Proof, state: dict[str, Any], *, negatives: bool
) -> dict[str, Any]:
    """Check actual frozen-plan identity, inventory and per-stage fee binding."""
    owner = UUID(state["owner_user_id"]).int
    statement = f"SELECT gmi.validate_automatic_product_state({sql_json(state)})"
    proof.run("daily-plan-exact-state", statement, owner=owner)
    if not negatives:
        return dict(valid=True, rejected=0)
    proof.run("daily-plan-without-owner", statement, error="P0001")
    bad: list[dict[str, Any]] = []
    for key, identity_value in (
        ("owner_user_id", "00000000-0000-0000-0000-000000000000"),
        ("attempt_id", "00000000-0000-0000-0000-000000000000"),
        ("request_sha256", "0" * 64),
        ("created_at", "2000-01-01T00:00:00Z"),
        ("kind", "strategy"),
    ):
        bad.append({**state, key: identity_value})
    budget = state["execution_budget"]
    for key, value in (
        ("plan_sha256", "0" * 64),
        ("policy_revision", budget["policy_revision"] + 1),
        ("histories", 1 - budget["histories"]),
        ("profiles", 0 if budget["profiles"] else 1),
        ("news_subjects", 1 if budget["news_subjects"] > 1 else 2),
    ):
        bad.append({**state, "execution_budget": {**budget, key: value}})
    if "gamalytic_details" in budget:
        bad.append(
            {
                **state,
                "execution_budget": {
                    **budget,
                    "gamalytic_details": 1 if budget["gamalytic_details"] > 1 else 2,
                },
            }
        )
    stages = state["stages"]
    bad.extend(
        (
            {**state, "stages": stages[1:]},
            {**state, "stages": list(reversed(stages))},
            {**state, "stages": stages + [stages[0]]},
        )
    )
    for index, stage in enumerate(stages):
        for field, stage_value in (
            ("reserved_units", stage["reserved_units"] + 1),
            ("cost_policy", {**stage["cost_policy"], "input_ceiling": 1}),
            ("stage", "commercial_target"),
        ):
            changed = [dict(item) for item in stages]
            changed[index] = {**stage, field: stage_value}
            bad.append({**state, "stages": changed})
    proof.run(
        "daily-plan-tampered-binding-inventory-fees",
        f"""DO $state$ DECLARE v jsonb; denied boolean; BEGIN
        FOR v IN SELECT value FROM jsonb_array_elements({sql_json(bad)}) LOOP
            denied:=false;
            BEGIN PERFORM gmi.validate_automatic_product_state(v);
            EXCEPTION WHEN raise_exception THEN denied:=true; END;
            IF NOT denied THEN RAISE EXCEPTION 'Mismatched daily plan accepted'; END IF;
        END LOOP; END; $state$""",
        owner=owner,
    )
    return dict(valid=True, rejected=len(bad), missing_owner_denied=True)


def install_and_verify(proof: Proof) -> dict[str, Any]:
    before = budgets()
    historical = [item for item in before if item.version != "automatic-product-v5"]
    for signature, definition in (
        (original.SECONDS_SIGNATURE, OLD_SECONDS),
        (legacy.DEADLINE_SIGNATURE, OLD_DEADLINE),
        (original.STATE_SIGNATURE, OLD_STATE),
    ):
        proof.run(
            "budget-install-historical",
            definition
            + f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner;"
            + f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;",
            role="postgres",
        )
    retained = calculated(
        proof,
        "budget-historical-before",
        [item.model_dump(mode="json") for item in historical],
    )
    assert retained == [item.lease_seconds("report") for item in historical]
    for signature, definition, _ in DEFINITIONS:
        proof.run(
            "budget-install-successor",
            definition.replace("CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION ", 1),
            role="postgres",
        )
    values = [item.model_dump(mode="json") for item in before]
    actual = calculated(proof, "budget-all-counts", values)
    assert actual == [item.lease_seconds("report") for item in before]
    assert (
        calculated(
            proof,
            "budget-historical-after",
            [item.model_dump(mode="json") for item in historical],
        )
        == retained
    )
    assert (
        proof.run(
            "budget-deadline-frozen-creation",
            f"""SELECT bool_and(
        extract(epoch FROM gmi.daily_product_deadline(jsonb_build_object(
            'kind','report','created_at','2020-01-01T00:00:00Z','execution_budget',v))
            - '2020-01-01T00:00:00Z'::timestamptz)=gmi.automatic_product_seconds(v))
        FROM jsonb_array_elements({sql_json(values)}) a(v)""",
        )
        == "t"
    )
    rows = []
    for budget in before:
        if budget.news_subjects is None:
            continue
        for translated in (False, True):
            policy: dict[str, Any] = dict(
                version="uniform-research-policy-v8"
                if budget.gamalytic_details
                else "uniform-research-policy-v7",
                profile_permission={} if budget.profiles else None,
                history_permission={} if budget.histories else None,
                maximum_comparisons=max(0, budget.profiles - 1),
                news={"maximum_subjects": budget.news_subjects},
            )
            if budget.gamalytic_details:
                policy["gamalytic"] = {
                    "maximum_comparison_details": budget.gamalytic_details - 1
                }
            rows.append(
                dict(
                    policy=policy,
                    translated=translated,
                    seconds=budget.lease_seconds("report"),
                )
            )
    assert (
        proof.run(
            "budget-phase-inventory-parity",
            f"""SELECT bool_and((i->>'protected_headroom_seconds')::integer
            +(SELECT sum((v->>'seconds')::integer) FROM jsonb_array_elements(i->'phases') p(v))
            =(row->>'seconds')::integer)
        FROM jsonb_array_elements({sql_json(rows)}) a(row)
        CROSS JOIN LATERAL gmi.product_job_phase_inventory(row->'policy',(row->>'translated')::boolean) i""",
        )
        == "t"
    )
    invalid = invalid_budgets(values[-1])
    proof.run(
        "budget-invalid-fields-and-version-mixing",
        f"""DO $negative$ DECLARE v jsonb; rejected boolean; BEGIN
        FOR v IN SELECT value FROM jsonb_array_elements({sql_json(invalid)}) LOOP
            rejected:=false;
            BEGIN PERFORM gmi.automatic_product_seconds(v);
            EXCEPTION WHEN raise_exception THEN rejected:=true; END;
            IF NOT rejected THEN RAISE EXCEPTION 'Malformed budget accepted'; END IF;
        END LOOP;
        FOR v IN SELECT jsonb_build_object('created_at','2020-01-01T00:00:00Z',
                'kind',k,'execution_budget',{sql_json(values[-1])})
                FROM unnest(ARRAY['translation','strategy','unknown']) k LOOP
            rejected:=false;
            BEGIN PERFORM gmi.daily_product_deadline(v);
            EXCEPTION WHEN raise_exception THEN rejected:=true; END;
            IF NOT rejected THEN RAISE EXCEPTION 'Wrong product kind accepted'; END IF;
        END LOOP; END; $negative$""",
    )
    return dict(
        valid_budgets=len(values),
        historical_unchanged=len(historical),
        inventory_cases=len(rows),
        invalid_budgets=len(invalid),
        wrong_kinds_rejected=3,
        actual_deadline_function=True,
        full_policy_binding_and_installer=False,
    )

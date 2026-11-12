"""Actual SC52 SQL/Python parity and refusal checks, without provider IO."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.research_reports.strategy_capacity import (
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.official_web_admission_postgresql import current_policy, sample

QUERY = text(
    "SELECT jsonb_build_object('model',gmi.automatic_strategy_plan("
    ":owner,CAST(:policy AS jsonb),:created),'seconds',"
    "gmi.automatic_product_seconds(CAST(:budget AS jsonb)),"
    "'inventory',gmi.product_job_phase_inventory(CAST(:policy AS jsonb),:translated))"
)


def verify(connection: Connection) -> dict[str, Any]:
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    observed = []
    for comparisons in (None, 0, 3, 5):
        for ongoing in (False, True):
            for translated in (False, True):
                for accounting in (False, True):
                    for selected in (False, True):
                        value = current_policy(
                            comparisons=comparisons or 0,
                            ongoing=ongoing,
                            included=False,
                        ).model_dump()
                        value["strategy_cost"].update(
                            version=C_SYNTHETIC_COST_VERSION,
                            request_bytes=C_WIRE_BYTES,
                        )
                        if comparisons is None:
                            value.update(
                                profile_permission=None,
                                history_permission=None,
                                source_charge=None,
                            )
                        if selected:
                            value["strategic_wait"] = "strategic-role-wait-v1"
                        if accounting:
                            value["official_web"]["accounting_wait"] = (
                                "official-web-accounting-wait-v1"
                            )
                        policy = UniformResearchPolicy.model_validate(value)
                        plan, _, _ = sample(policy, translated=translated)
                        encoded = policy.model_dump_json()
                        connection.execute(
                            text(
                                "SELECT gmi.validate_uniform_research_policy("
                                "CAST(:policy AS jsonb))"
                            ),
                            {"policy": encoded},
                        )
                        result = connection.scalar(
                            QUERY,
                            dict(
                                owner=plan.owner_user_id,
                                policy=encoded,
                                created=plan.created_at,
                                translated=translated,
                                budget=plan.budget.model_dump_json(),
                            ),
                        )
                        assert result == dict(
                            model=plan.model_plan.model_dump(mode="json"),
                            seconds=plan.deadline_seconds,
                            inventory=ProductJobPhaseInventory.automatic(
                                plan
                            ).model_dump(mode="json"),
                        )
                        observed.append(
                            dict(
                                comparisons=comparisons,
                                ongoing=ongoing,
                                translated=translated,
                                accounting=accounting,
                                selected=selected,
                                seconds=plan.deadline_seconds,
                            )
                        )
    assert len(observed) == 64
    # Missing is the legacy profile; explicit null/unknown values must fail.
    rejected = []
    for label, query, data in (
        (
            "policy",
            "SELECT gmi.validate_uniform_research_policy(CAST(:value AS jsonb))",
            policy.model_dump(mode="json"),
        ),
        (
            "budget",
            "SELECT gmi.automatic_product_seconds(CAST(:value AS jsonb))",
            plan.budget.model_dump(mode="json"),
        ),
        (
            "model",
            "SELECT gmi.validate_automatic_strategy(:owner,CAST(:value AS jsonb))",
            plan.model_plan.model_dump(mode="json"),
        ),
        (
            "phase",
            "SELECT gmi.product_job_phase_inventory(CAST(:value AS jsonb),true)",
            policy.model_dump(mode="json"),
        ),
    ):
        for bad in (None, True, 960, "strategic-role-wait-v2"):
            altered = deepcopy(data)
            altered["strategic_wait"] = bad
            try:
                with connection.begin_nested():
                    connection.execute(
                        text(query),
                        dict(
                            value=json.dumps(altered),
                            owner=plan.owner_user_id,
                        ),
                    )
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "P0001"
            else:
                raise AssertionError(f"Invalid strategic wait accepted: {label}")
            rejected.append(dict(kind=label, value=bad))
    connection.exec_driver_sql("RESET ROLE")
    return dict(
        parity=observed,
        rejected=rejected,
        scope="SQL values only; durable dispatch and fee recovery separate",
    )

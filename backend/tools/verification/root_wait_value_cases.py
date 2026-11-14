"""SC55 SQL/Python root budget parity and invalid-profile refusal; no live IO."""

import json
from copy import deepcopy

from sqlalchemy import text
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
from tools.verification.strategic_wait_value_cases import QUERY


def verify(connection):
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    observed = []
    for comparisons in (0, 3, 5):
        for ongoing in (False, True):
            for translated in (False, True):
                for strategic in (False, True):
                    for selected in (False, True):
                        value = current_policy(
                            comparisons=comparisons, ongoing=ongoing, included=False
                        ).model_dump()
                        value["strategy_cost"].update(
                            version=C_SYNTHETIC_COST_VERSION, request_bytes=C_WIRE_BYTES
                        )
                        value["official_web"]["accounting_wait"] = (
                            "official-web-accounting-wait-v1"
                        )
                        if strategic:
                            value["strategic_wait"] = "strategic-role-wait-v1"
                        if selected:
                            value["root_wait"] = "root-role-wait-v1"
                        policy = UniformResearchPolicy.model_validate(value)
                        plan, _, _ = sample(policy, translated=translated)
                        encoded = policy.model_dump_json()
                        connection.execute(
                            text(
                                "SELECT gmi.validate_uniform_research_policy("
                                "CAST(:p AS jsonb))"
                            ),
                            dict(p=encoded),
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
                                strategic=strategic,
                                root=selected,
                                seconds=plan.deadline_seconds,
                            )
                        )
    assert len(observed) == 48
    rejected = []
    for label, query, data in (
        (
            "policy",
            "SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))",
            policy.model_dump(mode="json"),
        ),
        (
            "budget",
            "SELECT gmi.automatic_product_seconds(CAST(:p AS jsonb))",
            plan.budget.model_dump(mode="json"),
        ),
        (
            "phase",
            "SELECT gmi.product_job_phase_inventory(CAST(:p AS jsonb),true)",
            policy.model_dump(mode="json"),
        ),
    ):
        for bad in (None, True, 1110, "root-role-wait-v2"):
            altered = deepcopy(data)
            altered["root_wait"] = bad
            try:
                with connection.begin_nested():
                    connection.execute(text(query), dict(p=json.dumps(altered)))
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "P0001"
            else:
                raise AssertionError(f"Invalid root profile accepted: {label}")
            rejected.append(dict(kind=label, value=bad))
    connection.exec_driver_sql("RESET ROLE")
    return dict(
        parity=observed, rejected=rejected, scope="values only; no calls or writes"
    )

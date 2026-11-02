"""Native SC47 policy parity for expanded news, without provider dispatch."""

from __future__ import annotations

import json
from copy import deepcopy

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.strategy_capacity import (
    C_SYNTHETIC_COST_VERSION,
    C_WIRE_BYTES,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.official_web_admission_postgresql import current_policy, sample


def verify(connection: Connection) -> dict[str, object]:
    accepted, refused = [], []
    for version in (8, 9):
        for ongoing in (False, True):
            prior = current_policy(
                comparisons=3, ongoing=ongoing, included=False, version=version
            )
            for expanded in (False, True):
                value = prior.model_dump(mode="json")
                if expanded:
                    for cost in (value["strategy_cost"], value["news"]["cost"]):
                        cost.update(
                            version=C_SYNTHETIC_COST_VERSION,
                            request_bytes=C_WIRE_BYTES,
                        )
                policy = UniformResearchPolicy.model_validate_json(json.dumps(value))
                plan, _, _ = sample(policy, translated=False)
                args = dict(
                    policy=policy.model_dump_json(),
                    owner=plan.owner_user_id,
                    created=plan.created_at,
                )
                connection.execute(
                    text(
                        "SELECT gmi.validate_uniform_research_policy("
                        "CAST(:policy AS jsonb))"
                    ),
                    args,
                )
                observed = connection.scalar(
                    text(
                        "SELECT gmi.automatic_strategy_plan("
                        ":owner,CAST(:policy AS jsonb),:created)"
                    ),
                    args,
                )
                assert observed == plan.model_plan.model_dump(mode="json")
                original_plan = sample(prior, translated=False)[0]
                assert plan.reserved_usd_nano == original_plan.reserved_usd_nano
                accepted.append([version, ongoing, expanded, plan.reserved_usd_nano])
                if not expanded:
                    continue
                for fault in ("legacy-parent", "null-parent", "wire", "legacy-policy"):
                    invalid = deepcopy(value)
                    if fault == "legacy-parent":
                        invalid["strategy_cost"] = prior.model_dump(mode="json")[
                            "strategy_cost"
                        ]
                    elif fault == "null-parent":
                        invalid["strategy_cost"] = None
                    elif fault == "wire":
                        invalid["news"]["cost"]["request_bytes"] = 1048576
                    else:
                        invalid["version"] = "uniform-research-policy-v7"
                        invalid.pop("gamalytic")
                        invalid.pop("official_web", None)
                    try:
                        UniformResearchPolicy.model_validate_json(json.dumps(invalid))
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("Invalid Python policy admitted")
                    transaction = connection.begin_nested()
                    try:
                        try:
                            connection.execute(
                                text(
                                    "SELECT gmi.validate_uniform_research_policy("
                                    "CAST(:policy AS jsonb))"
                                ),
                                dict(policy=json.dumps(invalid)),
                            )
                        except DBAPIError as error:
                            assert getattr(error.orig, "sqlstate", None) == "P0001"
                        else:
                            raise AssertionError("Invalid SQL policy admitted")
                    finally:
                        transaction.rollback()
                    refused.append([version, ongoing, fault])
    return dict(
        accepted=accepted,
        refused=refused,
        scope="installed policy/model bytes and unchanged risk; no runtime dispatch",
    )

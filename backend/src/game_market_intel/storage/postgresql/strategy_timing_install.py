"""Versioned A/B timing components; no policy activation or permission changes.

The caller must admit SC36 and own a quiescent transaction. Runtime imports do
not install these components. The successor migration admits the frozen catalog.
"""

from collections.abc import Callable
from functools import partial

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import strategy_timing_collection_rules as c
from game_market_intel.storage.postgresql import strategy_timing_policy_rules as p
from game_market_intel.storage.postgresql.automatic_candidate_append import (
    SIGNATURE as APPEND,
)
from game_market_intel.storage.postgresql.automatic_collection_registration import (
    SIGNATURE as TARGET,
)
from game_market_intel.storage.postgresql.automatic_collection_schema import (
    AUTHORITY_SIGNATURE as COLLECTION_ALLOWED,
)
from game_market_intel.storage.postgresql.automatic_original_schema import (
    ALLOWED_SIGNATURE as ORIGINAL_ALLOWED,
)
from game_market_intel.storage.postgresql.automatic_original_schema import (
    REGISTER_SIGNATURE as ORIGINAL_REGISTER,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH_SIGNATURE as PUBLISH,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    READ_SIGNATURE as READ_COLLECTION,
)
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER_SIGNATURE as REGISTER,
)
from game_market_intel.storage.postgresql.competition_collection_store import (
    SIGNATURE as SOURCE_COMMAND,
)
from game_market_intel.storage.postgresql.competition_model_commands import (
    COMMAND_SIGNATURE as STRATEGY_COMMAND,
)
from game_market_intel.storage.postgresql.competition_model_commands import (
    GUARD_SIGNATURE as MODEL_GUARD,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def _collection_allowed(previous: str) -> str:
    return c.manual_retention(
        p.current_policy(previous, "p.policy"), "p_plan", positive=1
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    "automatic_strategy_plan(uuid,jsonb)": p.strategy_plan,
    "validate_automatic_strategy(uuid,jsonb)": p.strategy_validator,
    "automatic_product_seconds(jsonb)": p.seconds,
    "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": p.finite_plan,
    "validate_uniform_research_policy(jsonb)": p.uniform_validator,
    "bind_automatic_research_plan(uuid,bytea)": p.bind_request,
    "validate_automatic_product_state(jsonb)": p.state,
    "daily_product_deadline(jsonb)": p.budget_branch,
    "competition_product_budget_guard()": p.budget_branch,
    STRATEGY_COMMAND: p.strategy_command,
    "validate_competition_plan(jsonb)": c.validator,
    TARGET: c.target,
    APPEND: c.append,
    REGISTER: c.registration,
    MODEL_GUARD: c.model_guard,
    COLLECTION_ALLOWED: _collection_allowed,
    ORIGINAL_ALLOWED: partial(p.current_policy, expression="p.policy"),
    ORIGINAL_REGISTER: partial(p.current_policy, expression="policy"),
    SOURCE_COMMAND: partial(
        c.manual_retention, expression="p_plan", positive=0, negative=1
    ),
    PUBLISH: partial(c.manual_retention, expression="p_plan", positive=3, negative=1),
    READ_COLLECTION: partial(c.manual_retention, expression="t.plan", positive=1),
}

DDL = """
ALTER TABLE gmi.competition_collection_runs DROP CONSTRAINT collection_plan_version;
ALTER TABLE gmi.competition_collection_runs ADD CONSTRAINT collection_plan_version
    CHECK(COALESCE(plan->>'version','') IN (
        'strategic-competition-plan-v2','strategic-competition-plan-v3',
        'strategic-competition-plan-v5'));
"""


def install_components(connection: Connection) -> None:
    """Replace exact admitted bodies, retaining signatures, ownership and ACLs."""
    definitions = [
        transform(body(connection, signature))
        for signature, transform in TRANSFORMS.items()
    ]
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(DDL))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")

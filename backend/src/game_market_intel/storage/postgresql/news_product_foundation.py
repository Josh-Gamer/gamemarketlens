"""Install C source/checkpoint foundation without activating its policy."""

from collections.abc import Callable

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import automatic_news_input_schema as inputs
from game_market_intel.storage.postgresql import history_transport_rules as history
from game_market_intel.storage.postgresql import news_collection_commands as commands
from game_market_intel.storage.postgresql import (
    news_collection_registration as register,
)
from game_market_intel.storage.postgresql import news_collection_schema as news
from game_market_intel.storage.postgresql import news_competition_identity as identities
from game_market_intel.storage.postgresql import news_competition_rules as collection
from game_market_intel.storage.postgresql import news_policy_rules as policy_rules
from game_market_intel.storage.postgresql import (
    news_projection_publication as projection,
)
from game_market_intel.storage.postgresql import news_quote_rules as quote_rules
from game_market_intel.storage.postgresql import product_job_phase_schema as checkpoint
from game_market_intel.storage.postgresql.automatic_candidate_append import (
    SIGNATURE as APPEND_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

FUNCTIONS = (
    (checkpoint.INVENTORY_SIGNATURE, checkpoint.INVENTORY, False),
    (checkpoint.VALIDATE_SIGNATURE, checkpoint.VALIDATE, False),
    (checkpoint.READ_SIGNATURE, checkpoint.READ, True),
    (register.SIGNATURE, register.REGISTER, True),
    (commands.SIGNATURE, commands.COMMAND, True),
    (news.READ_SIGNATURE, news.READ, True),
    (projection.PUBLISH_SIGNATURE, projection.PUBLISH, True),
    (projection.READ_SIGNATURE, projection.READ, True),
    (inputs.SIGNATURE, inputs.READ, True),
    (identities.SIGNATURE, identities.VALIDATE, False),
)
FINITE_PLAN_SIGNATURE = "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)"
TRANSFORMS: dict[str, Callable[[str], str]] = {
    **history.TRANSFORMS,
    "validate_competition_plan(jsonb)": collection.validator,
    APPEND_SIGNATURE: collection.append,
    PUBLISH_SIGNATURE: collection.publication,
    "validate_uniform_research_policy(jsonb)": policy_rules.uniform_validator,
    "automatic_strategy_plan(uuid,jsonb)": policy_rules.strategy_plan,
    FINITE_PLAN_SIGNATURE: policy_rules.finite_plan,
    "automatic_product_seconds(jsonb)": policy_rules.seconds,
    "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": quote_rules.quote,
}


def install(c: Connection) -> None:
    """Caller owns predecessor admission and rollback; no version changes here."""
    replacements = [change(body(c, key)) for key, change in TRANSFORMS.items()]
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in (checkpoint.DDL, news.DDL, projection.DDL, history.DDL):
        c.execute(text(definition))
    for statement in news.security_statements():
        # Function revocations are applied by their owner immediately after
        # creation below; they cannot precede creation on a fresh database.
        if not statement.startswith("REVOKE ALL ON FUNCTION "):
            c.execute(text(statement))
    c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition, public in FUNCTIONS:
        c.execute(text(definition))
        c.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        if public:
            c.exec_driver_sql(
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} "
                "TO gmi_authenticated_runtime"
            )
    for definition in replacements:
        c.execute(text(definition))
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    c.exec_driver_sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    c.exec_driver_sql("RESET ROLE")

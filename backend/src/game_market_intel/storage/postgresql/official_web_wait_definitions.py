"""Closed SC48-to-wait object inventory; no installation or grants by import."""

from collections.abc import Callable

from game_market_intel.storage.postgresql import (
    official_web_wait_authority as authority,
)
from game_market_intel.storage.postgresql import (
    official_web_wait_completion as completion,
)
from game_market_intel.storage.postgresql import official_web_wait_custody as custody
from game_market_intel.storage.postgresql import (
    official_web_wait_lifecycle as lifecycle,
)
from game_market_intel.storage.postgresql import official_web_wait_lookup as lookup
from game_market_intel.storage.postgresql import official_web_wait_open as handoff
from game_market_intel.storage.postgresql import official_web_wait_origin as origin
from game_market_intel.storage.postgresql import official_web_wait_plan_rules as plans
from game_market_intel.storage.postgresql import official_web_wait_public as public
from game_market_intel.storage.postgresql import official_web_wait_recovery as recovery
from game_market_intel.storage.postgresql import official_web_wait_resume as resume
from game_market_intel.storage.postgresql import official_web_wait_schema as schema
from game_market_intel.storage.postgresql import official_web_wait_source as source

MODULES = (
    plans,
    schema,
    authority,
    origin,
    custody,
    handoff,
    lookup,
    completion,
    lifecycle,
    recovery,
    source,
    resume,
)
FUNCTIONS = tuple(item for module in MODULES for item in module.FUNCTIONS)
RUNTIME_SIGNATURES = tuple(
    signature
    for module in (handoff, lookup, completion, lifecycle, source, resume)
    for signature in module.RUNTIME_SIGNATURES
)
TRIGGER_SIGNATURES = (schema.GUARD_SIGNATURE, schema.LOOKUP_GUARD_SIGNATURE)

TRANSFORMS: dict[str, Callable[[str], str]] = {
    "official_web_policy_reservations(jsonb)": plans.reservations,
    "automatic_product_seconds(jsonb)": plans.seconds,
    "product_job_phase_inventory(jsonb,boolean)": plans.inventory,
    "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": plans.finite_plan,
    "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": plans.quote,
    "bind_automatic_research_plan(uuid,bytea)": plans.bind,
    "validate_automatic_product_state(jsonb)": plans.state,
    (
        "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)"
    ): plans.start,
    (
        "official_web_product_command_internal"
        "(uuid,integer,bytea,bytea,integer,text,bytea)"
    ): plans.product_command,
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": plans.checkpoint,
    "product_job_resumable(gmi.product_jobs)": recovery.resumable,
    "product_job_public(gmi.product_jobs)": public.public_status,
    "reap_daily_products(uuid)": recovery.settlement,
    "next_model_recovery()": recovery.wakeup,
    "require_product_job_source(uuid,uuid,text)": source.source,
    "source_parent_deadline(uuid,uuid,text)": source.parent,
    "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)": source.command,
    "read_event_model_input_internal(uuid,uuid,integer)": origin.source_reader,
    "read_completed_event_model_input_internal(uuid,uuid)": origin.source_reader,
}

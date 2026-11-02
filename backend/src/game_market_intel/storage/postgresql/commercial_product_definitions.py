"""Exact SC43 successors and private commercial function inventory."""

from collections.abc import Callable

from game_market_intel.storage.postgresql import (
    automatic_gamalytic_commands as commands,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_owned as comparison,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_comparison_schema as derive,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_input_schema as inputs,
)
from game_market_intel.storage.postgresql import (
    automatic_gamalytic_target_schema as target,
)
from game_market_intel.storage.postgresql import commercial_plan_rules as plans
from game_market_intel.storage.postgresql import commercial_policy_rules as policy
from game_market_intel.storage.postgresql import commercial_product_budget as budget
from game_market_intel.storage.postgresql import (
    commercial_product_compatibility as compatibility,
)
from game_market_intel.storage.postgresql import commercial_product_start as execution
from game_market_intel.storage.postgresql import (
    commercial_strategy_publication as publication,
)
from game_market_intel.storage.postgresql import gamalytic_allowance_schema as allowance
from game_market_intel.storage.postgresql import (
    gamalytic_collection_schema as collection,
)
from game_market_intel.storage.postgresql import gamalytic_phase_result_schema as result
from game_market_intel.storage.postgresql import gamalytic_phase_schema as phase
from game_market_intel.storage.postgresql import gamalytic_report_read_schema as reader
from game_market_intel.storage.postgresql import gamalytic_source_schedule as schedule
from game_market_intel.storage.postgresql import gamalytic_strategy_read_schema as saved
from game_market_intel.storage.postgresql import language_collection_rules as language
from game_market_intel.storage.postgresql import language_plan_rules as language_plan
from game_market_intel.storage.postgresql import news_canonical_concurrency as canonical
from game_market_intel.storage.postgresql import news_cost_concurrency as news_cost
from game_market_intel.storage.postgresql import (
    news_strategy_publication as news_strategy,
)
from game_market_intel.storage.postgresql import (
    product_job_collection_handoff as prior_collection,
)
from game_market_intel.storage.postgresql import product_job_commercial_access as access
from game_market_intel.storage.postgresql import (
    product_job_commercial_checkpoint as checkpoint,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_handoff as handoff,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_progress as progress,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_reference as reference,
)
from game_market_intel.storage.postgresql import product_job_commercial_resume as resume
from game_market_intel.storage.postgresql import product_job_phase_coverage as coverage
from game_market_intel.storage.postgresql import product_job_phase_handoff as research
from game_market_intel.storage.postgresql import product_job_phase_model as model
from game_market_intel.storage.postgresql import product_job_phase_source as source
from game_market_intel.storage.postgresql import product_job_phase_start as start
from game_market_intel.storage.postgresql import strategy_capacity_rules as capacity
from game_market_intel.storage.postgresql import (
    strategy_saved_reference as strategy,
)

TABLES = (*allowance.TABLES, *collection.TABLES, *phase.TABLES)
SCHEMA_MODULES = (allowance, collection, phase, result)
DDL = (
    *tuple(module.DDL for module in SCHEMA_MODULES),
    schedule.DDL,
    plans.DDL,
    language_plan.DDL,
    capacity.DDL,
)

FUNCTIONS = (
    (allowance.CONFIGURE_SIGNATURE, allowance.CONFIGURE),
    (allowance.RESERVE_SIGNATURE, allowance.RESERVE),
    (allowance.COMMAND_SIGNATURE, allowance.COMMAND),
    (collection.READ_SIGNATURE, collection.READ),
    (collection.REGISTER_SIGNATURE, collection.REGISTER),
    (collection.COMMAND_SIGNATURE, collection.COMMAND),
    (phase.VALIDATE_SIGNATURE, phase.VALIDATE),
    (phase.READ_SIGNATURE, phase.READ),
    (phase.REGISTER_SIGNATURE, phase.REGISTER),
    (phase.CALL_SIGNATURE, phase.REGISTER_CALL),
    (inputs.CAPTURE_SIGNATURE, inputs.CAPTURE),
    (inputs.SIGNATURE, inputs.TARGET),
    (target.DERIVE_SIGNATURE, target.DERIVE),
    (target.BIND_SIGNATURE, target.BIND),
    (target.RESERVE_SIGNATURE, target.RESERVE),
    (derive.SIGNATURE, derive.DERIVE),
    (comparison.READ_SIGNATURE, comparison.READ),
    (comparison.BIND_SIGNATURE, comparison.BIND),
    (comparison.RESERVE_SIGNATURE, comparison.RESERVE),
    (commands.REQUIRE_SIGNATURE, commands.REQUIRE),
    (commands.COMMAND_SIGNATURE, commands.COMMAND),
    (result.READ_SIGNATURE, result.READ),
    (result.EXPIRED_CAPTURE_SIGNATURE, result.EXPIRED_CAPTURE),
    (result.EXPIRED_INVENTORY_SIGNATURE, result.EXPIRED_INVENTORY),
    (result.EXPIRED_BIND_SIGNATURE, result.EXPIRED_BIND),
    (result.PUBLISH_SIGNATURE, result.PUBLISH),
    (result.EXPIRE_SIGNATURE, result.EXPIRE),
    (result.UNSTARTED_SIGNATURE, result.UNSTARTED),
    (schedule.REQUIRE_SIGNATURE, schedule.REQUIRE),
    (reference.SIGNATURE, reference.REFERENCE),
    (resume.READY_SIGNATURE, resume.READY),
    (handoff.SIGNATURE, handoff.HANDOFF),
    (saved.SIGNATURE, saved.READ),
    (reader.SIGNATURE, reader.READ),
    (publication.SIGNATURE, publication.SOURCES),
)
TRANSFORMS: dict[str, Callable[[str], str]] = {
    **compatibility.TRANSFORMS,
    "news_binding_canonical(jsonb,integer)": canonical.canonical,
    news_cost.SIGNATURE: news_cost.command,
    "validate_automatic_strategy(uuid,jsonb)": capacity.strategy_validator,
    "validate_uniform_research_policy(jsonb)": lambda prior: capacity.uniform_validator(
        language.policy(policy.uniform_validator(prior))
    ),
    "validate_competition_news_identities(jsonb,jsonb)": language.identities,
    "validate_competition_plan(jsonb)": lambda prior: capacity.collection_validator(
        language_plan.validator(prior)
    ),
    "publish_competition_collection(uuid,text,uuid,text,jsonb,jsonb,bytea)": (
        language_plan.publication
    ),
    "read_competition_collection(uuid,text,uuid)": language_plan.saved_read,
    "register_automatic_collection(uuid,uuid,uuid,bytea,jsonb,bytea,bytea)": (
        lambda prior: language_plan.target(compatibility.collection_target(prior))
    ),
    "automatic_collection_allowed(uuid,uuid,uuid,jsonb)": (
        lambda prior: language_plan.authority(compatibility.continuing(prior))
    ),
    (
        "append_automatic_candidates(uuid,uuid,text,bytea,jsonb,jsonb,bytea,bytea,bytea[])"
    ): lambda prior: language_plan.append(compatibility.original_registration(prior)),
    (
        "register_competition_collection(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)"
    ): lambda prior: language_plan.registration(
        compatibility.collection_registration(prior)
    ),
    "competition_collection_command(uuid,text,uuid,text,text,text,jsonb,bytea)": (
        language_plan.command
    ),
    "automatic_strategy_plan(uuid,jsonb)": lambda prior: capacity.strategy_plan(
        policy.strategy_plan(prior)
    ),
    "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": policy.finite_plan,
    "automatic_product_seconds(jsonb)": budget.seconds,
    "validate_automatic_product_state(jsonb)": budget.state,
    "daily_product_deadline(jsonb)": budget.budget_branch,
    "competition_product_budget_guard()": budget.budget_branch,
    "bind_automatic_research_plan(uuid,bytea)": plans.bind,
    "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": plans.quote,
    "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)": (
        execution.start
    ),
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": lambda prior: (
        capacity.checkpoint(checkpoint.validation(prior))
    ),
    coverage.SIGNATURE: access.coverage,
    model.SIGNATURE: access.model,
    source.BIND_SIGNATURE: access.collection_binding,
    "require_product_job_source(uuid,uuid,text)": lambda prior: schedule.source(
        access.source_operation(prior)
    ),
    "source_parent_deadline(uuid,uuid,text)": schedule.parent,
    "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)": schedule.command,
    research.SIGNATURE: progress.research,
    prior_collection.SIGNATURE: progress.collection,
    prior_collection.REFERENCE_SIGNATURE: lambda prior: language_plan.reference(
        progress.collection_reference(prior)
    ),
    start.SIGNATURE: progress.initialize,
    "product_job_transition_guard()": progress.transition,
    "product_job_resumable(gmi.product_jobs)": resume.eligible,
    "resume_product_job(uuid,uuid,uuid,bigint)": resume.resume,
    "competition_model_guard(uuid,text,uuid,text,text,jsonb,jsonb,bytea)": (
        lambda prior: capacity.competition(publication.competition(prior))
    ),
    "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)": (
        publication.original
    ),
    news_strategy.COMMAND_SIGNATURE: lambda prior: capacity.command(
        publication.command(prior)
    ),
    strategy.SIGNATURE: publication.reference,
}

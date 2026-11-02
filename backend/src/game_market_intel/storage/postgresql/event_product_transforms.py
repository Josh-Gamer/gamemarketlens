"""Apply mixed-event successors to the admitted installed SC46 definitions."""

import re
from collections.abc import Callable

from game_market_intel.storage.postgresql import (
    commercial_strategy_publication as commercial,
)
from game_market_intel.storage.postgresql import event_absence_publication as absence
from game_market_intel.storage.postgresql import event_model_completion as completion
from game_market_intel.storage.postgresql import event_model_fees as fees
from game_market_intel.storage.postgresql import event_model_steam as steam
from game_market_intel.storage.postgresql import event_reviewed_publication as reviewed
from game_market_intel.storage.postgresql import event_runtime_interfaces as runtime
from game_market_intel.storage.postgresql import (
    event_strategy_publication as publication,
)
from game_market_intel.storage.postgresql import news_absence_publication as old_absence
from game_market_intel.storage.postgresql import news_model_completion as old_completion
from game_market_intel.storage.postgresql import (
    news_reviewed_publication as old_reviewed,
)
from game_market_intel.storage.postgresql import news_saved_reference as old_reference
from game_market_intel.storage.postgresql import (
    official_web_budget_admission as assessed,
)
from game_market_intel.storage.postgresql import (
    official_web_checkpoint_rules as checkpoint,
)
from game_market_intel.storage.postgresql import official_web_commercial_access as saved
from game_market_intel.storage.postgresql import (
    official_web_execution_rules as execution,
)
from game_market_intel.storage.postgresql import (
    official_web_parent_compatibility,
)
from game_market_intel.storage.postgresql import official_web_phase_access as access
from game_market_intel.storage.postgresql import (
    official_web_plan_rules as plans,
)
from game_market_intel.storage.postgresql import official_web_policy_rules as policy
from game_market_intel.storage.postgresql import (
    official_web_registration as registration,
)
from game_market_intel.storage.postgresql import official_web_resume as resume
from game_market_intel.storage.postgresql import (
    official_web_source_schedule as schedule,
)
from game_market_intel.storage.postgresql import official_web_unsent_recovery as unsent
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def installed_successor(previous: str, transform: Callable[[str], str]) -> str:
    """Normalize only the CREATE header required by legacy exact constructors."""
    prefix = "CREATE OR REPLACE FUNCTION "
    if not previous.startswith(prefix):
        raise ValueError("Installed function header differs.")
    plain = replace_once(previous, prefix, "CREATE FUNCTION ")
    result = transform(plain)
    if result.startswith("CREATE FUNCTION "):
        return replace_once(result, "CREATE FUNCTION ", prefix)
    if not result.startswith(prefix):
        raise ValueError("Successor function header differs.")
    return result


def function_source(definition: str) -> str:
    """Compare function source independently of PostgreSQL's formatted header."""
    match = re.search(r"\bAS\s+(\$[A-Za-z_]*\$)", definition, flags=re.IGNORECASE)
    if match is None:
        raise ValueError("Function source delimiter unavailable.")
    parts = definition.split(match[1])
    if len(parts) != 3 or not parts[1].strip():
        raise ValueError("Function source delimiter differs.")
    return parts[1]


def exact_source(expected: str, successor: str) -> Callable[[str], str]:
    """Retain catalog attributes, reject drift; no fuzzy body replacement."""
    before, after = function_source(expected), function_source(successor)

    def transform(previous: str) -> str:
        if function_source(previous) != before:
            raise ValueError("Event function predecessor source differs.")
        return replace_once(previous, before, after)

    return transform


TRANSFORMS: dict[str, Callable[[str], str]] = {
    **official_web_parent_compatibility.TRANSFORMS,
    assessed.ADMISSION_SIGNATURE: assessed.admission_read,
    assessed.ALLOWANCE_SIGNATURE: assessed.allowance_change,
    "validate_uniform_research_policy(jsonb)": policy.uniform_validator,
    "automatic_strategy_plan(uuid,jsonb)": policy.strategy_plan,
    "automatic_strategy_plan(uuid,jsonb,timestamp with time zone)": policy.finite_plan,
    "automatic_product_seconds(jsonb)": plans.seconds,
    "product_job_validate_quote(uuid,uuid,text,jsonb,jsonb)": plans.quote,
    "bind_automatic_research_plan(uuid,bytea)": execution.bind,
    "validate_automatic_product_state(jsonb)": execution.state,
    "daily_product_deadline(jsonb)": execution.budget_branch,
    "reconcile_product_jobs()": unsent.reconcile,
    "reap_daily_products(uuid)": unsent.expiry,
    "competition_product_budget_guard()": execution.budget_guard,
    "product_job_daily_admission_guard()": execution.daily_admission,
    "start_product_job(uuid,uuid,uuid,bigint,timestamp with time zone,bytea)": (
        execution.start
    ),
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": checkpoint.validation,
    "initialize_product_job_checkpoint(uuid,uuid)": checkpoint.initialize,
    "product_job_session_coverage_until(gmi.product_jobs,boolean)": execution.coverage,
    "require_product_job_model_phase(uuid,uuid,text)": access.model,
    "bind_product_job_collection(uuid,uuid,text,uuid,boolean)": (
        access.collection_binding
    ),
    "require_product_job_source(uuid,uuid,text)": lambda prior: schedule.source(
        access.source_operation(prior)
    ),
    "source_parent_deadline(uuid,uuid,text)": schedule.parent,
    "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)": schedule.command,
    (
        "product_job_commercial_reference"
        "(gmi.product_jobs,jsonb,timestamp with time zone)"
    ): access.commercial_reference,
    "handoff_product_job_commercial(uuid,uuid,text)": access.commercial_handoff,
    "product_job_commercial_calls_ready(gmi.product_jobs,jsonb)": (
        resume.commercial_ready
    ),
    "product_job_resumable(gmi.product_jobs)": resume.eligible,
    "resume_product_job(uuid,uuid,uuid,bigint)": resume.resume,
    "capture_automatic_gamalytic_input(uuid,uuid,text,text)": saved.capture,
    "derive_automatic_gamalytic_target(jsonb,uuid,timestamp with time zone)": (
        saved.target
    ),
    (
        "derive_automatic_gamalytic_comparisons"
        "(jsonb,jsonb,uuid,jsonb,timestamp with time zone)"
    ): saved.comparisons,
    "capture_expired_gamalytic_input(uuid,uuid,text,text)": saved.capture,
    "read_saved_gamalytic_report(uuid,text)": saved.report,
    "read_saved_gamalytic_phases(uuid,text,uuid,text)": saved.strategy,
    (
        "derive_automatic_news_binding"
        "(jsonb,timestamp with time zone,timestamp with time zone)"
    ): registration.news_derivation,
    "require_automatic_news_binding(uuid,uuid,uuid,bytea)": steam.binding,
    "require_known_news_binding(uuid,uuid,uuid,bytea)": steam.binding,
    "require_running_news_binding(uuid,uuid,uuid,bytea)": steam.binding,
    "require_completed_news_binding(uuid,uuid,uuid,bytea)": steam.binding,
    "require_news_model_input(uuid,uuid,integer)": lambda prior: fees.input_router(
        prior, running=False
    ),
    "read_running_news_model_input(uuid,uuid)": lambda prior: fees.input_router(
        prior, running=True
    ),
    "reserve_news_models(uuid,uuid,bytea)": lambda prior: assessed.shared_reservations(
        fees.reserve(prior)
    ),
    "news_model_cost_command(uuid,uuid,text,text,text,bigint)": fees.command,
    old_completion.INPUT_SIGNATURE: exact_source(
        old_completion.INPUT, completion.ROUTER
    ),
    old_completion.SIGNATURE: exact_source(old_completion.CAPTURE, completion.CAPTURE),
    old_reference.SIGNATURE: exact_source(old_reference.REFERENCE, reviewed.ROUTER),
    "daily_product_attempt_immutable()": absence.immutable,
    old_reviewed.SIGNATURE: exact_source(old_reviewed.PUBLISH, runtime.REVIEWED),
    old_absence.PUBLISH_SIGNATURE: exact_source(old_absence.PUBLISH, runtime.ABSENCE),
    old_absence.READ_SIGNATURE: exact_source(old_absence.READ, runtime.READ),
    commercial.SIGNATURE: publication.sources,
    "competition_model_guard(uuid,text,uuid,text,text,jsonb,jsonb,bytea)": (
        publication.competition
    ),
    "automatic_original_guard(uuid,text,uuid,text,text,jsonb,bytea)": (
        publication.original
    ),
    "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)": (
        lambda prior: assessed.shared_reservations(publication.command(prior))
    ),
    "product_job_strategy_reference(gmi.product_jobs,timestamp with time zone)": (
        publication.reference
    ),
    "research_cost_command_before_trial(uuid,uuid,text,text,jsonb,bigint)": (
        assessed.shared_reservations
    ),
    "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)": (
        assessed.shared_reservations
    ),
    "apply_historical_model_risk(uuid,uuid,uuid,text,bigint,text,jsonb)": (
        assessed.shared_reservations
    ),
    "configure_research_trial(text,jsonb)": assessed.trial_restoration,
    "product_job_allowance(uuid,text,bigint,timestamp with time zone,uuid)": (
        assessed.daily_allowance
    ),
}

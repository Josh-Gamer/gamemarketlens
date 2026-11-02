"""SC47 budget admission successors; prior migration definitions stay unchanged.

Assessed source spending remains separate from actual/held money. These literal
transforms preserve existing eligibility, model permits, limits and exemptions.
No function is installed by importing this module.
"""
# Fixed catalog text only.
# ruff: noqa: E501

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

ADMISSION_SIGNATURE = "read_administration_incident_admission(uuid,uuid)"
ADMISSION_OWNER = "gmi_operator_function_owner"
ALLOWANCE_SIGNATURE = "change_administration_allowance(uuid,uuid,uuid,text,jsonb,text)"


def allowance_change(previous: str) -> str:
    """A reviewed adjustment cannot remove an already incurred assessment."""
    return replace_once(
        previous,
        "(state#>>'{usage,held_units}')::bigint);",
        "(state#>>'{usage,held_units}')::bigint+"
        "COALESCE((state#>>'{usage,assessed_units}')::bigint,0));",
    )


def admission_read(previous: str) -> str:
    """Version the passive projection without changing its guard or scope."""
    result = replace_once(
        previous,
        "'observed_at',s.now,'basis','current_admission_records','dispatch_authorized',false,",
        "'observed_at',s.now,'basis','current_admission_records','dispatch_authorized',false,\n"
        "        'budget_accounting_version','separate-assessed-v1',",
    )
    for alias in ("o", "c"):
        result = replace_once(
            result,
            f"'held_units',{alias}.held_units,'active',{alias}.active_count",
            f"'held_units',{alias}.held_units,'assessed_units',{alias}.assessed_units,"
            f"'active',{alias}.active_count",
        )
    # DailyUsage deliberately omits zero assessed_units on serialization.
    # A missing daily row stays absent; no successful-count property is inferred.
    return replace_once(
        result,
        "'policy',p.limits,'usage',d.usage,",
        "'policy',p.limits,'usage',d.usage,\n"
        "            'assessed_units',CASE WHEN d.usage IS NULL THEN NULL\n"
        "                ELSE COALESCE(d.usage->'assessed_units','0'::jsonb) END,",
    )


def shared_reservations(previous: str) -> str:
    """Charge assessed spending before reserving model or reinstated risk."""
    if ".assessed_units" in previous:
        raise ValueError("Assessed shared budget already installed.")
    result = previous
    for alias in ("control", "account"):
        result = replace_once(
            result,
            f"{alias}.spent_units+{alias}.held_units+",
            f"{alias}.spent_units+{alias}.held_units+{alias}.assessed_units+",
        )
    return result


def trial_restoration(previous: str) -> str:
    """Closing an old trial must preserve all already incurred budget charges."""
    result = previous
    for before, after in (
        (
            "greatest(trial.prior_global_limit,spent_units+held_units)",
            "greatest(trial.prior_global_limit,spent_units+held_units+assessed_units)",
        ),
        (
            "greatest(trial.prior_owner_limit,spent_units+held_units)",
            "greatest(trial.prior_owner_limit,spent_units+held_units+assessed_units)",
        ),
        (
            "greatest(COALESCE(m.prior_limit,0),a.spent_units+a.held_units)",
            "greatest(COALESCE(m.prior_limit,0),a.spent_units+a.held_units+a.assessed_units)",
        ),
    ):
        result = replace_once(result, before, after)
    return result


def daily_allowance(previous: str) -> str:
    """Legacy absence is zero only when no assessed charge requires the field."""
    if "Assessed product budget" in previous:
        raise ValueError("Assessed daily allowance already installed.")
    result = replace_once(
        previous,
        "    IF COALESCE((usage->>'spent_units')::numeric,0)+COALESCE((usage->>'held_units')::numeric,0)",
        """    IF usage ? 'assessed_units' AND (
        jsonb_typeof(usage->'assessed_units') IS DISTINCT FROM 'number'
        OR COALESCE(usage->>'assessed_units','') !~ '^(0|[1-9][0-9]{0,15})$'
        OR (usage->>'assessed_units')::numeric>9000000000000000)
    THEN RAISE EXCEPTION 'Assessed product budget is invalid.'; END IF;
    IF NOT COALESCE(usage ? 'assessed_units',false) AND EXISTS(
        SELECT 1 FROM gmi.daily_product_attempts a,
            LATERAL jsonb_array_elements(a.state->'source_charges') c
        WHERE a.owner_user_id=p_owner AND a.day=usage_day
          AND c#>>'{receipt,money}' IS NULL AND (c->'receipt') ? 'budget_assessment')
    THEN RAISE EXCEPTION 'Assessed product budget is missing.'; END IF;
    IF COALESCE((usage->>'spent_units')::numeric,0)+COALESCE((usage->>'held_units')::numeric,0)
        +COALESCE((usage->>'assessed_units')::numeric,0)""",
    )
    return result

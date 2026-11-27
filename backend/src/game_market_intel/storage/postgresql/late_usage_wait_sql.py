"""Version the receipt schedule on the original plan and immutable wait.

The phase inventory, four-read limit, source-turn lease and money guards are
shared by both schedules. Existing capsules keep their original clocks.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Literal SQL fragments for the catalog-verified SC78 predecessor.
# ruff: noqa: E501
V1 = "'official-web-accounting-wait-v1'"
V2 = "'official-web-accounting-wait-v2'"
REVIEWED1 = "'reviewed-event-accounting-wait-v1'"
REVIEWED2 = "'reviewed-event-accounting-wait-v2'"
PLAN_MODE = "plan#>>'{policy,official_web,accounting_wait}'"
WEB_MODE = "p#>>'{official_web,accounting_wait}'"
SCOPE_MODE = "w.scope->>'version'"
FROZEN_MODE = (
    f"CASE {SCOPE_MODE} WHEN {V1} THEN {V1} WHEN {REVIEWED1} THEN {V1} "
    f"WHEN {V2} THEN {V2} WHEN {REVIEWED2} THEN {V2} END"
)


def _offsets(row: str) -> str:
    return (
        f"(CASE WHEN {row}.scope->>'version' IN ({V2},{REVIEWED2}) "
        "THEN ARRAY[0,900,1500,2400] ELSE ARRAY[0,300,900,1500] END)"
    )


def _window(mode: str) -> str:
    return f"(CASE WHEN {mode}={V2} THEN interval '2520 seconds' ELSE interval '1800 seconds' END)"


def _plan_check(field: str) -> tuple[str, str]:
    return f"{field}={V1}", f"{field}={FROZEN_MODE}"


OPEN = "open_official_web_accounting_wait(uuid,uuid,bytea)"
HANDOFF = "handoff_product_job_news(uuid,uuid)"
TRANSFORMS = {
    "official_web_accounting_wait_seconds(jsonb)": (
        (
            f"p_mode IS DISTINCT FROM to_jsonb({V1}::text)",
            f"p_mode NOT IN (to_jsonb({V1}::text),to_jsonb({V2}::text))",
        ),
    ),
    "official_web_policy_reservations(jsonb)": (
        (
            f"p_web->>'accounting_wait' IS DISTINCT FROM {V1}",
            f"COALESCE(p_web->>'accounting_wait','') NOT IN ({V1},{V2})",
        ),
    ),
    "read_official_web_wait_input_internal(uuid,uuid)": (
        (
            f"attempt.state#>>'{{execution_budget,official_web_accounting_wait}}'\n            IS DISTINCT FROM {V1}",
            f"COALESCE(attempt.state#>>'{{execution_budget,official_web_accounting_wait}}','') NOT IN ({V1},{V2})",
        ),
    ),
    "capture_official_web_wait_resume(uuid,uuid)": (
        (f"{PLAN_MODE}={V1}", f"{PLAN_MODE} IN ({V1},{V2})"),
    ),
    "official_web_wait_source_origin_internal(uuid,uuid,uuid,text)": (
        _plan_check(f"e.{PLAN_MODE}"),
    ),
    "official_web_wait_lookup_current_internal(gmi.product_jobs)": (
        _plan_check(WEB_MODE),
    ),
    "product_job_resumable(gmi.product_jobs)": (_plan_check(PLAN_MODE),),
    "reconcile_official_web_accounting_waits()": (
        _plan_check("p.policy#>>'{official_web,accounting_wait}'"),
    ),
    "claim_official_web_accounting_lookup(uuid)": (
        ("(ARRAY[0,300,900,1500])", _offsets("w")),
    ),
    "guard_official_web_accounting_lookup_internal()": (
        ("(ARRAY[0,300,900,1500])", _offsets("waiting")),
    ),
    "next_official_web_accounting_lookup()": (
        ("(ARRAY[0,300,900,1500])", _offsets("w")),
    ),
    "product_job_transition_guard()": (
        (f"{SCOPE_MODE}={REVIEWED1}", f"{SCOPE_MODE} IN ({REVIEWED1},{REVIEWED2})"),
    ),
    "publish_reviewed_events_internal(uuid,uuid,integer,bytea)": (
        (f"{SCOPE_MODE}={REVIEWED1}", f"{SCOPE_MODE} IN ({REVIEWED1},{REVIEWED2})"),
    ),
    OPEN: (
        (
            "    stamp timestamptz; opened timestamptz;",
            "    mode text; stamp timestamptz; opened timestamptz;",
        ),
        (
            "    IF journal.run_id IS NULL OR journal.state<>'known' OR journal.closed_at IS NULL\n"
            "       OR NOT EXISTS(SELECT 1 FROM gmi.automatic_research_plans\n"
            "            WHERE owner_user_id=p_owner AND attempt_id=p_request\n"
            f"                AND {PLAN_MODE}={V1})",
            f"    SELECT {PLAN_MODE} INTO mode FROM gmi.automatic_research_plans\n"
            "        WHERE owner_user_id=p_owner AND attempt_id=p_request;\n"
            "    IF journal.run_id IS NULL OR journal.state<>'known' OR journal.closed_at IS NULL\n"
            f"       OR COALESCE(mode,'') NOT IN ({V1},{V2})",
        ),
        (f"v->>'version' IS DISTINCT FROM {V1}", "v->>'version' IS DISTINCT FROM mode"),
        ("least(opened+interval '1800 seconds',", f"least(opened+{_window('mode')},"),
        (
            f"expected:=jsonb_build_object('version',{V1},",
            "expected:=jsonb_build_object('version',mode,",
        ),
    ),
    HANDOFF: (
        (
            "    reviewed jsonb; refs jsonb;",
            "    mode text; reviewed jsonb; refs jsonb;",
        ),
        (
            "        IF jsonb_array_length(refs) NOT BETWEEN 1 AND 2 OR NOT EXISTS(\n"
            "            SELECT 1 FROM gmi.automatic_research_plans e JOIN gmi.uniform_research_policies p",
            "        SELECT p.policy#>>'{official_web,accounting_wait}' INTO mode\n"
            "            FROM gmi.automatic_research_plans e JOIN gmi.uniform_research_policies p",
        ),
        (
            "                AND p.policy#>>'{official_web,event_model_funding}'='full-source-reservation-v1')",
            "                AND p.policy#>>'{official_web,event_model_funding}'='full-source-reservation-v1';\n"
            f"        IF jsonb_array_length(refs) NOT BETWEEN 1 AND 2 OR COALESCE(mode,'') NOT IN ({V1},{V2})",
        ),
        (
            "ends:=least(stamp+interval '1800 seconds',(finished->>'deadline_at')::timestamptz);",
            f"ends:=least(stamp+{_window('mode')},(finished->>'deadline_at')::timestamptz,\n"
            "            job.execution_deadline-make_interval(secs=>remaining));",
        ),
        (
            f"scope:=jsonb_build_object('version',{REVIEWED1},",
            f"scope:=jsonb_build_object('version',CASE mode WHEN {V2} THEN {REVIEWED2} ELSE {REVIEWED1} END,",
        ),
    ),
}


def version_wait(signature: str, previous: str) -> str:
    for old, new in TRANSFORMS[signature]:
        previous = replace_once(previous, old, new)
    return previous

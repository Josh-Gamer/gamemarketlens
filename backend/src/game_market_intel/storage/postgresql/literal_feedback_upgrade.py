"""SC114. One new ballot for the original Steam passage, preserving its rejection."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import literal_feedback as study
from game_market_intel.storage.postgresql import qualified_feedback_catalog as prior
from game_market_intel.storage.postgresql import reviewed_reading_schema
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.cohort_study_upgrade import original
from game_market_intel.storage.postgresql.factorio_synthesis_upgrade import (
    extend_checks,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import (
    CLAIM,
    CONTROL,
    RECEIPT,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v114-literal-feedback"
NODE = study.FINAL.node
PINS = ",".join(f"({n},'{q}','{s}','{d}')" for n, (q, s, d) in study.RECEIPTS.items())


def control_definition(source: str) -> str:
    # Share the existing single-ballot checks, keeping separate roots and ordinals.
    prior_pins = PINS.rsplit(",(191,", 1)[0]
    branch = f"""IF literal_trial AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}:[a-f0-9]{{64}}$' THEN RAISE EXCEPTION 'Invalid literal comparison manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    ELSIF qualified AND p_action='open' THEN"""
    values = f"""(193,p_owner,'{NODE.operation}'::uuid,'candidate','final_review','zh-TW',
                    {NODE.output_cap},{NODE.reserve},roots[2],stamp,stamp+interval '3 hours')"""
    insert = """INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES """
    for old, new in (
        (
            "qualified boolean := p_action IN",
            "literal_trial boolean := p_action IN ('open_literal_feedback','read_literal_feedback','stop_literal_feedback');\n    qualified boolean := literal_trial OR p_action IN",
        ),
        (
            "first_case := CASE WHEN qualified",
            "first_case := CASE WHEN literal_trial THEN 193 WHEN qualified",
        ),
        (
            "last_case := CASE WHEN qualified",
            "last_case := CASE WHEN literal_trial THEN 193 WHEN qualified",
        ),
        ("IF qualified AND p_action='open' THEN", branch),
        (
            f"(VALUES {prior_pins}) h(n,q,s,d)\n                WHERE NOT EXISTS",
            f"(VALUES {PINS}) h(n,q,s,d)\n                WHERE (literal_trial OR h.n<>191) AND NOT EXISTS",
        ),
        (
            insert + "(191,p_owner,",
            f"IF literal_trial THEN\n                {insert}{values};\n            ELSE\n                {insert}(191,p_owner,",
        ),
        (
            "stamp+interval '3 hours');\n        ELSIF comparison THEN",
            "stamp+interval '3 hours');\n            END IF;\n        ELSIF comparison THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def claim_definition(source: str) -> str:
    # Only the four exact, paid, closed predecessors can be read for replay.
    historical = f"""(r.owner_id=p_owner AND r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL
        AND r.released_at IS NULL AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.verdict='usable'
        AND EXISTS (SELECT FROM (VALUES {PINS}) h(n,q,s,d) WHERE h.n=r.ordinal AND h.q=r.request_hash
                    AND h.s=r.receipt#>>'{{observation,response_sha256}}' AND h.d=r.parsed_sha256)
        AND EXISTS ({original(study.SAMPLE)}) AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=193)
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=193
                       AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    anchor = (
        "(r.ordinal IN (191) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline)"
    )
    for old, new in (
        (
            "ELSIF r.ordinal IN (114,122,148,149,150,154,191) THEN",
            "ELSIF r.ordinal IN (114,122,148,149,150,154,191,193) THEN",
        ),
        (
            anchor,
            f"{historical} OR (r.ordinal IN (191,193) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline)",
        ),
        ("185,186,191) AND p_hash", "185,186,191,193) AND p_hash"),
        ("185,186,191))) AND", "185,186,191,193))) AND"),
        (
            "(ordinal=191)=(r.ordinal=191)",
            "(ordinal=191)=(r.ordinal=191) AND (ordinal=193)=(r.ordinal=193)",
        ),
        ("CASE WHEN r.ordinal IN (191) THEN", "CASE WHEN r.ordinal IN (191,193) THEN"),
    ):
        source = replace_once(source, old, new)
    return source


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or risk reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        control_definition(body(c, CONTROL)),
        claim_definition(body(c, CLAIM)),
        replace_once(
            body(c, RECEIPT),
            "185,186,191) AND r.ordinal NOT",
            "185,186,191,193) AND r.ordinal NOT",
        ),
        replace_once(
            body(c, reviewed_reading_schema.SIGNATURE),
            "s.language=e.language AND s.ordinal=191",
            "s.language=e.language AND s.ordinal IN (191,193)",
        ),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    extend_checks(
        c,
        "paired_followup_cases",
        "ordinal=193",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": "next_ordinal IS NULL",
            "paired_followup_cases_check1": f"operation_id='{NODE.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM 'zh-TW' AND output_cap={NODE.output_cap} AND due_units={NODE.reserve}",
            "paired_followup_reading_claims": "reading_claims IS NULL",
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

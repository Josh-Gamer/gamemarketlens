"""SC113. One complete Traditional Chinese comment bound to three settled votes."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as factorio,
)
from game_market_intel.research_reports.quality_pair import qualified_feedback as study
from game_market_intel.storage.postgresql import factorio_comparison_catalog as prior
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
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v113-qualified-feedback"
CASES = "191"


def control_definition(source: str) -> str:
    pins = ",".join(
        f"({n},'{q}','{s}','{d}')" for n, (q, s, d) in study.RECEIPTS.items()
    )
    values = ",".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'candidate','final_review','{n.language}',"
        f"{n.output_cap},{n.reserve},roots[2],stamp,stamp+interval '3 hours')"
        for n in study.NODES
    )
    anchor = "IF comparison THEN\n            IF EXISTS"
    branch = f"""IF qualified THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'Earlier study has not closed'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({original(study.SAMPLE)}) AND NOT EXISTS (SELECT FROM (VALUES {pins}) h(n,q,s,d)
                WHERE NOT EXISTS (SELECT FROM gmi.paired_followup_cases c WHERE c.owner_id=p_owner AND c.ordinal=h.n
                    AND c.stopped_at IS NOT NULL AND c.settled_at IS NOT NULL AND c.actual_units IS NOT NULL
                    AND c.released_at IS NULL AND c.response_id IS NOT NULL AND c.verdict='usable'
                    AND c.request_hash=h.q AND c.receipt#>>'{{observation,response_sha256}}'=h.s AND c.parsed_sha256=h.d))
                INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Earlier report or receipt differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES {values};
        ELSIF comparison THEN
            IF EXISTS"""
    for old, new in (
        (
            "comparison boolean :=",
            "qualified boolean := p_action IN ('open_qualified_feedback','read_qualified_feedback','stop_qualified_feedback');\n    comparison boolean :=",
        ),
        (
            "first_case := CASE WHEN comparison",
            "first_case := CASE WHEN qualified THEN 191 WHEN comparison",
        ),
        (
            "last_case := CASE WHEN comparison",
            "last_case := CASE WHEN qualified THEN 191 WHEN comparison",
        ),
        (
            "OR remaining_editions OR farm_repair OR synthesis OR comparison THEN\n",
            "OR remaining_editions OR farm_repair OR synthesis OR comparison OR qualified THEN\n",
        ),
        (
            "CASE WHEN comparison THEN roots[ordinal-183]",
            "CASE WHEN qualified THEN roots[2] WHEN comparison THEN roots[ordinal-183]",
        ),
        (
            "IF comparison AND p_action='open' THEN",
            f"""IF qualified AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}:[a-f0-9]{{64}}$' THEN RAISE EXCEPTION 'Invalid complete comment manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF comparison AND p_action='open' THEN""",
        ),
        (anchor, branch),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR remaining_editions OR farm_repair OR synthesis OR comparison)",
        "OR remaining_editions OR farm_repair OR synthesis OR comparison OR qualified)",
        2,
    )


def claim_definition(source: str) -> str:
    # Closed predecessor receipts remain read-only while the successor may be prepared or run.
    pins = ",".join(
        f"({n},'{q}','{obs}','{parsed}')"
        for n, (q, obs, parsed) in study.RECEIPTS.items()
    )
    historical = f"""(r.owner_id=p_owner AND r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL
        AND r.released_at IS NULL AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.verdict='usable'
        AND EXISTS (SELECT FROM (VALUES {pins}) h(n,q,s,d) WHERE h.n=r.ordinal AND h.q=r.request_hash
                    AND h.s=r.receipt#>>'{{observation,response_sha256}}' AND h.d=r.parsed_sha256)
        AND EXISTS ({original(study.SAMPLE)}) AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal IN ({CASES}))
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({CASES})
                       AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    for old, new in (
        (
            "ELSIF r.ordinal IN (114,122,148,149,150,154) THEN",
            f"ELSIF r.ordinal IN (114,122,148,149,150,154,{CASES}) THEN",
        ),
        (
            "(r.ordinal IN (110,168,171) AND",
            f"{historical} OR (r.ordinal IN ({CASES}) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline) OR (r.ordinal IN (110,168,171) AND",
        ),
        (
            "150,154,157,163,171,176,177,178,185,186) AND p_hash",
            f"150,154,157,163,171,176,177,178,185,186,{CASES}) AND p_hash",
        ),
        (
            "150,154,157,163,171,176,177,178,185,186))) AND",
            f"150,154,157,163,171,176,177,178,185,186,{CASES}))) AND",
        ),
        (
            "(ordinal>=185)=(r.ordinal>=185)",
            "(ordinal>=185)=(r.ordinal>=185) AND (ordinal=191)=(r.ordinal=191)",
        ),
        (
            "CASE WHEN r.ordinal IN (185,186) THEN",
            f"CASE WHEN r.ordinal IN ({CASES}) THEN {study.FINAL.node.reserve} WHEN r.ordinal IN (185,186) THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def read_definition(source: str) -> str:
    anchor = f"s.ordinal=72 AND e.original_sha256<>'{factorio.SAMPLE.original}' AND s.stopped_at IS NOT NULL"
    return replace_once(
        source,
        anchor,
        f"""s.ordinal=72 AND e.original_sha256 NOT IN ('{factorio.SAMPLE.original}','{study.SAMPLE.original}') AND s.stopped_at IS NOT NULL)
                    OR (e.report_id='{study.REPORT}' AND e.original_sha256='{study.SAMPLE.original}'
                        AND e.language='zh-TW' AND s.language=e.language AND s.ordinal=191
                        AND s.released_at IS NULL AND s.response_id IS NOT NULL AND s.stopped_at IS NOT NULL
                        AND s.parsed_sha256=convert_from(e.content,'UTF8')::jsonb->>'review_sha256'""",
    )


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
            "150,154,157,159,162,163,165,168,171,176,177,178,185,186) AND r.ordinal NOT",
            f"150,154,157,159,162,163,165,168,171,176,177,178,185,186,{CASES}) AND r.ordinal NOT",
        ),
        read_definition(body(c, reviewed_reading_schema.SIGNATURE)),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM '{n.language}' AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in study.NODES
    )
    extend_checks(
        c,
        "paired_followup_cases",
        f"ordinal IN ({CASES})",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": "next_ordinal IS NULL",
            "paired_followup_cases_check1": fixed,
            "paired_followup_reading_claims": "reading_claims IS NULL",
        },
    )
    payload = "convert_from(content,'UTF8')::jsonb"
    extend_checks(
        c,
        "reviewed_report_editions",
        f"report_id='{study.REPORT}'",
        {
            "reviewed_report_editions_report_id_check": f"original_sha256='{study.SAMPLE.original}'",
            "reviewed_report_editions_original_sha256_check": f"original_sha256='{study.SAMPLE.original}'",
            "reviewed_report_editions_content_check": "octet_length(content) BETWEEN 1 AND 65536",
            "pinned_edition_digests": f"""sha256=encode(sha256(content),'hex') AND {payload}->>'language'=language
            AND {payload}->>'original_sha256'=original_sha256 AND {payload}->>'version'='reviewed-reading-v1'
            AND {payload}->>'review_sha256' ~ '^[a-f0-9]{{64}}$' AND {payload}->>'edition_sha256' ~ '^[a-f0-9]{{64}}$'
            AND jsonb_array_length({payload}->'paragraphs')=21 AND language='zh-TW'""",
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

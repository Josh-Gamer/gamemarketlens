"""SC112. Two successor finals tied to their closed Factorio language ballots."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import factorio_comparison as study
from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as first,
)
from game_market_intel.storage.postgresql import factorio_synthesis_catalog as prior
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

CONTRACT = "gml-security-v112-factorio-comparison"
CASES = "185,186"


def control_definition(source: str) -> str:
    pins = ",".join(
        f"({n},'{q}','{s}','{d}')"
        for n, (q, s, d) in {**first.RECEIPTS, **study.RECEIPTS}.items()
    )
    values = ",".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'candidate','final_review','{n.language}',"
        f"{n.output_cap},{n.reserve},roots[{n.ordinal - 183}],stamp,stamp+interval '3 hours')"
        for n in study.NODES
    )
    anchor = "IF synthesis THEN\n            IF EXISTS"
    branch = f"""IF comparison THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped'))
            THEN RAISE EXCEPTION 'Earlier study has not closed'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({original(first.SAMPLE)}) AND NOT EXISTS (SELECT FROM (VALUES {pins}) h(n,q,s,d)
                WHERE NOT EXISTS (SELECT FROM gmi.paired_followup_cases c WHERE c.owner_id=p_owner AND c.ordinal=h.n
                    AND c.stopped_at IS NOT NULL AND c.settled_at IS NOT NULL AND c.actual_units IS NOT NULL
                    AND c.released_at IS NULL AND c.response_id IS NOT NULL AND c.verdict='usable'
                    AND c.request_hash=h.q AND c.receipt#>>'{{observation,response_sha256}}'=h.s AND c.parsed_sha256=h.d))
                INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Earlier report or receipt differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline) VALUES {values};
        ELSIF synthesis THEN
            IF EXISTS"""
    for old, new in (
        (
            "synthesis boolean :=",
            "comparison boolean := p_action IN ('open_factorio_comparison','read_factorio_comparison','stop_factorio_comparison');\n    synthesis boolean :=",
        ),
        (
            "first_case := CASE WHEN synthesis",
            "first_case := CASE WHEN comparison THEN 185 WHEN synthesis",
        ),
        (
            "last_case := CASE WHEN synthesis",
            "last_case := CASE WHEN comparison THEN 186 WHEN synthesis",
        ),
        (
            "OR save_feedback OR remaining_editions OR farm_repair OR synthesis THEN\n",
            "OR save_feedback OR remaining_editions OR farm_repair OR synthesis OR comparison THEN\n",
        ),
        (
            "CASE WHEN synthesis THEN roots[ordinal-174]",
            "CASE WHEN comparison THEN roots[ordinal-183] WHEN synthesis THEN roots[ordinal-174]",
        ),
        (
            "IF synthesis AND p_action='open' THEN",
            f"""IF comparison AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}(:[a-f0-9]{{64}}){{2}}$' THEN RAISE EXCEPTION 'Invalid Factorio review manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
        IF (SELECT count(DISTINCT h) FROM unnest(roots[2:3]) h)<>2 THEN RAISE EXCEPTION 'Repeated language ballot'; END IF;
    END IF;
    IF synthesis AND p_action='open' THEN""",
        ),
        (anchor, branch),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR save_feedback OR remaining_editions OR farm_repair OR synthesis)",
        "OR save_feedback OR remaining_editions OR farm_repair OR synthesis OR comparison)",
        2,
    )


def claim_definition(source: str) -> str:
    # Closed predecessor receipts remain read-only while the successor may be prepared or run.
    pins = ",".join(
        f"({n},'{q}','{obs}','{parsed}')"
        for n, (q, obs, parsed) in {162: first.RECEIPTS[162], **study.RECEIPTS}.items()
    )
    historical = f"""(r.owner_id=p_owner AND r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL
        AND r.released_at IS NULL AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.verdict='usable'
        AND EXISTS (SELECT FROM (VALUES {pins}) h(n,q,s,d) WHERE h.n=r.ordinal AND h.q=r.request_hash
                    AND h.s=r.receipt#>>'{{observation,response_sha256}}' AND h.d=r.parsed_sha256)
        AND EXISTS ({original(first.SAMPLE)}) AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal IN ({CASES}))
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({CASES})
                       AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    for old, new in (
        (
            "r.ordinal IN (111,112,113,119,120,121,176,177,178) THEN",
            f"r.ordinal IN (111,112,113,119,120,121,176,177,178,{CASES}) THEN",
        ),
        (
            "(r.ordinal IN (110,168,171) AND",
            f"{historical} OR (r.ordinal IN ({CASES}) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline) OR (r.ordinal IN (110,168,171) AND",
        ),
        (
            "150,154,157,163,171,176,177,178) AND p_hash",
            f"150,154,157,163,171,176,177,178,{CASES}) AND p_hash",
        ),
        (
            "150,154,157,163,171,176,177,178))) AND",
            f"150,154,157,163,171,176,177,178,{CASES}))) AND",
        ),
        (
            "(ordinal>=176)=(r.ordinal>=176)",
            "(ordinal>=176)=(r.ordinal>=176) AND (ordinal>=185)=(r.ordinal>=185)",
        ),
        (
            "CASE WHEN r.ordinal IN (176,177,178) THEN",
            f"CASE WHEN r.ordinal IN ({CASES}) THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal IN (176,177,178) THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def read_definition(source: str) -> str:
    parents = ",".join(
        f"({n},{f.previous},'{f.request}','{f.observation}','{f.parsed}')"
        for n, f in study.FINALS.items()
    )
    return replace_once(
        source,
        "AND s.ordinal IN (176,177,178)",
        f"""AND (s.ordinal IN (176,177,178) OR EXISTS (
            SELECT FROM (VALUES {parents}) h(n,prev,q,obs,d)
            JOIN gmi.paired_followup_cases old ON old.ordinal=h.prev
            WHERE h.n=s.ordinal AND old.owner_id=p_owner AND old.language=e.language AND old.stopped_at IS NOT NULL
                AND old.settled_at IS NOT NULL AND old.released_at IS NULL AND old.actual_units IS NOT NULL
                AND old.response_id IS NOT NULL AND old.verdict='usable' AND old.request_hash=h.q AND old.parsed_sha256=h.d
                AND old.receipt#>>'{{observation,response_sha256}}'=h.obs))""",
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
            "150,154,157,159,162,163,165,168,171,176,177,178) AND r.ordinal NOT",
            f"150,154,157,159,162,163,165,168,171,176,177,178,{CASES}) AND r.ordinal NOT",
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
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

"""SC111. Three finals for one original and maintenance-only edition storage."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    factorio_synthesis_finals as study,
)
from game_market_intel.storage.postgresql import reviewed_reading_schema
from game_market_intel.storage.postgresql import valley_passage_repair_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.cohort_study_upgrade import original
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

CONTRACT = "gml-security-v111-factorio-synthesis"
CASES = "176,177,178"


def control_definition(source: str) -> str:
    pins = ",".join(
        f"({n},'{q}','{s}','{d}')" for n, (q, s, d) in study.RECEIPTS.items()
    )
    values = ",".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'candidate','final_review','{n.language}',"
        f"{n.output_cap},{n.reserve},roots[{n.ordinal - 174}],stamp,stamp+interval '3 hours')"
        for n in study.NODES
    )
    anchor = "IF farm_repair THEN\n            IF EXISTS"
    branch = f"""IF synthesis THEN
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
        ELSIF farm_repair THEN
            IF EXISTS"""
    for old, new in (
        (
            "farm_repair boolean :=",
            "synthesis boolean := p_action IN ('open_factorio_synthesis','read_factorio_synthesis','stop_factorio_synthesis');\n    farm_repair boolean :=",
        ),
        (
            "first_case := CASE WHEN farm_repair",
            "first_case := CASE WHEN synthesis THEN 176 WHEN farm_repair",
        ),
        (
            "last_case := CASE WHEN farm_repair",
            "last_case := CASE WHEN synthesis THEN 178 WHEN farm_repair",
        ),
        (
            "OR save_feedback OR remaining_editions OR farm_repair THEN\n",
            "OR save_feedback OR remaining_editions OR farm_repair OR synthesis THEN\n",
        ),
        (
            "CASE WHEN farm_repair THEN roots[2]",
            "CASE WHEN synthesis THEN roots[ordinal-174] WHEN farm_repair THEN roots[2]",
        ),
        (
            "IF farm_repair AND p_action='open' THEN",
            f"""IF synthesis AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}(:[a-f0-9]{{64}}){{3}}$' THEN RAISE EXCEPTION 'Invalid Factorio review manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
        IF (SELECT count(DISTINCT h) FROM unnest(roots[2:4]) h)<>3 THEN RAISE EXCEPTION 'Repeated language ballot'; END IF;
    END IF;
    IF farm_repair AND p_action='open' THEN""",
        ),
        (anchor, branch),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR save_feedback OR remaining_editions OR farm_repair)",
        "OR save_feedback OR remaining_editions OR farm_repair OR synthesis)",
        2,
    )


def claim_definition(source: str) -> str:
    # Let the original owner reconstruct the predecessor for a digest-only preview.
    # Once opened, the time limit applies to replay as well as to each paid operation.
    historical = f"""(r.ordinal=162 AND r.owner_id=p_owner AND r.stopped_at IS NOT NULL AND r.verdict='usable'
        AND r.request_hash='{study.RECEIPTS[162][0]}' AND r.parsed_sha256='{study.RECEIPTS[162][2]}'
        AND r.receipt#>>'{{observation,response_sha256}}'='{study.RECEIPTS[162][1]}'
        AND EXISTS ({original(study.SAMPLE)}) AND (
            NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal IN ({CASES}))
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({CASES})
                       AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    for old, new in (
        (
            "r.ordinal IN (111,112,113,119,120,121) THEN",
            f"r.ordinal IN (111,112,113,119,120,121,{CASES}) THEN",
        ),
        (
            "(r.ordinal IN (110,168,171) AND",
            f"{historical} OR (r.ordinal IN ({CASES}) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline) OR (r.ordinal IN (110,168,171) AND",
        ),
        ("150,154,157,163,171) AND p_hash", f"150,154,157,163,171,{CASES}) AND p_hash"),
        ("150,154,157,163,171))) AND", f"150,154,157,163,171,{CASES}))) AND"),
        (
            "(ordinal=171)=(r.ordinal=171)",
            "(ordinal=171)=(r.ordinal=171) AND (ordinal>=176)=(r.ordinal>=176)",
        ),
        (
            "CASE WHEN r.ordinal=171 THEN",
            f"CASE WHEN r.ordinal IN ({CASES}) THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal=171 THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def read_definition(source: str) -> str:
    return replace_once(
        source,
        "s.ordinal=72 AND s.verdict='usable'\n                    AND s.settled_at IS NOT NULL AND s.stopped_at IS NOT NULL",
        f"""s.verdict='usable' AND s.settled_at IS NOT NULL AND s.actual_units IS NOT NULL
                    AND ((s.ordinal=72 AND e.original_sha256<>'{study.SAMPLE.original}' AND s.stopped_at IS NOT NULL)
                    OR (e.original_sha256='{study.SAMPLE.original}' AND s.ordinal IN ({CASES})
                        AND s.language=e.language AND s.released_at IS NULL AND s.response_id IS NOT NULL
                        AND s.parsed_sha256=convert_from(e.content,'UTF8')::jsonb->>'review_sha256'))""",
    )


def extend_checks(
    connection: Connection, table: str, selector: str, new_checks: dict[str, str]
) -> None:
    sql = connection.exec_driver_sql
    checks = dict(
        sql(
            f"SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.{table}'::regclass AND contype='c'"
        )
        .tuples()
        .all()
    )
    for name, expr in new_checks.items():
        if name == "pinned_edition_digests":
            (name,) = [
                key
                for key, check in checks.items()
                if all(
                    digest in check
                    for digest in reviewed_reading_schema.BODY_SHA256.values()
                )
            ]
        sql(
            f"ALTER TABLE gmi.{table} DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK (CASE WHEN {selector} THEN ({expr}) IS TRUE ELSE ({checks[name]}) END)"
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
            "150,154,157,159,162,163,165,168,171) AND r.ordinal NOT",
            f"150,154,157,159,162,163,165,168,171,{CASES}) AND r.ordinal NOT",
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
            AND jsonb_array_length({payload}->'paragraphs')=33""",
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

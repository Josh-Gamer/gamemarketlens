"""Open one C-owned Simplified Chinese repair after both closed language finals."""
# Exact SQL anchors and closed receipt fingerprints.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    hollow_simplified_manifest as study,
)
from game_market_intel.storage.postgresql import (
    hollow_traditional_study_catalog as prior,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.hollow_knight_study_upgrade import REPORT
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

CONTRACT = "gml-security-v94-simplified-repair"


def control_definition(source: str) -> str:
    for old, new in (
        (
            "first_case smallint; last_case smallint;",
            "simplified boolean := p_action IN ('open_simplified','read_simplified','stop_simplified');\n    first_case smallint; last_case smallint;",
        ),
        (
            "first_case := CASE WHEN traditional THEN 68",
            "first_case := CASE WHEN simplified THEN 70 WHEN traditional THEN 68",
        ),
        (
            "last_case := CASE WHEN traditional THEN 68",
            "last_case := CASE WHEN simplified THEN 70 WHEN traditional THEN 68",
        ),
        (
            "OR repair OR traditional THEN",
            "OR repair OR traditional OR simplified THEN",
        ),
    ):
        source = replace_once(source, old, new)
    if source.count("OR repair OR traditional)") != 2:
        raise ValueError("Different control action guards.")
    source = source.replace(
        "OR repair OR traditional)", "OR repair OR traditional OR simplified)"
    )
    return replace_once(
        source,
        "IF traditional THEN\n            IF p_root",
        f"""IF simplified THEN
            IF p_root IS NULL OR p_root !~ '^[0-9a-f]{{64}}$' OR
                (gmi.paired_followup_control(p_owner,'read_traditional',NULL)->>'lineage') IS DISTINCT FROM '{study.PARENT}' OR
                NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=65 AND owner_id=p_owner
                   AND stopped_at IS NOT NULL AND settled_at IS NOT NULL AND actual_units IS NOT NULL
                   AND verdict='invalid' AND next_ordinal IS NULL AND request_hash='{study.REQUEST}'
                   AND receipt->'observation'->>'status'='completed'
                   AND receipt->'observation'->>'response_sha256'='{study.OBSERVATION}') OR
                NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=68 AND owner_id=p_owner
                   AND stopped_at IS NOT NULL AND settled_at IS NOT NULL AND actual_units IS NOT NULL
                   AND verdict='invalid' AND next_ordinal IS NULL AND parsed_sha256='{study.TRADITIONAL_PARSED}') OR
                EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                   (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'Different closed language reviews'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({REPORT}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Hollow Knight original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            VALUES (70,p_owner,'{study.NODE.operation}','candidate','final_review','zh-CN',
                {study.NODE.output_cap},{study.NODE.reserve},p_root,stamp,stamp+interval '3 hours');
        ELSIF traditional THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    for alias, count in (("p.", 6), ("", 1)):
        existing = f"({alias}ordinal=68)=(r.ordinal=68)"
        if source.count(existing) != count:
            raise ValueError("Different case accounting partition.")
        source = source.replace(
            existing, f"({existing} AND ({alias}ordinal=70)=(r.ordinal=70))"
        )
    for old, new in (
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70)",
        ),
        (
            "r.ordinal NOT IN (34,38,49,60,64,68)",
            "r.ordinal NOT IN (34,38,49,60,64,68,70)",
        ),
        (
            "CASE WHEN r.ordinal=68 THEN",
            f"CASE WHEN r.ordinal=70 THEN {study.NODE.reserve} WHEN r.ordinal=68 THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS(SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR "
            "(reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("Study has an open window or reservation.")
    last = "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33,34,35,36,37,43,45,46,47,48,54,56,57,58,59,60,61,62,64,65,66,68)"
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        replace_once(body(connection, RECEIPT), last, last[:-1] + ",70)"),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks = sql(
        "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint "
        "WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
    ).all()
    (bounds,) = [
        (n, e)
        for n, e in checks
        if "ordinal <= 66" in e and "next_ordinal" not in e and "due_units" not in e
    ]
    (price,) = [(n, e) for n, e in checks if "due_units" in e and "output_cap" in e]
    for (name, expr), extra in (
        (bounds, "ordinal=70"),
        (
            price,
            f"ordinal=70 AND arm='candidate' AND purpose='final_review' AND language='zh-CN' AND output_cap={study.NODE.output_cap} AND due_units={study.NODE.reserve}",
        ),
    ):
        ident = connection.dialect.identifier_preparer.quote(name)
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {ident}, ADD CONSTRAINT {ident} CHECK (({expr}) OR ({extra}))"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

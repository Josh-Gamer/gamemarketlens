"""Admit two independent item decisions for the closed Stardew reader study."""

# SQL literals preserve the exact admitted predecessor definition.
# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import reader_row_manifest as study
from game_market_intel.research_reports.quality_pair.graph import OUTPUT
from game_market_intel.storage.postgresql import reader_study_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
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

CONTRACT = "gml-security-v85-reader-item-study"


def control_definition(source: str) -> str:
    cases = [
        [
            n.ordinal,
            str(n.operation),
            n.arm,
            n.role,
            n.language,
            OUTPUT[n.role],
            n.reserve,
        ]
        for n in study.NODES
    ]
    for old, new in (
        (
            "first_case smallint; last_case smallint;",
            "row_study boolean := p_action IN ('open_rows','read_rows','stop_rows');\n    first_case smallint; last_case smallint;",
        ),
        (
            "CASE WHEN reader_study THEN 19",
            "CASE WHEN row_study THEN 22 WHEN reader_study THEN 19",
        ),
        (
            "CASE WHEN reader_study THEN 21",
            "CASE WHEN row_study THEN 23 WHEN reader_study THEN 21",
        ),
        (
            "IF second_batch OR saved_study OR reader_study THEN",
            "IF second_batch OR saved_study OR reader_study OR row_study THEN",
        ),
        (
            "NOT (second_batch OR saved_study OR reader_study)",
            "NOT (second_batch OR saved_study OR reader_study OR row_study)",
        ),
        (
            "OR ((second_batch OR saved_study OR reader_study) AND",
            "OR ((second_batch OR saved_study OR reader_study OR row_study) AND",
        ),
    ):
        source = replace_once(source, old, new)
    return replace_once(
        source,
        "IF reader_study THEN\n            IF p_root",
        f"""IF row_study THEN
            IF p_root IS DISTINCT FROM '{study.REQUESTS[0]}' OR
                (gmi.paired_followup_control(p_owner,'read_reader',NULL)->>'lineage') IS DISTINCT FROM '{study.PARENT}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 19 AND 21
                 AND stopped_at IS NOT NULL AND settled_at IS NOT NULL AND actual_units IS NOT NULL)<>3
            THEN RAISE EXCEPTION 'Reader item predecessor differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,v->>2,v->>3,v->>4,
                (v->>5)::integer,(v->>6)::bigint,p_root,stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELSIF reader_study THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    requests = ",".join("'" + value + "'" for value in study.REQUESTS)
    # Earlier reader receipts stay visible as authenticated predecessors. Only
    # the monetary allowance is separately bounded to these two operations.
    for old, new in (
        (
            "(ordinal>18)=(r.ordinal>18)",
            "((ordinal>18)=(r.ordinal>18) AND (ordinal>21)=(r.ordinal>21))",
        ),
        (
            "CASE WHEN r.ordinal>18 THEN",
            f"CASE WHEN r.ordinal>21 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>18 THEN",
        ),
        (
            "IF r.ordinal>=19 AND p_hash IS NOT NULL AND",
            f"""IF r.ordinal>=22 AND p_hash IS NOT NULL AND
        (p_hash IS DISTINCT FROM (ARRAY[{requests}])[r.ordinal-21] OR
         (SELECT count(*) FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner
          AND p.ordinal BETWEEN 19 AND r.ordinal-1 AND p.settled_at IS NOT NULL AND p.actual_units IS NOT NULL
          AND p.verdict IN ('usable','invalid') AND p.next_ordinal IS NULL)<>r.ordinal-19)
    THEN RAISE EXCEPTION 'Reader item input or settlement differs'; END IF;
    IF r.ordinal BETWEEN 19 AND 21 AND p_hash IS NOT NULL AND""",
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
    receipt = replace_once(
        body(connection, RECEIPT),
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21)",
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23)",
    )
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        receipt,
    ]
    for sig in (*PASSWORD_HELPERS, "security_contract_version()"):
        definitions.append(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks = sql(
        "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint "
        "WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
    ).all()
    (bounds,) = [
        (n, e) for n, e in checks if "ordinal <= 21" in e and "next_ordinal" not in e
    ]
    name = connection.dialect.identifier_preparer.quote(bounds[0])
    expr = replace_once(bounds[1], "ordinal <= 21", "ordinal <= 23")
    sql(
        f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK ({expr})"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

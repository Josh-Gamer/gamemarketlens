"""Admit three independent final reviews of the closed Stardew reader study."""

# SQL literals preserve the exact admitted predecessor definition.
# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import reader_manifest as study
from game_market_intel.research_reports.quality_pair.graph import OUTPUT
from game_market_intel.storage.postgresql import saved_study_catalog as prior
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

CONTRACT = "gml-security-v84-reader-final-study"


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
            "reader_study boolean := p_action IN ('open_reader','read_reader','stop_reader');\n    first_case smallint; last_case smallint;",
        ),
        (
            "CASE WHEN saved_study THEN 11",
            "CASE WHEN reader_study THEN 19 WHEN saved_study THEN 11",
        ),
        (
            "CASE WHEN saved_study THEN 18",
            "CASE WHEN reader_study THEN 21 WHEN saved_study THEN 18",
        ),
        (
            "IF second_batch OR saved_study THEN",
            "IF second_batch OR saved_study OR reader_study THEN",
        ),
        (
            "NOT (second_batch OR saved_study)",
            "NOT (second_batch OR saved_study OR reader_study)",
        ),
        (
            "OR ((second_batch OR saved_study) AND",
            "OR ((second_batch OR saved_study OR reader_study) AND",
        ),
    ):
        source = replace_once(source, old, new)
    return replace_once(
        source,
        "IF saved_study THEN\n            IF p_root",
        f"""IF reader_study THEN
            IF p_root IS DISTINCT FROM '{study.REQUESTS[0]}' OR
                (gmi.paired_followup_control(p_owner,'read_saved',NULL)->>'lineage') IS DISTINCT FROM '{study.PARENT}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 11 AND 18
                 AND stopped_at IS NOT NULL AND (reserved_at IS NULL OR released_at IS NOT NULL OR settled_at IS NOT NULL))<>8
            THEN RAISE EXCEPTION 'Reader study predecessor differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,v->>2,v->>3,v->>4,
                (v->>5)::integer,(v->>6)::bigint,p_root,stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELSIF saved_study THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    for alias, count in (("p.", 6), ("", 1)):
        condition = f"({alias}ordinal>10)=(r.ordinal>10)"
        if source.count(condition) != count:
            raise ValueError("Unexpected accounting group partition.")
        source = source.replace(
            condition, f"({condition} AND ({alias}ordinal>18)=(r.ordinal>18))"
        )
    requests = ",".join(f"'{digest}'" for digest in study.REQUESTS)
    for old, new in (
        ("r.ordinal IN (1,9,11)", "r.ordinal IN (1,9,11,19)"),
        ("r.ordinal NOT IN (1,9,11)", "r.ordinal<19 AND r.ordinal NOT IN (1,9,11)"),
        (
            "CASE WHEN r.ordinal>10 THEN",
            f"CASE WHEN r.ordinal>18 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>10 THEN",
        ),
        (
            "IF r.ordinal>=11 THEN",
            f"""IF r.ordinal>=19 AND p_hash IS NOT NULL AND
        (p_hash IS DISTINCT FROM (ARRAY[{requests}])[r.ordinal-18] OR
         (SELECT count(*) FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner
          AND p.ordinal BETWEEN 19 AND r.ordinal-1 AND p.settled_at IS NOT NULL AND p.actual_units IS NOT NULL
          AND p.verdict IN ('usable','invalid') AND p.next_ordinal IS NULL)<>r.ordinal-19)
    THEN RAISE EXCEPTION 'Reader final input or settlement differs'; END IF;
    IF r.ordinal>=11 THEN""",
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
        "r.ordinal NOT IN (2,8,10,13,15,18)",
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21)",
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
        (n, e) for n, e in checks if "ordinal <= 18" in e and "next_ordinal" not in e
    ]
    name = connection.dialect.identifier_preparer.quote(bounds[0])
    expr = replace_once(bounds[1], "ordinal <= 18", "ordinal <= 21")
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

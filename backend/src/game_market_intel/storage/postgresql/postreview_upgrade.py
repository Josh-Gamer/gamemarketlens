"""SC82. Append one two-operation manifest for C after its closed study."""

# SQL literals preserve the admitted predecessor definition and its catalog digest.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import event_reservation_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v82-post-review-study"
FIRST = "06f789dd113f4a04f14135c2cd97ff9ab049175161e38dde49e2a667f929535d"
PARENT = "e191005fb6212d0a5c8c36d79a638d4bc8dbff438322271e05340d2b7d7f2846"
CONTROL = "paired_followup_control(uuid,text,text)"
CLAIM = "paired_followup_claim(uuid,uuid,text,text,uuid)"
RECEIPT = "paired_followup_receipt(uuid,uuid,jsonb,jsonb,text,text,smallint)"


def policy_binding(source: str, postreview: str) -> str:
    legacy = "p.revision=38 AND p.sha256='546661cc5f5332e81ba24ea0e4b4399eb8f3340b94c057a05302ff32cbb2bc65'"
    current = "p.revision=39 AND p.sha256='1ec7ad61e27b5b8ef351950196580a65f24ed560683b025ff3c9981ae4910161'"
    return replace_once(
        source,
        legacy,
        f"((NOT ({postreview}) AND {legacy}) OR (({postreview}) AND {current}))",
    )


def control_definition(source: str) -> str:
    source = policy_binding(source, "second_batch")
    result = replace_once(
        source,
        "due bigint;\nBEGIN",
        """due bigint;
    second_batch boolean := p_action IN ('open_postreview','stop_postreview','read_postreview');
BEGIN
    IF second_batch THEN
        p_action := split_part(p_action,'_',1);
    END IF;""",
    )
    start = "IF p_action='open' AND NOT EXISTS(SELECT 1 FROM gmi.paired_followup_cases) THEN"
    result = replace_once(
        result,
        start,
        """IF p_action='open' AND NOT EXISTS(
        SELECT FROM gmi.paired_followup_cases WHERE (ordinal>8)=second_batch
    ) THEN""",
    )
    insert = "        INSERT INTO gmi.paired_followup_cases("
    result = replace_once(
        result,
        insert,
        f"""        IF second_batch THEN
            IF p_root IS DISTINCT FROM '{FIRST}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner
                    AND ordinal<=8 AND stopped_at IS NOT NULL)<>8 OR
                EXISTS(SELECT FROM gmi.paired_followup_cases WHERE ordinal<=8 AND
                    reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL) OR
                (gmi.paired_followup_control(p_owner,'read',NULL)->>'lineage') IS DISTINCT FROM '{PARENT}'
            THEN RAISE EXCEPTION 'Closed study input differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            VALUES (9,p_owner,'d5bbefae-ee82-5a70-9b74-64c4aebada78','candidate','content_revision',
                    NULL,22528,247396000,p_root,stamp,stamp+interval '3 hours'),
                   (10,p_owner,'0b6a24ee-b0c9-5420-b8d2-0ffc02f59caf','candidate','content_review',
                    NULL,8192,236644000,p_root,stamp,stamp+interval '3 hours');
        ELSE
"""
        + insert,
    )
    result = replace_once(
        result,
        "    ELSIF p_action='open' AND EXISTS",
        "        END IF;\n    ELSIF p_action='open' AND EXISTS",
    )
    for old, new in (
        (
            "WHERE owner_id<>p_owner OR edition_hash<>p_root OR stopped_at IS NOT NULL)",
            "WHERE (ordinal>8)=second_batch AND (owner_id<>p_owner OR edition_hash<>p_root OR stopped_at IS NOT NULL))",
        ),
        (
            "WHERE owner_id=p_owner AND stopped_at IS NULL;",
            "WHERE owner_id=p_owner AND (ordinal>8)=second_batch AND stopped_at IS NULL;",
        ),
        (
            "WHERE owner_id=p_owner AND reserved_at IS NOT NULL",
            "WHERE owner_id=p_owner AND (ordinal>8)=second_batch AND reserved_at IS NOT NULL",
        ),
        (
            "WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner)",
            "WHERE p.settled_at IS NOT NULL AND p.owner_id=p_owner AND (p.ordinal>8)=second_batch)",
        ),
        (
            "FROM gmi.paired_followup_cases WHERE owner_id=p_owner),'[]'",
            "FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND (ordinal>8)=second_batch),'[]'",
        ),
    ):
        result = replace_once(result, old, new)
    return result


def claim_definition(source: str) -> str:
    source = policy_binding(source, "r.ordinal>8")
    narrow = "p.ordinal<r.ordinal"
    if source.count(narrow) != 5:
        raise ValueError("Unexpected number of predecessor checks.")
    result = source.replace(narrow, narrow + " AND (p.ordinal>8)=(r.ordinal>8)")
    for old, new in (
        (
            "r.ordinal=1 AND p_hash<>r.edition_hash",
            "r.ordinal IN (1,9) AND p_hash<>r.edition_hash",
        ),
        (
            "(r.ordinal>1 AND (SELECT p.next_ordinal",
            "(r.ordinal NOT IN (1,9) AND (SELECT p.next_ordinal",
        ),
        (
            "p.ordinal>r.ordinal AND p.reserved_at",
            "p.ordinal>r.ordinal AND (p.ordinal>8)=(r.ordinal>8) AND p.reserved_at",
        ),
        (
            "WHERE reserved_at IS NOT NULL)+due>1959200000",
            "WHERE reserved_at IS NOT NULL AND (ordinal>8)=(r.ordinal>8))+due>(CASE WHEN r.ordinal>8 THEN 484040000 ELSE 1959200000 END)",
        ),
    ):
        result = replace_once(result, old, new)
    return result


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS(SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("Prior study still has an active window or reservation.")
    receipt = replace_once(
        body(connection, RECEIPT), "r.ordinal NOT IN (2,8)", "r.ordinal NOT IN (2,8,10)"
    )
    receipt = replace_once(
        receipt,
        "(r.ordinal=7 AND p_next=8)",
        "(r.ordinal=7 AND p_next=8) OR (r.ordinal=9 AND p_next=10)",
    )
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        receipt,
    ]
    for signature in (*PASSWORD_HELPERS, "security_contract_version()"):
        definitions.append(
            replace_once(body(connection, signature), prior.CONTRACT, CONTRACT)
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    # Find both exact constraints in the admitted predecessor; retain their names.
    checks = sql("""SELECT conname, pg_get_expr(conbin,conrelid) AS expression
        FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'""").all()
    (bounds,) = [
        (name, expr)
        for name, expr in checks
        if "ordinal <= 8" in expr and "next_ordinal" not in expr
    ]
    (transition,) = [
        (name, expr) for name, expr in checks if "next_ordinal IS NULL" in expr
    ]
    for name, expression in (
        (bounds[0], replace_once(bounds[1], "ordinal <= 8", "ordinal <= 10")),
        (
            transition[0],
            f"({transition[1]}) OR (ordinal=9 AND verdict='usable' AND next_ordinal=10)",
        ),
    ):
        ident = connection.dialect.identifier_preparer.quote(name)
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {ident}, ADD CONSTRAINT {ident} CHECK ({expression})"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

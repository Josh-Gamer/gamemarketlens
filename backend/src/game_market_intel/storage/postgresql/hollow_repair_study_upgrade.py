"""Repair four English decisions and conditionally run the two Chinese finals."""
# Exact predecessor SQL anchors are intentional.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    hollow_repair_manifest as study,
)
from game_market_intel.storage.postgresql import hollow_final_study_catalog as prior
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

CONTRACT = "gml-security-v91-final-repair"
TRANSITIONS = "(ordinal=64 AND next_ordinal=65) OR (ordinal=65 AND next_ordinal=66)"


def control_definition(source: str) -> str:
    cases = [
        [
            n.ordinal,
            str(n.operation),
            n.arm,
            n.role,
            n.language,
            n.output_cap,
            n.reserve,
        ]
        for n in study.NODES
    ]
    if sum(n.reserve for n in study.NODES) != study.MAXIMUM_NANO_USD:
        raise ValueError("Hollow Knight fee manifest exceeds its approved bound.")
    for old, new in (
        (
            "first_case smallint; last_case smallint;",
            "repair boolean := p_action IN ('open_repair','read_repair','stop_repair');\n    first_case smallint; last_case smallint;",
        ),
        ("CASE WHEN finals THEN 60", "CASE WHEN repair THEN 64 WHEN finals THEN 60"),
        ("CASE WHEN finals THEN 62", "CASE WHEN repair THEN 66 WHEN finals THEN 62"),
        ("OR finals THEN", "OR finals OR repair THEN"),
    ):
        source = replace_once(source, old, new)
    if source.count("OR finals)") != 2:
        raise ValueError("Different operator action guards.")
    source = source.replace("OR finals)", "OR finals OR repair)")
    return replace_once(
        source,
        "IF finals THEN\n            IF p_root",
        f"""IF repair THEN
            IF p_root IS NULL OR p_root !~ '^[0-9a-f]{{64}}$' OR
                (gmi.paired_followup_control(p_owner,'read_finals',NULL)->>'lineage') IS DISTINCT FROM '{study.PARENT}' OR
                NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=60
                 AND stopped_at IS NOT NULL AND actual_units IS NOT NULL AND settled_at IS NOT NULL AND verdict='invalid'
                 AND request_hash='{study.REQUEST}' AND receipt->'observation'->>'status'='completed'
                 AND receipt->'observation'->>'response_sha256'='{study.OBSERVATION}') OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal IN (61,62)
                 AND reserved_at IS NULL AND stopped_at IS NOT NULL)<>2 OR
                EXISTS (SELECT FROM gmi.paired_followup_cases
                 WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'Different closed English language review'; END IF;
            -- The operator has no reader session. The outer guard already fixed
            -- p_owner to the designated account. Resolve only its pinned hashes
            -- under the normal row policies and restore the caller's identity.
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({REPORT}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Hollow Knight original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,v->>2,v->>3,v->>4,
                (v->>5)::integer,(v->>6)::bigint,p_root,stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELSIF finals THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    for alias, count in (("p.", 6), ("", 1)):
        condition = f"({alias}ordinal>59)=(r.ordinal>59)"
        if source.count(condition) != count:
            raise ValueError("Different follow-up accounting partition.")
        source = source.replace(
            condition, f"({condition} AND ({alias}ordinal>62)=(r.ordinal>62))"
        )
    for old, new in (
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64)",
        ),
        ("r.ordinal NOT IN (34,38,49,60)", "r.ordinal NOT IN (34,38,49,60,64)"),
        (
            "CASE WHEN r.ordinal>59 THEN",
            f"CASE WHEN r.ordinal>62 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>59 THEN",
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
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33,34,35,36,37,43,45,46,47,48,54,56,57,58,59,60,61,62)",
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33,34,35,36,37,43,45,46,47,48,54,56,57,58,59,60,61,62,64,65,66)",
    )
    allowed = TRANSITIONS.replace("next_ordinal", "p_next").replace(
        "ordinal=", "r.ordinal="
    )
    receipt = replace_once(
        receipt,
        "(r.ordinal=9 AND p_next=10)",
        f"(r.ordinal=9 AND p_next=10) OR {allowed}",
    )
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        receipt,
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
        if "ordinal <= 62" in e and "next_ordinal" not in e and "due_units" not in e
    ]
    (branch,) = [(n, e) for n, e in checks if "next_ordinal IS NULL" in e]
    (price,) = [(n, e) for n, e in checks if "due_units" in e and "output_cap" in e]
    for name, expr in (
        (
            bounds[0],
            replace_once(bounds[1], "ordinal <= 62", "ordinal <= 66 AND ordinal <> 63"),
        ),
        (branch[0], f"({branch[1]}) OR (verdict='usable' AND ({TRANSITIONS}))"),
        (
            price[0],
            f"({price[1]}) OR (ordinal BETWEEN 64 AND 66 AND purpose='final_review' AND output_cap=16384 AND due_units={study.NODES[0].reserve})",
        ),
    ):
        ident = connection.dialect.identifier_preparer.quote(name)
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {ident}, ADD CONSTRAINT {ident} CHECK ({expr})"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

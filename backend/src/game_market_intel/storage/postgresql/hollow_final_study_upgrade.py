"""Three independently billed finals on the closed Hollow Knight comparison."""
# Exact predecessor SQL anchors are intentional.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    hollow_final_manifest as study,
)
from game_market_intel.storage.postgresql import hollow_knight_study_catalog as prior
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

CONTRACT = "gml-security-v90-language-finals"
TRANSITIONS = "(ordinal=60 AND next_ordinal=61) OR (ordinal=61 AND next_ordinal=62)"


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
            "finals boolean := p_action IN ('open_finals','read_finals','stop_finals');\n    first_case smallint; last_case smallint;",
        ),
        ("CASE WHEN hollow THEN 49", "CASE WHEN finals THEN 60 WHEN hollow THEN 49"),
        ("CASE WHEN hollow THEN 59", "CASE WHEN finals THEN 62 WHEN hollow THEN 59"),
        ("OR hollow THEN", "OR hollow OR finals THEN"),
    ):
        source = replace_once(source, old, new)
    if source.count("OR hollow)") != 2:
        raise ValueError("Different operator action guards.")
    source = source.replace("OR hollow)", "OR hollow OR finals)")
    return replace_once(
        source,
        "IF hollow THEN\n            IF p_root",
        f"""IF finals THEN
            IF p_root IS NULL OR p_root !~ '^[0-9a-f]{{64}}$' OR
                (gmi.paired_followup_control(p_owner,'read_hollow',NULL)->>'lineage') IS DISTINCT FROM '{study.PARENT}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 49 AND 54
                 AND stopped_at IS NOT NULL AND settled_at IS NOT NULL AND actual_units IS NOT NULL AND verdict='usable')<>6 OR
                NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=57
                 AND stopped_at IS NOT NULL AND actual_units IS NOT NULL AND settled_at IS NOT NULL AND verdict='invalid'
                 AND request_hash='{study.ORIGINAL_ENGLISH_REQUEST}' AND receipt->'observation'->>'status'='incomplete') OR
                EXISTS (SELECT FROM gmi.paired_followup_cases
                 WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'Closed Hollow Knight study differs'; END IF;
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
        ELSIF hollow THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    for alias, count in (("p.", 6), ("", 1)):
        condition = f"({alias}ordinal>48)=(r.ordinal>48)"
        if source.count(condition) != count:
            raise ValueError("Different follow-up accounting partition.")
        source = source.replace(
            condition, f"({condition} AND ({alias}ordinal>59)=(r.ordinal>59))"
        )
    for old, new in (
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60)",
        ),
        ("r.ordinal NOT IN (34,38,49)", "r.ordinal NOT IN (34,38,49,60)"),
        (
            "CASE WHEN r.ordinal>48 THEN",
            f"CASE WHEN r.ordinal>59 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>48 THEN",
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
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33,34,35,36,37,43,45,46,47,48,54,56,57,58,59)",
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33,34,35,36,37,43,45,46,47,48,54,56,57,58,59,60,61,62)",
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
        (n, e) for n, e in checks if "ordinal <= 59" in e and "next_ordinal" not in e
    ]
    (branch,) = [(n, e) for n, e in checks if "next_ordinal IS NULL" in e]
    (price,) = [(n, e) for n, e in checks if "due_units" in e and "output_cap" in e]
    for name, expr in (
        (bounds[0], replace_once(bounds[1], "ordinal <= 59", "ordinal <= 62")),
        (branch[0], f"({branch[1]}) OR (verdict='usable' AND ({TRANSITIONS}))"),
        (
            price[0],
            f"({price[1]}) OR (ordinal BETWEEN 60 AND 62 AND purpose='final_review' AND output_cap=16384 AND due_units={study.NODES[0].reserve})",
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

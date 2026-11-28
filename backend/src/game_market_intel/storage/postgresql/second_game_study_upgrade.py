"""An independent fee manifest for one existing OpenTTD report and its English edition."""
# Exact predecessor SQL anchors are intentional.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import openttd_manifest as study
from game_market_intel.research_reports.quality_pair.graph import OUTPUT
from game_market_intel.storage.postgresql import reader_row_catalog as prior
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

CONTRACT = "gml-security-v86-second-game-study"
REPORT = f"""SELECT a.report_id FROM gmi.automatic_report_artifacts a
    JOIN gmi.automatic_reports saved USING(owner_user_id,report_id)
    WHERE a.owner_user_id=p_owner AND saved.lifecycle_state='active'
    AND encode(sha256(convert_to(a.report_id,'UTF8')),'hex')='{study.REPORT_HASH}'
    AND a.artifact_kind='json' AND a.sha256='{study.ORIGINAL}'
    AND EXISTS(SELECT FROM gmi.report_translation_artifacts t
        JOIN gmi.report_translation_attempts v USING(owner_user_id,report_id,attempt_id)
        WHERE t.owner_user_id=p_owner AND t.report_id=a.report_id
        AND v.binding->>'language'='en' AND v.progress='completed'
        AND t.sha256=v.artifact_sha256 AND t.sha256='{study.ENGLISH}')"""

# A language without an eligible reading consumes no final-review call.
TRANSITIONS = (
    "(ordinal=24 AND next_ordinal=25) OR (ordinal=25 AND next_ordinal=26) OR "
    "(ordinal=26 AND next_ordinal=27) OR (ordinal=27 AND next_ordinal=28) OR "
    "(ordinal=28 AND next_ordinal IN (29,31,32,33)) OR (ordinal=29 AND next_ordinal=30) OR "
    "(ordinal=30 AND next_ordinal IN (31,32,33)) OR (ordinal=31 AND next_ordinal IN (32,33)) OR "
    "(ordinal=32 AND next_ordinal=33)"
)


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
    if sum(n.reserve for n in study.NODES) != study.MAXIMUM_NANO_USD:
        raise ValueError("Second-game fee manifest exceeds its approved bound.")
    for old, new in (
        (
            "first_case smallint; last_case smallint;",
            "game_study boolean := p_action IN ('open_game','read_game','stop_game');\n"
            "    previous_owner_setting text; original_visible boolean;\n"
            "    first_case smallint; last_case smallint;",
        ),
        (
            "CASE WHEN row_study THEN 22",
            "CASE WHEN game_study THEN 24 WHEN row_study THEN 22",
        ),
        (
            "CASE WHEN row_study THEN 23",
            "CASE WHEN game_study THEN 33 WHEN row_study THEN 23",
        ),
        (
            "IF second_batch OR saved_study OR reader_study OR row_study THEN",
            "IF second_batch OR saved_study OR reader_study OR row_study OR game_study THEN",
        ),
        (
            "NOT (second_batch OR saved_study OR reader_study OR row_study)",
            "NOT (second_batch OR saved_study OR reader_study OR row_study OR game_study)",
        ),
        (
            "OR ((second_batch OR saved_study OR reader_study OR row_study) AND",
            "OR ((second_batch OR saved_study OR reader_study OR row_study OR game_study) AND",
        ),
    ):
        source = replace_once(source, old, new)
    return replace_once(
        source,
        "IF row_study THEN\n            IF p_root",
        f"""IF game_study THEN
            IF p_root IS DISTINCT FROM '{study.DRAFT}' OR
                (gmi.paired_followup_control(p_owner,'read_rows',NULL)->>'lineage') IS DISTINCT FROM '{study.PREDECESSOR}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 22 AND 23
                 AND stopped_at IS NOT NULL AND actual_units IS NOT NULL AND settled_at IS NOT NULL)<>2 OR
                EXISTS (SELECT FROM gmi.paired_followup_cases
                 WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'Second-game source or predecessor differs'; END IF;
            -- The operator has no reader session. The outer guard already fixed
            -- p_owner to the designated account. Resolve only its pinned hashes
            -- under the normal row policies and restore the caller's identity.
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({REPORT}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Second-game original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,v->>2,v->>3,v->>4,
                (v->>5)::integer,(v->>6)::bigint,p_root,stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELSIF row_study THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    for alias, count in (("p.", 6), ("", 1)):
        condition = f"({alias}ordinal>18)=(r.ordinal>18)"
        if source.count(condition) != count:
            raise ValueError("Different follow-up partition.")
        source = source.replace(
            condition, f"({condition} AND ({alias}ordinal>23)=(r.ordinal>23))"
        )
    for old, new in (
        (
            "IF r.ordinal>=22 AND p_hash IS NOT NULL",
            "IF r.ordinal BETWEEN 22 AND 23 AND p_hash IS NOT NULL",
        ),
        ("r.ordinal IN (1,9,11,19)", "r.ordinal IN (1,9,11,19,24)"),
        (
            "r.ordinal<19 AND r.ordinal NOT IN (1,9,11)",
            "((r.ordinal<19 AND r.ordinal NOT IN (1,9,11)) OR r.ordinal>24)",
        ),
        (
            "CASE WHEN r.ordinal>21 THEN",
            f"CASE WHEN r.ordinal>23 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>21 THEN",
        ),
        (
            "IF r.ordinal>=11 THEN",
            f"""IF r.ordinal>=24 THEN
        SELECT id INTO STRICT saved_report FROM ({REPORT}) active(id);
        IF r.ordinal IN (26,27) AND p_hash IS NOT NULL AND
           p_hash IS DISTINCT FROM (ARRAY['{study.CHINESE[0]}','{study.CHINESE[1]}'])[r.ordinal-25]
        THEN RAISE EXCEPTION 'Second-game translation differs'; END IF;
    ELSIF r.ordinal>=11 THEN""",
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
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23)",
        "r.ordinal NOT IN (2,8,10,13,15,18,19,20,21,22,23,28,30,31,32,33)",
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
        (n, e) for n, e in checks if "ordinal <= 23" in e and "next_ordinal" not in e
    ]
    (branch,) = [(n, e) for n, e in checks if "next_ordinal IS NULL" in e]
    (price,) = [(n, e) for n, e in checks if "due_units" in e and "output_cap" in e]
    for name, expr in (
        (bounds[0], replace_once(bounds[1], "ordinal <= 23", "ordinal <= 33")),
        (branch[0], f"({branch[1]}) OR (verdict='usable' AND ({TRANSITIONS}))"),
        (
            price[0],
            f"({price[1]}) OR (ordinal=24 AND purpose='strategy_draft' AND output_cap=16384 AND due_units={study.NODES[0].reserve})",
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

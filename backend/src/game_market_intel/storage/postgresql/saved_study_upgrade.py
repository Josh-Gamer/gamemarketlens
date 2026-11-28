"""Add a third, disjoint accounting manifest to the existing follow-up ledger."""

# Keep exact predecessor SQL and function digests stable.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import saved_manifest as study
from game_market_intel.research_reports.quality_pair.graph import OUTPUT
from game_market_intel.storage.postgresql import postreview_catalog as prior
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

CONTRACT = "gml-security-v83-saved-quality-study"
PREVIOUS_LINEAGE = "7b95a4dffc96e74efbbcc63bbf2a01c4eeabe538028854836c798ccaff0ae80e"
TRANSITIONS = (
    "(ordinal=11 AND next_ordinal=12) OR (ordinal=12 AND next_ordinal=13) OR "
    "(ordinal=13 AND next_ordinal IN (14,16)) OR (ordinal=14 AND next_ordinal=15) OR "
    "(ordinal=15 AND next_ordinal=16) OR (ordinal=16 AND next_ordinal=17) OR "
    "(ordinal=17 AND next_ordinal=18)"
)
# This is also the lookup returned to the authenticated worker. Original content
# and submitted model inputs are never returned by the accounting functions.
REPORT = f"""SELECT DISTINCT a.report_id FROM gmi.automatic_report_artifacts a
    JOIN gmi.automatic_reports saved USING (owner_user_id,report_id)
    JOIN gmi.strategy_attempts s USING (owner_user_id,report_id)
    JOIN gmi.strategy_artifacts st USING (owner_user_id,run_id)
    JOIN gmi.strategy_inputs i USING (owner_user_id,run_id,report_id)
    WHERE a.owner_user_id=p_owner AND encode(sha256(convert_to(a.report_id,'UTF8')),'hex')='{study.REPORT_HASH}' AND saved.lifecycle_state='active'
    AND a.artifact_kind='json' AND a.sha256='{study.ORIGINAL}'
    AND i.original_sha256=a.sha256 AND st.sha256='{study.ANALYSIS}'
    AND s.artifact_sha256=st.sha256 AND s.state='completed'
    AND EXISTS(SELECT FROM gmi.report_translation_artifacts t
        JOIN gmi.report_translation_attempts v USING(owner_user_id,report_id,attempt_id)
        WHERE t.owner_user_id=p_owner AND t.report_id=a.report_id
        AND v.binding->>'language'='en' AND v.progress='completed'
        AND t.sha256=v.artifact_sha256 AND t.sha256='{study.ENGLISH}')"""


def control_definition(source: str) -> str:
    old = "    IF second_batch THEN\n        p_action := split_part(p_action,'_',1);"
    source = replace_once(
        source,
        "BEGIN\n" + old,
        """    saved_study boolean := p_action IN ('open_saved','stop_saved','read_saved');
    first_case smallint; last_case smallint;
BEGIN
    first_case := CASE WHEN saved_study THEN 11 WHEN second_batch THEN 9 ELSE 1 END;
    last_case := CASE WHEN saved_study THEN 18 WHEN second_batch THEN 10 ELSE 8 END;
    IF second_batch OR saved_study THEN
        p_action := split_part(p_action,'_',1);""",
    )
    source = source.replace(
        "(p.ordinal>8)=second_batch", "p.ordinal BETWEEN first_case AND last_case"
    )
    source = source.replace(
        "(ordinal>8)=second_batch", "ordinal BETWEEN first_case AND last_case"
    )
    # Both newer batches use the current pricing and admission policy.
    source = replace_once(
        source, "((NOT (second_batch) AND", "((NOT (second_batch OR saved_study) AND"
    )
    source = replace_once(
        source, "OR ((second_batch) AND", "OR ((second_batch OR saved_study) AND"
    )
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
    return replace_once(
        source,
        "IF second_batch THEN\n            IF p_root",
        f"""IF saved_study THEN
            IF p_root IS DISTINCT FROM '{study.FIRST}' OR
                (SELECT gmi.paired_followup_control(p_owner,'read_postreview',NULL)->>'lineage')
                    IS DISTINCT FROM '{PREVIOUS_LINEAGE}' OR
                (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner
                    AND ordinal BETWEEN 1 AND 10 AND stopped_at IS NOT NULL)<>10 OR
                EXISTS(SELECT FROM gmi.paired_followup_cases WHERE ordinal<=10 AND
                    (stopped_at IS NULL OR (reserved_at IS NOT NULL AND
                     released_at IS NULL AND settled_at IS NULL)))
            THEN RAISE EXCEPTION 'Saved study predecessor differs'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,
                purpose,language,output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,v->>2,v->>3,v->>4,
                (v->>5)::integer,(v->>6)::bigint,p_root,stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELSIF second_batch THEN
            IF p_root""",
    )


def claim_definition(source: str) -> str:
    source = replace_once(source, "r.ordinal IN (1,9)", "r.ordinal IN (1,9,11)")
    source = replace_once(source, "r.ordinal NOT IN (1,9)", "r.ordinal NOT IN (1,9,11)")
    source = replace_once(
        source,
        "due:=r.due_units;",
        f"""due:=r.due_units;
    IF r.ordinal>=11 THEN
        SELECT id INTO STRICT saved_report FROM ({REPORT}) active(id);
        IF r.ordinal=12 AND p_hash IS NOT NULL AND p_hash<>'{study.SECOND}'
        THEN RAISE EXCEPTION 'Saved translation differs'; END IF;
    END IF;""",
    )
    source = replace_once(
        source,
        "session_id uuid; ver text;",
        "saved_report text; session_id uuid; ver text;",
    )
    source = replace_once(
        source,
        "jsonb_build_object('owner',r.owner_id",
        "(CASE WHEN saved_report IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('report_id',saved_report) END) || jsonb_build_object('owner',r.owner_id",
    )
    for alias in ("p.", ""):
        old = f"({alias}ordinal>8)=(r.ordinal>8)"
        if old not in source:
            raise ValueError("Missing prior batch partition.")
        source = source.replace(old, f"({old} AND ({alias}ordinal>10)=(r.ordinal>10))")
    return replace_once(
        source,
        "CASE WHEN r.ordinal>8 THEN 484040000",
        f"CASE WHEN r.ordinal>10 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>8 THEN 484040000",
    )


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
    allowed = TRANSITIONS.replace("next_ordinal", "p_next").replace(
        "ordinal=", "r.ordinal="
    )
    receipt = replace_once(
        body(connection, RECEIPT),
        "r.ordinal NOT IN (2,8,10)",
        "r.ordinal NOT IN (2,8,10,13,15,18)",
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
        "SELECT conname, pg_get_expr(conbin,conrelid) FROM pg_constraint "
        "WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
    ).all()
    (bounds,) = [
        (n, e) for n, e in checks if "ordinal <= 10" in e and "next_ordinal" not in e
    ]
    (branch,) = [(n, e) for n, e in checks if "next_ordinal IS NULL" in e]
    for name, expression in (
        (bounds[0], replace_once(bounds[1], "ordinal <= 10", "ordinal <= 18")),
        (branch[0], f"({branch[1]}) OR (verdict='usable' AND ({TRANSITIONS}))"),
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

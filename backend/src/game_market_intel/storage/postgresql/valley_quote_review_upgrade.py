"""SC101. One six-node C-account review of three saved Stardew player comments."""

# The migration replaces exact fragments of the admitted predecessor definitions.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_quote_review_manifest as study,
)
from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as saved,
)
from game_market_intel.storage.postgresql import valley_pdf_delivery_catalog as prior
from game_market_intel.storage.postgresql import valley_redelivery_upgrade as history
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

CONTRACT = "gml-security-v101-valley-quote-review"
# A first ballot without a supported repair or a revision with no valid change
# ends the trial. Only independently checked changes reach each language final.
SUCCESSORS = {
    100: (101,),
    101: (102,),
    102: (103, 104, 105),
    103: (104, 105),
    104: (105,),
}
TERMINAL = (100, 101, 102, 103, 104, 105)


def _replace_count(source: str, old: str, new: str, count: int) -> str:
    if source.count(old) != count:
        raise ValueError("Unexpected predecessor study partition.")
    return source.replace(old, new)


def _transitions(ordinal: str, successor: str) -> str:
    return " OR ".join(
        f"({ordinal}={n} AND {successor} IN ({','.join(map(str, choices))}))"
        for n, choices in SUCCESSORS.items()
    )


def control_definition(source: str) -> str:
    nodes = [
        [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
        for n in study.NODES
    ]
    if (
        tuple(n.ordinal for n in study.NODES) != tuple(range(100, 106))
        or sum(n.reserve for n in study.NODES) != study.MAXIMUM_NANO_USD
        or study.MAXIMUM_NANO_USD != 1_449_048_000
    ):
        raise ValueError("Unexpected three-comment study manifest.")
    for old, new in (
        (
            "valley boolean :=",
            "quotes boolean := p_action IN ('open_valley_quotes','read_valley_quotes','stop_valley_quotes');\n    valley boolean :=",
        ),
        (
            "first_case := CASE WHEN valley",
            "first_case := CASE WHEN quotes THEN 100 WHEN valley",
        ),
        (
            "last_case := CASE WHEN valley",
            "last_case := CASE WHEN quotes THEN 105 WHEN valley",
        ),
        (
            "OR tw_repair OR cohort OR valley THEN",
            "OR tw_repair OR cohort OR valley OR quotes THEN",
        ),
        (
            "IF valley AND p_action='open' THEN",
            f"""IF quotes AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}:[a-f0-9]{{64}}$'
        THEN RAISE EXCEPTION 'Different three-comment manifest or preview'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF valley AND p_action='open' THEN""",
        ),
        ("CASE WHEN valley THEN roots[2]", "CASE WHEN valley OR quotes THEN roots[2]"),
        (
            "IF valley THEN\n            IF EXISTS",
            f"""IF quotes THEN
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99;
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
                OR {history.EVIDENCE} IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Closed Stardew study history differs'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({original(saved.SAMPLE)}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Owned study original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate',v->>2,v->>3,
                (v->>4)::int,(v->>5)::bigint,roots[2],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(nodes)}'::jsonb) v;
        ELSIF valley THEN
            IF EXISTS""",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR tw_repair OR cohort OR valley)",
        "OR tw_repair OR cohort OR valley OR quotes)",
        2,
    )


def claim_definition(source: str) -> str:
    partition = "(p.ordinal>=94)=(r.ordinal>=94)"
    source = _replace_count(
        source, partition, partition + " AND (p.ordinal>=100)=(r.ordinal>=100)", 6
    )
    for old, new in (
        (
            "(ordinal>=94)=(r.ordinal>=94)",
            "(ordinal>=94)=(r.ordinal>=94) AND (ordinal>=100)=(r.ordinal>=100)",
        ),
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94,100)",
        ),
        (
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94)",
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94,100)",
        ),
        (
            "IF r.ordinal BETWEEN 94 AND 99 THEN\n        SELECT report_id",
            "IF r.ordinal BETWEEN 94 AND 105 THEN\n        SELECT report_id",
        ),
        (
            "IF (r.ordinal BETWEEN 94 AND 99 AND EXISTS",
            """IF (r.ordinal BETWEEN 100 AND 105 AND EXISTS (
        SELECT FROM gmi.paired_followup_cases p WHERE p.ordinal BETWEEN 100 AND 105 AND p.ordinal<>r.ordinal
        AND p.reserved_at IS NOT NULL AND p.released_at IS NULL AND p.settled_at IS NULL))
        OR (r.ordinal BETWEEN 94 AND 99 AND EXISTS""",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def receipt_definition(source: str) -> str:
    marker = "(r.ordinal=94 AND p_next IN (95,97))"
    source = replace_once(
        source, marker, marker + " OR " + _transitions("r.ordinal", "p_next")
    )
    close = "OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN (94,96,99)"
    return replace_once(
        source,
        close,
        close + " AND r.ordinal NOT IN (" + ",".join(map(str, TERMINAL)) + ")",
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
        if sql(f"""SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR
            (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))""").scalar_one():
            raise ValueError("An experiment or reservation is still open.")
    if sql("""SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE
            (redelivery_opened_at IS NOT NULL AND redelivery_stopped_at IS NULL) OR
            (pdf_delivery_audit IS NOT NULL AND NOT pdf_delivery_audit ? 'stopped_at'))""").scalar_one():
        raise ValueError("An existing study delivery is still open.")
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        receipt_definition(body(connection, RECEIPT)),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    checks = {
        name: expression
        for name, expression in sql("""SELECT conname,pg_get_expr(conbin,conrelid)
        FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'""").all()
    }
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='{n.role}'"
        + " AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in study.NODES
    )
    bounds, branch, price = (
        "paired_followup_cases_ordinal_check",
        "paired_followup_cases_check",
        "paired_followup_cases_check1",
    )
    for name, expr in (
        (bounds, f"({checks[bounds]}) OR ordinal BETWEEN 100 AND 105"),
        (
            branch,
            f"(ordinal<100 AND ({checks[branch]})) OR (ordinal>=100 AND (next_ordinal IS NULL OR (verdict IS NOT DISTINCT FROM 'usable' AND ({_transitions('ordinal', 'next_ordinal')}))))",
        ),
        (price, f"(ordinal<100 AND ({checks[price]})) OR ({fixed})"),
    ):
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

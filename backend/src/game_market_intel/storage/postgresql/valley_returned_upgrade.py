"""SC102. Four owner-bound operations for three previously excluded translations."""

# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_returned_manifest as study,
)
from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as saved,
)
from game_market_intel.storage.postgresql import valley_quote_review_catalog as prior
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

CONTRACT = "gml-security-v102-returned-steam-readings"
EDGES = {106: (107,), 107: (108, 110), 108: (110,)}


def transitions(ordinal: str, successor: str) -> str:
    return " OR ".join(
        f"({ordinal}={n} AND {successor} IN ({','.join(map(str, choices))}))"
        for n, choices in EDGES.items()
    )


def control_definition(source: str) -> str:
    cases = [
        [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
        for n in study.NODES
    ]
    if (
        tuple(n.ordinal for n in study.NODES) != (106, 107, 108, 110)
        or sum(n.reserve for n in study.NODES) != study.MAXIMUM_NANO_USD
        or study.MAXIMUM_NANO_USD != 969_616_000
    ):
        raise ValueError("Incorrect returned-reading schedule.")
    marker = "IF quotes THEN\n            SELECT *"
    for before, after in (
        (
            "quotes boolean :=",
            "returned boolean := p_action IN ('open_returned_quotes','read_returned_quotes','stop_returned_quotes');\n    quotes boolean :=",
        ),
        (
            "first_case := CASE WHEN quotes",
            "first_case := CASE WHEN returned THEN 106 WHEN quotes",
        ),
        (
            "last_case := CASE WHEN quotes",
            "last_case := CASE WHEN returned THEN 110 WHEN quotes",
        ),
        ("OR valley OR quotes THEN", "OR valley OR quotes OR returned THEN"),
        (
            "CASE WHEN valley OR quotes THEN roots[2]",
            "CASE WHEN valley OR quotes OR returned THEN roots[2]",
        ),
        (
            "IF quotes AND p_action='open' THEN",
            f"""IF returned AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}:[a-f0-9]{{64}}$'
        THEN RAISE EXCEPTION 'Different returned-reading manifest or preview'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF quotes AND p_action='open' THEN""",
        ),
        (
            marker,
            f"""IF returned THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
                OR (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal BETWEEN 100 AND 105
                    AND verdict='usable' AND settled_at IS NOT NULL AND stopped_at IS NOT NULL AND released_at IS NULL
                    AND actual_units IS NOT NULL)<>6
                OR (gmi.paired_followup_control(p_owner,'read_valley_quotes',NULL)->>'lineage') IS DISTINCT FROM '{study.CLOSED_LINEAGE}'
            THEN RAISE EXCEPTION 'Closed quote-review history differs'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({original(saved.SAMPLE)}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Owned study original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate',v->>2,v->>3,
                (v->>4)::int,(v->>5)::bigint,roots[2],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(cases)}'::jsonb) v;
        ELS{marker}""",
        ),
    ):
        source = replace_once(source, before, after)
    return _replace_count(
        source, "OR valley OR quotes)", "OR valley OR quotes OR returned)", 2
    )


def claim_definition(source: str) -> str:
    bound = "(p.ordinal>=100)=(r.ordinal>=100)"
    source = _replace_count(
        source, bound, bound + " AND (p.ordinal>=106)=(r.ordinal>=106)", 6
    )
    for before, after in (
        (
            "(ordinal>=100)=(r.ordinal>=100)",
            "(ordinal>=100)=(r.ordinal>=100) AND (ordinal>=106)=(r.ordinal>=106)",
        ),
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94,100)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94,100,106)",
        ),
        (
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94,100)",
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94,100,106)",
        ),
        (
            "IF r.ordinal BETWEEN 94 AND 105 THEN\n        SELECT report_id",
            "IF r.ordinal BETWEEN 94 AND 110 THEN\n        SELECT report_id",
        ),
        (
            "+due>(CASE WHEN r.ordinal>=94",
            f"+due>(CASE WHEN r.ordinal>=106 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>=94",
        ),
        (
            "IF (r.ordinal BETWEEN 100 AND 105 AND EXISTS",
            """IF (r.ordinal>=106 AND EXISTS (
        SELECT FROM gmi.paired_followup_cases p WHERE p.ordinal>=106 AND p.ordinal<>r.ordinal
        AND p.reserved_at IS NOT NULL AND p.released_at IS NULL AND p.settled_at IS NULL))
        OR (r.ordinal BETWEEN 100 AND 105 AND EXISTS""",
        ),
    ):
        source = replace_once(source, before, after)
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
        if sql(f"""SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR
            (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))""").scalar_one():
            raise ValueError("An experiment or reservation is open.")
    if sql("""SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE
            (redelivery_opened_at IS NOT NULL AND redelivery_stopped_at IS NULL) OR
            (pdf_delivery_audit IS NOT NULL AND NOT pdf_delivery_audit ? 'stopped_at'))""").scalar_one():
        raise ValueError("A reading delivery is open.")
    marker = "(r.ordinal=100 AND p_next IN (101))"
    receipt = replace_once(
        body(connection, RECEIPT),
        marker,
        marker + " OR " + transitions("r.ordinal", "p_next"),
    )
    terminal = "AND r.ordinal NOT IN (100,101,102,103,104,105)"
    receipt = replace_once(
        receipt, terminal, terminal + " AND r.ordinal NOT IN (106,107,108,110)"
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
    checks = {
        name: expression
        for name, expression in sql("""SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint
        WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'""")
    }
    bounds, branch, price = (
        "paired_followup_cases_ordinal_check",
        "paired_followup_cases_check",
        "paired_followup_cases_check1",
    )
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in study.NODES
    )
    for name, expr in (
        (bounds, f"({checks[bounds]}) OR ordinal IN (106,107,108,110)"),
        (
            branch,
            f"(ordinal<106 AND ({checks[branch]})) OR (ordinal>=106 AND (next_ordinal IS NULL OR (verdict IS NOT DISTINCT FROM 'usable' AND ({transitions('ordinal', 'next_ordinal')}))))",
        ),
        (price, f"(ordinal<106 AND ({checks[price]})) OR ({fixed})"),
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

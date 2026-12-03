"""SC103. Independent, once-only checks of four closed language finals."""

# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as study,
)
from game_market_intel.storage.postgresql import valley_returned_catalog as prior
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

CONTRACT = "gml-security-v103-scoped-language-finals"
ORDINALS = "111,112,113,114"


def control_definition(source: str) -> str:
    nodes = [f.node for f in study.FINALS]
    if [n.ordinal for n in nodes] != [111, 112, 113, 114] or sum(
        n.reserve for n in nodes
    ) != 971_152_000:
        raise ValueError("Different approved four-final schedule.")
    rows = [
        [n.ordinal, str(n.operation), n.language, n.output_cap, n.reserve]
        for n in nodes
    ]
    checks = []
    for f in study.FINALS:
        n = f.node.ordinal
        checks.append(f"""(roots[{n - 109}]='skip' OR (EXISTS ({original(f.sample)}) AND EXISTS (
            SELECT FROM gmi.paired_followup_cases WHERE ordinal={f.previous} AND owner_id=p_owner
            AND settled_at IS NOT NULL AND stopped_at IS NOT NULL AND released_at IS NULL
            AND actual_units IS NOT NULL AND verdict='usable' AND response_id IS NOT NULL
            AND request_hash='{f.request}' AND parsed_sha256='{f.parsed}'
            AND receipt#>>'{{observation,response_sha256}}'='{f.observation}')))""")
    marker = "IF returned THEN\n            IF EXISTS"
    for old, new in (
        (
            "returned boolean :=",
            "scoped boolean := p_action IN ('open_scoped_finals','read_scoped_finals','stop_scoped_finals');\n    returned boolean :=",
        ),
        (
            "first_case := CASE WHEN returned",
            "first_case := CASE WHEN scoped THEN 111 WHEN returned",
        ),
        (
            "last_case := CASE WHEN returned",
            "last_case := CASE WHEN scoped THEN 114 WHEN returned",
        ),
        ("OR quotes OR returned THEN\n", "OR quotes OR returned OR scoped THEN\n"),
        (
            "CASE WHEN valley OR quotes OR returned THEN roots[2]",
            "CASE WHEN scoped THEN roots[ordinal-109] WHEN valley OR quotes OR returned THEN roots[2]",
        ),
        (
            "IF returned AND p_action='open' THEN",
            f"""IF scoped AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}(:(skip|[a-f0-9]{{64}})){{4}}$'
        THEN RAISE EXCEPTION 'Different scoped final manifest'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
        IF (SELECT count(DISTINCT v) FROM unnest(roots[2:5]) v WHERE v<>'skip')
           <> (SELECT count(*) FROM unnest(roots[2:5]) v WHERE v<>'skip') OR
           roots[2:5]=ARRAY['skip','skip','skip','skip'] THEN RAISE EXCEPTION 'Invalid scoped previews'; END IF;
    END IF;
    IF returned AND p_action='open' THEN""",
        ),
        (
            marker,
            f"""IF scoped THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
            THEN RAISE EXCEPTION 'An earlier study is still open'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {" AND ".join(checks)} INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF original_visible IS DISTINCT FROM true THEN RAISE EXCEPTION 'Missing owned original or bound prior final'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate','final_review',v->>2,
                (v->>3)::int,(v->>4)::bigint,roots[(v->>0)::int-109],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(rows)}'::jsonb) v WHERE roots[(v->>0)::int-109]<>'skip';
        ELS{marker}""",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source, "OR quotes OR returned)", "OR quotes OR returned OR scoped)", 2
    )


def claim_definition(source: str) -> str:
    # Each language has its own immutable preview and no paid predecessor in this batch.
    part = "(p.ordinal>=106)=(r.ordinal>=106)"
    source = _replace_count(
        source,
        part,
        part
        + " AND (p.ordinal>=111)=(r.ordinal>=111) AND (r.ordinal<111 OR p.ordinal=r.ordinal)",
        6,
    )
    for old, new in (
        (
            "(ordinal>=106)=(r.ordinal>=106)",
            "(ordinal>=106)=(r.ordinal>=106) AND (ordinal>=111)=(r.ordinal>=111)",
        ),
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94,100,106)",
            f"r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94,100,106,{ORDINALS})",
        ),
        (
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94,100,106)",
            f"r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94,100,106,{ORDINALS})",
        ),
        (
            "IF r.ordinal BETWEEN 94 AND 110 THEN\n        SELECT report_id",
            f"IF r.ordinal IN (111,112,113) THEN\n        SELECT report_id INTO STRICT saved_report FROM ({original(study.FINALS[0].sample)}) owned;\n    ELSIF r.ordinal=114 THEN\n        SELECT report_id INTO STRICT saved_report FROM ({original(study.FINALS[-1].sample)}) owned;\n    ELSIF r.ordinal BETWEEN 94 AND 110 THEN\n        SELECT report_id",
        ),
        (
            "r.ordinal=99 AND r.settled_at",
            "r.ordinal IN (78,82,83,84,99) AND r.settled_at",
        ),
        (
            "+due>(CASE WHEN r.ordinal>=106",
            f"+due>(CASE WHEN r.ordinal>=111 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>=106",
        ),
    ):
        source = replace_once(source, old, new)
    # The inherited r.ordinal>=106 active-hold guard serializes new claims too.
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
    marker = "AND r.ordinal NOT IN (106,107,108,110)"
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        replace_once(
            body(connection, RECEIPT),
            marker,
            marker + f" AND r.ordinal NOT IN ({ORDINALS})",
        ),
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
        f"(ordinal={f.node.ordinal} AND operation_id='{f.node.operation}'::uuid AND arm='candidate' AND purpose='final_review' AND language IS NOT DISTINCT FROM '{f.node.language}' AND output_cap={f.node.output_cap} AND due_units={f.node.reserve})"
        for f in study.FINALS
    )
    for name, expr in (
        (bounds, f"({checks[bounds]}) OR ordinal IN ({ORDINALS})"),
        (
            branch,
            f"(ordinal<111 AND ({checks[branch]})) OR (ordinal IN ({ORDINALS}) AND next_ordinal IS NULL)",
        ),
        (price, f"(ordinal<111 AND ({checks[price]})) OR ({fixed})"),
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

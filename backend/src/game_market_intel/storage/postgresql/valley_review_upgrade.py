"""Bounded successor to the closed three-game study, using the same ledgers."""

# Literal SQL fragments are verified against the preceding catalog before installation.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as study,
)
from game_market_intel.storage.postgresql import cohort_study_catalog as prior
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

CONTRACT = "gml-security-v98-valley-review"
CLOSED_COHORT = "b49bbcf7d8865f681092de4b32ca4ce955fa1af8fef1fe43a1c29e631c0431ac"
PDF_KEYS = tuple(
    f"valley_pdf/{arm}/{lang}"
    for arm in ("baseline", "candidate")
    for lang in ("en", "zh-CN", "zh-TW")
)
PAID = (94, 95, 96, 97, 98, 99)


def control_definition(source: str) -> str:
    nodes = [
        [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
        for n in study.NODES
    ]
    if (
        tuple(n.ordinal for n in study.NODES) != PAID
        or sum(n.reserve for n in study.NODES) != 1_449_048_000
    ):
        raise ValueError("Changed single-report accounting manifest.")
    marker = "IF cohort THEN\n            IF EXISTS"
    for before, after in (
        (
            "cohort boolean :=",
            "valley boolean := p_action IN ('open_valley_review','read_valley_review','stop_valley_review');\n    cohort boolean :=",
        ),
        (
            "first_case := CASE WHEN cohort",
            "first_case := CASE WHEN valley THEN 94 WHEN cohort",
        ),
        (
            "last_case := CASE WHEN cohort",
            "last_case := CASE WHEN valley THEN 99 WHEN cohort",
        ),
        ("OR tw_repair OR cohort THEN", "OR tw_repair OR cohort OR valley THEN"),
        (
            "IF cohort AND p_action='open' THEN",
            f"""IF valley AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{study.ROOT}:[a-f0-9]{{64}}$'
        THEN RAISE EXCEPTION 'Different single-report manifest or preview'; END IF;
        roots:=string_to_array(p_root,':'); p_root:=roots[1];
    END IF;
    IF cohort AND p_action='open' THEN""",
        ),
        (
            "(CASE WHEN cohort THEN roots[2+",
            "(CASE WHEN valley THEN roots[2] WHEN cohort THEN roots[2+",
        ),
        (
            marker,
            f"""IF valley THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
                (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
                OR (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner
                    AND ordinal BETWEEN 73 AND 90 AND stopped_at IS NOT NULL)<>18
                OR (gmi.paired_followup_control(p_owner,'read_cohort',NULL)->>'lineage') IS DISTINCT FROM '{CLOSED_COHORT}'
            THEN RAISE EXCEPTION 'Different closed cohort history'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT EXISTS ({original(study.SAMPLE)}) INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Owned study original unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate',v->>2,v->>3,
                (v->>4)::int,(v->>5)::bigint,roots[2],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(nodes)}'::jsonb) v;
        ELS{marker}""",
        ),
    ):
        source = replace_once(source, before, after)
    marker = "OR tw_repair OR cohort)"
    if source.count(marker) != 2:
        raise ValueError("Different operator policy checks.")
    source = source.replace(marker, "OR tw_repair OR cohort OR valley)")
    return replace_once(
        source,
        "RETURN jsonb_build_object(\n        'lineage',",
        """RETURN (CASE WHEN valley THEN jsonb_build_object('reading_claims',coalesce(
        (SELECT reading_claims FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99),
        '{}'::jsonb)) ELSE '{}'::jsonb END) || jsonb_build_object(
        'lineage',""",
    )


def reading_sql() -> str:
    keys = ",".join(f"'{key}'" for key in PDF_KEYS)
    return f"""IF p_lineage IN ('valley_read','valley_rebuild',{keys}) THEN
        IF r.ordinal<>99 OR session_id IS NULL OR p_confirmation IS NOT NULL OR saved_report IS NULL
        THEN RAISE EXCEPTION 'Study reading unavailable'; END IF;
        IF r.stopped_at IS NOT NULL OR clock_timestamp()>=r.deadline THEN
            RAISE EXCEPTION USING ERRCODE='GMV01', MESSAGE='Study reading window closed';
        END IF;
        IF clock_timestamp()<r.opened_at OR r.settled_at IS NULL OR r.verdict IS DISTINCT FROM 'usable'
            OR NOT EXISTS (SELECT FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
                WHERE c.enabled AND p.revision=39 AND p.sha256='1ec7ad61e27b5b8ef351950196580a65f24ed560683b025ff3c9981ae4910161'
                AND p.sha256=encode(sha256(p.content),'hex') AND p.policy->>'audience'='all_admitted'
                AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
            OR (SELECT count(*) FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner
                AND p.ordinal BETWEEN 97 AND 99 AND p.stopped_at IS NULL AND p.deadline=r.deadline
                AND p.actual_units IS NOT NULL AND p.settled_at IS NOT NULL AND p.parsed_sha256 IS NOT NULL
                AND p.verdict='usable')<>3
            OR EXISTS (SELECT FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner AND p.ordinal BETWEEN 94 AND 99
                AND (p.stopped_at IS NOT NULL OR p.deadline<>r.deadline OR (p.reserved_at IS NOT NULL AND p.settled_at IS NULL)))
            OR (p_lineage IN ('valley_read','valley_rebuild') AND p_hash IS NOT NULL)
            OR (p_lineage IN ({keys}) AND (p_hash IS NULL OR p_hash !~ '^[a-f0-9]{{64}}$'))
        THEN RAISE EXCEPTION 'Study reading unavailable'; END IF;
        IF p_lineage='valley_read' THEN RETURN jsonb_build_object('allowed',true,'deadline',r.deadline); END IF;
        IF coalesce(r.reading_claims,'{{}}'::jsonb) ? p_lineage
        THEN RETURN jsonb_build_object('allowed',false,'deadline',r.deadline); END IF;
        UPDATE gmi.paired_followup_cases SET reading_claims=coalesce(r.reading_claims,'{{}}'::jsonb)
            || jsonb_build_object(p_lineage,coalesce(p_hash,'claimed')) WHERE ordinal=99 AND owner_id=p_owner;
        RETURN jsonb_build_object('allowed',true,'deadline',r.deadline);
    END IF;"""


def claim_definition(source: str) -> str:
    marker = "(p.ordinal>72)=(r.ordinal>72) AND (r.ordinal<73 OR (p.ordinal-73)/6=(r.ordinal-73)/6)"
    if source.count(marker) != 6:
        raise ValueError("Different predecessor lineage partitions.")
    source = source.replace(
        marker,
        "(p.ordinal>72)=(r.ordinal>72) AND (p.ordinal>=94)=(r.ordinal>=94) AND (r.ordinal<73 OR r.ordinal>=94 OR (p.ordinal-73)/6=(r.ordinal-73)/6)",
    )
    for before, after in (
        (
            "(ordinal>72)=(r.ordinal>72)",
            "(ordinal>72)=(r.ordinal>72) AND (ordinal>=94)=(r.ordinal>=94)",
        ),
        (
            "+due>(CASE WHEN r.ordinal>72",
            f"+due>(CASE WHEN r.ordinal>=94 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal>72",
        ),
        (
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85)",
            "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72,73,79,85,94)",
        ),
        (
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85)",
            "r.ordinal NOT IN (34,38,49,60,64,68,70,72,73,79,85,94)",
        ),
        (
            "IF r.ordinal BETWEEN 73 AND 78 THEN",
            f"IF r.ordinal BETWEEN 94 AND 99 THEN\n        SELECT report_id INTO STRICT saved_report FROM ({original(study.SAMPLE)}) owned;\n    ELSIF r.ordinal BETWEEN 73 AND 78 THEN",
        ),
        (
            "IF p_hash IS NULL AND p_lineage IS NULL AND p_confirmation IS NULL THEN",
            reading_sql()
            + "\n    IF p_hash IS NULL AND p_lineage IS NULL AND p_confirmation IS NULL THEN",
        ),
        (
            "RETURN (CASE WHEN saved_report IS NULL THEN",
            """RETURN (CASE WHEN r.ordinal=99 AND r.settled_at IS NOT NULL AND r.actual_units IS NOT NULL THEN
            jsonb_build_object('settled_self',jsonb_build_object('ordinal',r.ordinal,'operation',r.operation_id,
            'request',r.request_hash,'response',r.response_id,'observation',r.receipt#>>'{observation,response_sha256}',
            'parsed',r.parsed_sha256,'verdict',r.verdict,'next_ordinal',r.next_ordinal)) ELSE '{}'::jsonb END) ||
            (CASE WHEN saved_report IS NULL THEN""",
        ),
        (
            "IF (r.ordinal BETWEEN 73 AND 90 AND EXISTS",
            """IF (r.ordinal BETWEEN 94 AND 99 AND EXISTS (
        SELECT FROM gmi.paired_followup_cases p WHERE p.ordinal BETWEEN 94 AND 99 AND p.ordinal<>r.ordinal
        AND p.reserved_at IS NOT NULL AND p.released_at IS NULL AND p.settled_at IS NULL))
        OR (r.ordinal BETWEEN 73 AND 90 AND EXISTS""",
        ),
    ):
        source = replace_once(source, before, after)
    return source


def transitions(ordinal: str, successor: str) -> str:
    return " OR ".join(
        f"({ordinal}={n} AND {successor} IN ({choices}))"
        for n, choices in (
            (94, "95,97"),
            (95, "96"),
            (96, "97"),
            (97, "98"),
            (98, "99"),
        )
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
            f"SELECT EXISTS(SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("Study has an open window or reservation.")
    receipt = replace_once(
        body(connection, RECEIPT),
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR " + transitions("r.ordinal", "p_next"),
    )
    close = "OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN"
    receipt = replace_once(
        receipt,
        close,
        "OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN (94,96,99) AND r.ordinal NOT IN",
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
        for name, expression in sql(
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        ).all()
    }
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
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
        (bounds, f"({checks[bounds]}) OR (ordinal BETWEEN 94 AND 99)"),
        (
            branch,
            f"({checks[branch]}) OR (verdict='usable' AND ({transitions('ordinal', 'next_ordinal')}))",
        ),
        (price, f"(ordinal<94 AND ({checks[price]})) OR ({fixed})"),
    ):
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK ({expr})"
        )
    sql("ALTER TABLE gmi.paired_followup_cases ADD COLUMN reading_claims jsonb")
    keys = ",".join(f"'{key}'" for key in PDF_KEYS)
    content = " AND ".join(
        f"(NOT reading_claims ? '{key}' OR (jsonb_typeof(reading_claims->'{key}')='string' AND reading_claims->>'{key}' ~ '^[a-f0-9]{{64}}$'))"
        for key in PDF_KEYS
    )
    sql(f"""ALTER TABLE gmi.paired_followup_cases ADD CONSTRAINT paired_followup_reading_claims CHECK
        (reading_claims IS NULL OR (ordinal=99 AND jsonb_typeof(reading_claims)='object'
        AND reading_claims - ARRAY['valley_rebuild',{keys}]::text[]='{{}}'::jsonb
        AND (NOT reading_claims ? 'valley_rebuild' OR reading_claims->'valley_rebuild'='"claimed"'::jsonb)
        AND {content}))""")
    sql(
        "GRANT UPDATE(reading_claims) ON gmi.paired_followup_cases TO gmi_auth_function_owner"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

"""One three-hour accounting window for three pinned reports."""
# Literal predecessor SQL anchors also bind the migration to its verified profile.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import cohort_manifest as study
from game_market_intel.storage.postgresql import reviewed_reading_catalog as prior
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

CONTRACT = "gml-security-v97-cohort-study"
FIRST, LAST = study.NODES[0].ordinal, study.NODES[-1].ordinal


def original(sample: study.Sample) -> str:
    return f"""SELECT a.report_id FROM gmi.automatic_report_artifacts a
        JOIN gmi.automatic_reports saved USING(owner_user_id,report_id)
        WHERE a.owner_user_id=p_owner AND saved.lifecycle_state='active'
        AND encode(sha256(convert_to(a.report_id,'UTF8')),'hex')='{sample.report_hash}'
        AND a.artifact_kind='json' AND a.sha256='{sample.original}'"""


def control_definition(source: str) -> str:
    # Only the fixed batch's trusted operator supplies the three preview hashes.
    # Keep them independent of the manifest hash, and never renew an open window.
    for old, new in (
        (
            "first_case smallint; last_case smallint;",
            "cohort boolean := p_action IN ('open_cohort','read_cohort','stop_cohort'); roots text[];\n    first_case smallint; last_case smallint;",
        ),
        (
            "first_case := CASE WHEN tw_repair",
            f"first_case := CASE WHEN cohort THEN {FIRST} WHEN tw_repair",
        ),
        (
            "last_case := CASE WHEN tw_repair",
            f"last_case := CASE WHEN cohort THEN {LAST} WHEN tw_repair",
        ),
        ("OR tw_repair THEN", "OR tw_repair OR cohort THEN"),
        (
            "IF (p_action='open' AND (p_root IS NULL",
            f"""IF cohort AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^[a-f0-9]{{64}}(:[a-f0-9]{{64}}){{3}}$'
        THEN RAISE EXCEPTION 'Invalid three-report manifest'; END IF;
        roots:=string_to_array(p_root,':');
        IF roots[1] <> '{study.ROOT}' OR
            (SELECT count(DISTINCT v) FROM unnest(roots[2:4]) v)<>3
        THEN RAISE EXCEPTION 'Different receipt-preview roots'; END IF;
        p_root:=roots[1];
    END IF;
    IF (p_action='open' AND (p_root IS NULL""",
        ),
        (
            "owner_id<>p_owner OR edition_hash<>p_root OR stopped_at IS NOT NULL",
            f"owner_id<>p_owner OR edition_hash IS DISTINCT FROM (CASE WHEN cohort THEN roots[2+(ordinal-{FIRST})/6] ELSE p_root END) OR stopped_at IS NOT NULL",
        ),
    ):
        source = replace_once(source, old, new)
    if source.count("OR tw_repair)") != 2:
        raise ValueError("Different operator policy checks.")
    source = source.replace("OR tw_repair)", "OR tw_repair OR cohort)")
    nodes = [
        [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
        for n in study.NODES
    ]
    if (
        len(nodes) != 18
        or sum(n.reserve for n in study.NODES) != study.MAXIMUM_NANO_USD
    ):
        raise ValueError("Changed three-game accounting manifest.")
    owned = " AND ".join(f"EXISTS ({original(s)})" for s in study.SAMPLES)
    parents = ",".join(str(n.ordinal) for s in study.SAMPLES for n in s.shared)
    marker = "IF tw_repair THEN\n            IF p_root"
    return replace_once(
        source,
        marker,
        f"""IF cohort THEN
            IF EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL OR
               (reserved_at IS NOT NULL AND settled_at IS NULL AND released_at IS NULL))
               OR (SELECT count(*) FROM gmi.paired_followup_cases WHERE owner_id=p_owner
                   AND ordinal IN ({parents}) AND stopped_at IS NOT NULL AND settled_at IS NOT NULL
                   AND actual_units IS NOT NULL AND response_id IS NOT NULL AND verdict='usable')<>11
            THEN RAISE EXCEPTION 'Different shared history or open study risk'; END IF;
            previous_owner_setting:=current_setting('app.current_user_id',true);
            PERFORM set_config('app.current_user_id',p_owner::text,true);
            SELECT {owned} INTO original_visible;
            PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
            IF NOT original_visible THEN RAISE EXCEPTION 'Owned study originals unavailable'; END IF;
            INSERT INTO gmi.paired_followup_cases(ordinal,owner_id,operation_id,arm,purpose,language,
                output_cap,due_units,edition_hash,opened_at,deadline)
            SELECT (v->>0)::smallint,p_owner,(v->>1)::uuid,'candidate',v->>2,v->>3,
                (v->>4)::int,(v->>5)::bigint,roots[2+((v->>0)::int-{FIRST})/6],stamp,stamp+interval '3 hours'
                FROM jsonb_array_elements('{json.dumps(nodes)}'::jsonb) v;
        ELS{marker}""",
    )


def claim_definition(source: str) -> str:
    # Parent receipts stay within each original. The spending check covers the
    # entire cohort and a still-held reservation stops all three graphs.
    for alias, count in (("p.", 6), ("", 1)):
        marker = f"({alias}ordinal=72)=(r.ordinal=72)"
        if source.count(marker) != count:
            raise ValueError("Different predecessor fee partition.")
        same = f"({alias}ordinal>72)=(r.ordinal>72)"
        if alias:
            same += " AND (r.ordinal<73 OR (p.ordinal-73)/6=(r.ordinal-73)/6)"
        source = source.replace(marker, f"({marker} AND {same})")
    for old in (
        "r.ordinal IN (1,9,11,19,24,34,38,49,60,64,68,70,72)",
        "r.ordinal NOT IN (34,38,49,60,64,68,70,72)",
    ):
        source = replace_once(source, old, old[:-1] + ",73,79,85)")
    source = replace_once(
        source,
        "+due>(CASE WHEN r.ordinal=72 THEN",
        f"+due>(CASE WHEN r.ordinal>72 THEN {study.MAXIMUM_NANO_USD} WHEN r.ordinal=72 THEN",
    )
    branches = "\n    ELS".join(
        f"IF r.ordinal BETWEEN {s.start} AND {s.start + 5} THEN\n"
        f"        SELECT report_id INTO STRICT saved_report FROM ({original(s)}) owned;"
        for s in study.SAMPLES
    )
    source = replace_once(
        source, "IF r.ordinal>=49 THEN", branches + "\n    ELSIF r.ordinal>=49 THEN"
    )
    # Check only for new reserves/dispatch, after the idempotent retrieval branch.
    return replace_once(
        source,
        "IF r.stopped_at IS NOT NULL OR stamp<r.opened_at",
        f"""IF (r.ordinal BETWEEN {FIRST} AND {LAST} AND EXISTS (
        SELECT FROM gmi.paired_followup_cases p WHERE p.ordinal BETWEEN {FIRST} AND {LAST} AND p.ordinal<>r.ordinal
        AND p.reserved_at IS NOT NULL AND p.released_at IS NULL AND p.settled_at IS NULL))
        OR r.stopped_at IS NOT NULL OR stamp<r.opened_at""",
    )


def transitions(ordinal: str, successor: str) -> str:
    branches = []
    for sample in study.SAMPLES:
        n = sample.start
        for offset, following in (
            (0, (1, 3)),
            (1, (2,)),
            (2, (3,)),
            (3, (4,)),
            (4, (5,)),
        ):
            choices = ",".join(str(n + i) for i in following)
            branches.append(f"({ordinal}={n + offset} AND {successor} IN ({choices}))")
    return " OR ".join(branches)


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
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR " + transitions("r.ordinal", "p_next"),
    )
    # If all material is excluded the flow can end at first or independent review.
    close = "OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN"
    endings = ",".join(str(s.start + i) for s in study.SAMPLES for i in (0, 2, 5))
    receipt = replace_once(
        receipt,
        close,
        f"OR (p_verdict='usable' AND p_next IS NULL AND r.ordinal NOT IN ({endings}) AND r.ordinal NOT IN",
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
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint "
            "WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        ).all()
    }
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' "
        f"AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in study.NODES
    )
    bounds = "paired_followup_cases_ordinal_check"
    branch = "paired_followup_cases_check"
    price = "paired_followup_cases_check1"
    for name, expr in (
        (bounds, f"({checks[bounds]}) OR (ordinal BETWEEN {FIRST} AND {LAST})"),
        (
            branch,
            f"({checks[branch]}) OR (verdict='usable' AND ({transitions('ordinal', 'next_ordinal')}))",
        ),
        (price, f"(ordinal<{FIRST} AND ({checks[price]})) OR ({fixed})"),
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

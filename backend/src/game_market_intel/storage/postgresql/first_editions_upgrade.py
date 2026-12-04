"""SC106. Fixed first-edition operations and expiring, per-language deliveries."""

# ruff: noqa: E501
import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import cohort_manifest
from game_market_intel.research_reports.quality_pair import (
    first_edition_manifest as batch,
)
from game_market_intel.research_reports.quality_pair.graph import Node
from game_market_intel.storage.postgresql import remaining_finals_catalog as prior
from game_market_intel.storage.postgresql import scoped_reading_upgrade as reading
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

CONTRACT = "gml-security-v106-first-editions"
FINALS = ",".join(map(str, batch.FINALS))
STARTS = ",".join(str(s.start) for s in batch.SAMPLES)
LASTS = ",".join(str(s.start + 5) for s in batch.SAMPLES)


def _rows(nodes: tuple[Node, ...]) -> str:
    return json.dumps(
        [
            [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
            for n in nodes
        ]
    )


def _edges(ordinal: str, successor: str) -> str:
    return " OR ".join(
        f"({ordinal}={s.start + i} AND {successor} IN ({','.join(str(s.start + j) for j in following)}))"
        for s in batch.SAMPLES
        for i, following in ((0, (1, 3)), (1, (2,)), (2, (3,)), (3, (4,)), (4, (5,)))
    )


def control_definition(source: str) -> str:
    # Inherit SC97's ownership checks, exact saved originals and 11 paid parents.
    a = source.index("ELSIF cohort THEN\n")
    b = source.index("ELSIF tw_repair THEN\n", a)
    template = source[a:b]
    new = replace_once(template, "ELSIF cohort THEN", "ELSIF first_editions THEN")
    new = replace_once(new, _rows(cohort_manifest.NODES), _rows(batch.NODES))
    new = replace_once(new, "(v->>0)::int-73", "(v->>0)::int-127")
    source = replace_once(source, template, new + template)
    for before, after in (
        (
            "remaining boolean :=",
            "first_editions boolean := p_action IN ('open_first_editions','read_first_editions','stop_first_editions');\n    remaining boolean :=",
        ),
        (
            "first_case := CASE WHEN remaining",
            "first_case := CASE WHEN first_editions THEN 127 WHEN remaining",
        ),
        (
            "last_case := CASE WHEN remaining",
            "last_case := CASE WHEN first_editions THEN 144 WHEN remaining",
        ),
        (
            "OR scoped OR remaining THEN\n",
            "OR scoped OR remaining OR first_editions THEN\n",
        ),
        (
            "IF cohort AND p_action='open' THEN",
            "IF (cohort OR first_editions) AND p_action='open' THEN",
        ),
        (
            f"IF roots[1] <> '{cohort_manifest.ROOT}' OR",
            f"IF roots[1] <> (CASE WHEN first_editions THEN '{batch.ROOT}' ELSE '{cohort_manifest.ROOT}' END) OR",
        ),
        (
            "CASE WHEN remaining THEN roots[ordinal-117]",
            "CASE WHEN first_editions THEN roots[2+(ordinal-127)/6] WHEN remaining THEN roots[ordinal-117]",
        ),
        (
            "ELSIF p_action='stop' THEN\n        UPDATE gmi.paired_followup_cases SET stopped_at=",
            """ELSIF p_action='stop' THEN
        IF first_editions THEN
            UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims||jsonb_build_object('stopped',clock_timestamp())
            WHERE owner_id=p_owner AND ordinal BETWEEN first_case AND last_case AND reading_claims ? 'opened' AND NOT reading_claims ? 'stopped';
        END IF;
        UPDATE gmi.paired_followup_cases SET stopped_at=""",
        ),
    ):
        source = replace_once(source, before, after)
    return _replace_count(
        source,
        "OR scoped OR remaining)",
        "OR scoped OR remaining OR first_editions)",
        2,
    )


def claim_definition(source: str) -> str:
    # Preserve the same session, ownership, content digest and file receipts as
    # the existing two-arm reader. The clock starts with the paid window.
    start = source.index("    IF starts_with(p_lineage,'pair_read/') THEN")
    finish = source.index("\n    END IF;", start) + len("\n    END IF;")
    read = source[start:finish] + "\n"
    owned = " OR ".join(
        f"(r.ordinal BETWEEN {s.start + 3} AND {s.start + 5} AND EXISTS ({original(s)}))"
        for s in batch.SAMPLES
    )
    read = read.replace("pair_read/", "first_edition_read/").replace(
        reading.ORDINALS, FINALS
    )
    read = replace_once(read, reading.ORIGINAL, "(" + owned + ")")
    read = replace_once(
        read,
        reading.CLOSED,
        """r.stopped_at IS NULL AND clock_timestamp()<r.deadline
        AND r.settled_at IS NOT NULL AND r.released_at IS NULL AND r.verdict='usable'
        AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.parsed_sha256 IS NOT NULL""",
    )
    source = replace_once(source, "\nBEGIN\n", "\nBEGIN\n" + read)
    for s, previous in zip(batch.SAMPLES, cohort_manifest.SAMPLES, strict=True):
        old = f"r.ordinal BETWEEN {previous.start} AND {previous.start + 5} THEN\n        SELECT report_id INTO STRICT saved_report"
        source = replace_once(
            source,
            old,
            f"(r.ordinal BETWEEN {previous.start} AND {previous.start + 5} OR r.ordinal BETWEEN {s.start} AND {s.start + 5}) THEN\n        SELECT report_id INTO STRICT saved_report",
        )
    old = "(r.ordinal<111 OR p.ordinal=r.ordinal)"
    source = _replace_count(
        source,
        old,
        "(r.ordinal<111 OR p.ordinal=r.ordinal OR (r.ordinal>=127 AND p.ordinal>=127 AND (p.ordinal-127)/6=(r.ordinal-127)/6))",
        6,
    )
    for before, after in (
        (
            "(ordinal>=119)=(r.ordinal>=119)",
            "(ordinal>=119)=(r.ordinal>=119) AND (ordinal>=127)=(r.ordinal>=127)",
        ),
        (
            "CASE WHEN r.ordinal>=111 THEN 971152000",
            f"CASE WHEN r.ordinal>=127 THEN {batch.MAXIMUM_NANO_USD} WHEN r.ordinal>=111 THEN 971152000",
        ),
        ("119,120,121,122) AND p_hash", f"119,120,121,122,{STARTS}) AND p_hash"),
        ("119,120,121,122))) AND", f"119,120,121,122,{STARTS}))) AND"),
        (
            "r.ordinal IN (78,82,83,84,99) OR",
            f"(r.ordinal IN ({LASTS}) AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline AND ({reading.ACTIVE})) OR r.ordinal IN (78,82,83,84,99) OR",
        ),
        (
            "IF (r.ordinal>=106 AND EXISTS",
            """IF (r.ordinal IN (133,139) AND (SELECT count(*) FROM gmi.paired_followup_cases p
            WHERE p.owner_id=p_owner AND p.ordinal BETWEEN r.ordinal-3 AND r.ordinal-1
            AND p.reading_claims#>>'{candidate_pdf,file}' IS NOT NULL)<>3)
        OR (r.ordinal>=106 AND EXISTS""",
        ),
    ):
        source = replace_once(source, before, after)
    return source


def receipt_definition(source: str) -> str:
    endings = ",".join(str(s.start + i) for s in batch.SAMPLES for i in (0, 2, 5))
    source = replace_once(
        source,
        "AND r.ordinal NOT IN (94,96,99)",
        f"AND r.ordinal NOT IN ({endings}) AND r.ordinal NOT IN (94,96,99)",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR " + _edges("r.ordinal", "p_next"),
    )
    # Make delivery available only after all three first language finals
    # settled. An invalid or late output still takes the normal settlement path.
    marker = "settled_at=clock_timestamp() WHERE ordinal=r.ordinal;\n    RETURN true;"
    return replace_once(
        source,
        marker,
        f"""settled_at=clock_timestamp() WHERE ordinal=r.ordinal;
    IF r.ordinal IN ({LASTS}) AND p_verdict='usable' AND p_next IS NULL AND r.stopped_at IS NULL
       AND clock_timestamp()<r.deadline AND (SELECT count(*) FROM gmi.paired_followup_cases x
        WHERE x.owner_id=p_owner AND x.ordinal BETWEEN r.ordinal-2 AND r.ordinal AND x.verdict='usable'
        AND x.settled_at IS NOT NULL AND x.actual_units IS NOT NULL AND x.response_id IS NOT NULL
        AND x.released_at IS NULL AND x.stopped_at IS NULL AND x.deadline=r.deadline AND x.reading_claims IS NULL)=3 THEN
        UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',opened_at)
        WHERE owner_id=p_owner AND ordinal BETWEEN r.ordinal-2 AND r.ordinal;
    END IF;
    RETURN true;""",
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
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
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
        for name, expression in sql(
            "SELECT conname,pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND contype='c'"
        )
    }
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='candidate' AND purpose='{n.role}' AND language IS NOT DISTINCT FROM "
        + (f"'{n.language}'" if n.language else "NULL")
        + f" AND output_cap={n.output_cap} AND due_units={n.reserve})"
        for n in batch.NODES
    )
    bound, branch, price, access = (
        "paired_followup_cases_ordinal_check",
        "paired_followup_cases_check",
        "paired_followup_cases_check1",
        "paired_followup_reading_claims",
    )
    # Reuse the existing JSON shape without requiring the whole paid cohort to
    # stop after each game. Only the new nine language finals use this arm.
    access_template = checks[access]
    slots = tuple(
        f"{arm}_{kind}" for arm in ("candidate", "baseline") for kind in ("web", "pdf")
    )
    keys = ",".join(f"'{k}'" for k in ("opened", "stopped", *slots))
    shape = " AND ".join(
        [
            "jsonb_typeof(reading_claims)='object' AND reading_claims ? 'opened' AND octet_length(reading_claims::text)<=4096",
            f"reading_claims-ARRAY[{keys}]::text[]='{{}}'::jsonb",
            *(
                f"(NOT reading_claims ? '{k}' OR (jsonb_typeof(reading_claims->'{k}')='object' AND "
                f"(reading_claims->'{k}') ?& ARRAY['edition','binding','claimed'] AND "
                f"(reading_claims->'{k}')-ARRAY['edition','binding','claimed'{extra}]::text[]='{{}}'::jsonb AND "
                f"reading_claims#>>'{{{k},edition}}' ~ '^[0-9a-f]{{64}}$' AND reading_claims#>>'{{{k},binding}}' ~ '^[0-9a-f]{{64}}$'))"
                for k in slots
                for extra in [
                    ",'file','bytes','delivered'" if k.endswith("_pdf") else ""
                ]
            ),
        ]
    )
    expressions = {
        bound: f"({checks[bound]}) OR ordinal BETWEEN 127 AND 144",
        branch: f"(ordinal<127 AND ({checks[branch]})) OR (ordinal BETWEEN 127 AND 144 AND (next_ordinal IS NULL OR (verdict='usable' AND ({_edges('ordinal', 'next_ordinal')}))))",
        price: f"(ordinal<127 AND ({checks[price]})) OR ({fixed})",
        access: f"(ordinal<127 AND ({access_template})) OR (ordinal BETWEEN 127 AND 144 AND (reading_claims IS NULL OR (ordinal IN ({FINALS}) AND settled_at IS NOT NULL AND verdict='usable' AND {shape}) IS TRUE))",
    }
    for name, expression in expressions.items():
        sql(
            f"ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK ({expression})"
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

"""SC116. One rewrite and optional independent recheck per returned reading."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    after_final_manifest as trial,
)
from game_market_intel.storage.postgresql import blind_editions_catalog as prior
from game_market_intel.storage.postgresql import blind_editions_upgrade as first
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.factorio_synthesis_upgrade import (
    extend_checks,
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
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v116-after-final"
FINALS = "212,214,216,218"
STARTS = "211,213,215,217"
PINS = ",".join(f"({i},'{pin}')" for i, pin in trial.PINS.items())
PARENTS = f"""(SELECT count(*) FROM gmi.paired_followup_cases h
    JOIN (VALUES {PINS}) seal(n,digest) ON h.ordinal=seal.n
    WHERE h.owner_id=p_owner AND h.stopped_at IS NOT NULL AND h.invoked_at IS NOT NULL
    AND h.settled_at IS NOT NULL AND h.released_at IS NULL AND h.verdict='usable'
    AND h.actual_units IS NOT NULL AND h.response_id IS NOT NULL
    AND encode(sha256(convert_to(h.request_hash||':'||(h.receipt#>>'{{observation,response_sha256}}')||':'||h.parsed_sha256,'UTF8')),'hex')=seal.digest)=14"""


def control_definition(source: str) -> str:
    if sum(n.reserve for n in trial.NODES) != trial.MAXIMUM_NANO_USD:
        raise ValueError("Repair budget changed.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}','{n.language}',{n.output_cap},{n.reserve},roots[{2 + (n.ordinal - 211) // 2}],stamp,stamp+interval '3 hours')"
        for n in trial.NODES
    )
    pos = source.index("IF blind_pair THEN\n")
    end = source.index("ELSIF qualified THEN\n", pos)
    branch = (
        source[pos : source.index(" VALUES ", pos)]
        + " VALUES "
        + values
        + ";\n        ELS"
    )
    branch = replace_once(
        branch,
        "IF blind_pair THEN",
        f"""IF after_final THEN
            IF NOT ({PARENTS}) THEN RAISE EXCEPTION 'Different reviewed originals'; END IF;""",
    )
    for old, new in (
        (
            "blind_pair boolean :=",
            "after_final boolean := p_action IN ('open_after_final','read_after_final','stop_after_final');\n    blind_pair boolean :=",
        ),
        (
            "first_case := CASE WHEN blind_pair",
            "first_case := CASE WHEN after_final THEN 211 WHEN blind_pair",
        ),
        (
            "last_case := CASE WHEN blind_pair",
            "last_case := CASE WHEN after_final THEN 218 WHEN blind_pair",
        ),
        (
            "OR comparison OR qualified OR blind_pair THEN",
            "OR comparison OR qualified OR blind_pair OR after_final THEN",
        ),
        (
            "IF blind_pair AND p_action='open' THEN",
            f"""IF after_final AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{trial.ROOT}(:[0-9a-f]{{64}}){{4}}$' THEN RAISE EXCEPTION 'Different preview scope'; END IF;
        roots:=string_to_array(p_root,':');
        IF (SELECT count(DISTINCT v) FROM unnest(roots[2:5]) v)<>4 THEN RAISE EXCEPTION 'Repeated preview'; END IF;
        p_root:=roots[1];
    ELSIF blind_pair AND p_action='open' THEN""",
        ),
        (source[pos:end], branch + source[pos:end]),
        (
            "CASE WHEN blind_pair THEN roots",
            "CASE WHEN after_final THEN roots[2+(ordinal-211)/2] WHEN blind_pair THEN roots",
        ),
        (
            "OR farm_repair OR blind_pair THEN",
            "OR farm_repair OR blind_pair OR after_final THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR comparison OR qualified OR blind_pair)",
        "OR comparison OR qualified OR blind_pair OR after_final)",
        2,
    )


def claim_definition(source: str) -> str:
    start = source.index("    IF starts_with(p_lineage,'blind_edition_read/') THEN")
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    reader = replace_once(template, "blind_edition_read/", "after_final_read/")
    reader = _replace_count(reader, first.FINALS, FINALS, 2)
    reader = replace_once(
        reader, "fields[3] NOT IN ('baseline','candidate')", "fields[3] <> 'candidate'"
    )
    reader = replace_once(reader, "BETWEEN 198 AND 200", "=212")
    reader = replace_once(reader, "BETWEEN 206 AND 208", "IN (214,216,218)")
    source = replace_once(source, template, reader + "\n" + template)
    # Previews can only project the two original closed terminals. Paid work
    # and reader access have independent owner, session, deadline and grant gates.
    historic = f"""(r.ordinal IN (200,208) AND r.owner_id=p_owner AND r.stopped_at IS NOT NULL
        AND r.reading_claims ? 'stopped' AND ({PARENTS})
        AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=211)
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=211
                AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    for old, new in (
        (
            "ELSIF r.ordinal BETWEEN 195 AND 200 THEN",
            "ELSIF r.ordinal BETWEEN 195 AND 200 OR r.ordinal BETWEEN 211 AND 212 THEN",
        ),
        (
            "ELSIF r.ordinal BETWEEN 201 AND 208 THEN",
            "ELSIF r.ordinal BETWEEN 201 AND 208 OR r.ordinal BETWEEN 213 AND 218 THEN",
        ),
        (
            "(ordinal>=195)=(r.ordinal>=195)",
            "(ordinal>=195)=(r.ordinal>=195) AND (ordinal>=211)=(r.ordinal>=211)",
        ),
        (
            "CASE WHEN r.ordinal>=195 THEN",
            f"CASE WHEN r.ordinal>=211 THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal>=195 THEN",
        ),
        ("193,195,201) AND p_hash", f"193,195,201,{STARTS}) AND p_hash"),
        ("193,195,201))) AND", f"193,195,201,{STARTS}))) AND"),
        (
            "(r.ordinal IN (132,138,144,162,168,200,208) AND r.stopped_at",
            f"{historic} OR (r.ordinal IN (132,138,144,162,168,200,208,{FINALS}) AND r.stopped_at",
        ),
    ):
        source = replace_once(source, old, new)
    group = "(r.ordinal BETWEEN 201 AND 208 AND p.ordinal BETWEEN 201 AND 208)"
    return _replace_count(
        source,
        group,
        group
        + " OR (r.ordinal BETWEEN 211 AND 218 AND p.ordinal BETWEEN 211 AND 218 AND (p.ordinal-211)/2=(r.ordinal-211)/2)",
        6,
    )


def receipt_definition(source: str) -> str:
    # A complete withdrawal is terminal and earns no second dispatch or view.
    source = replace_once(
        source,
        "203,205,208) AND r.ordinal NOT",
        f"203,205,208,{STARTS},{FINALS}) AND r.ordinal NOT",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        f"(r.ordinal=9 AND p_next=10) OR (r.ordinal IN ({STARTS}) AND p_next=r.ordinal+1)",
    )
    anchor = "IF r.ordinal IN (132,138,144,162,168,200,208) AND p_verdict"
    return replace_once(
        source,
        anchor,
        f"""IF r.ordinal IN ({FINALS}) AND p_verdict='usable' AND p_next IS NULL
        AND r.stopped_at IS NULL AND clock_timestamp()<r.deadline THEN
        UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',opened_at)
        WHERE owner_id=p_owner AND ordinal=r.ordinal AND reading_claims IS NULL AND verdict='usable'
        AND actual_units IS NOT NULL AND settled_at IS NOT NULL AND released_at IS NULL;
    END IF;
    {anchor}""",
    )


def _reading_shape() -> str:
    shape = replace_once(first._reading_shape(), first.FINALS, FINALS)
    return f"({shape}) AND NOT coalesce(reading_claims ?| ARRAY['baseline_pdf','baseline_web'],false)"


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or risk reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        control_definition(body(c, CONTROL)),
        claim_definition(body(c, CLAIM)),
        receipt_definition(body(c, RECEIPT)),
        *(
            replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='{n.arm}' AND purpose='{n.role}' AND language='{n.language}' AND output_cap={n.output_cap} AND due_units={n.reserve} AND edition_hash ~ '^[0-9a-f]{{64}}$')"
        for n in trial.NODES
    )
    extend_checks(
        c,
        "paired_followup_cases",
        "ordinal BETWEEN 211 AND 218",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": f"next_ordinal IS NULL OR (verdict='usable' AND ordinal IN ({STARTS}) AND next_ordinal=ordinal+1)",
            "paired_followup_cases_check1": fixed,
            "paired_followup_reading_claims": _reading_shape(),
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

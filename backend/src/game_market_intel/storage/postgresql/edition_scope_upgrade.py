"""SC117. Recheck two remaining passages without reopening their original batches."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    edition_scope_manifest as trial,
)
from game_market_intel.storage.postgresql import after_final_catalog as prior
from game_market_intel.storage.postgresql import after_final_upgrade as previous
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

CONTRACT = "gml-security-v117-edition-scope"
FINALS = "224,226"
STARTS = "223,225"
PINS = previous.PINS + "," + ",".join(f"({i},'{pin}')" for i, pin in trial.PINS.items())
PARENTS = f"""(SELECT count(*) FROM gmi.paired_followup_cases h
    JOIN (VALUES {PINS}) seal(n,digest) ON h.ordinal=seal.n
    WHERE h.owner_id=p_owner AND h.stopped_at IS NOT NULL AND h.invoked_at IS NOT NULL
    AND h.settled_at IS NOT NULL AND h.released_at IS NULL AND h.verdict='usable'
    AND h.actual_units IS NOT NULL AND h.response_id IS NOT NULL
    AND encode(sha256(convert_to(h.request_hash||':'||(h.receipt#>>'{{observation,response_sha256}}')||':'||h.parsed_sha256,'UTF8')),'hex')=seal.digest)=18"""


def control_definition(source: str) -> str:
    if sum(n.reserve for n in trial.NODES) != trial.MAXIMUM_NANO_USD:
        raise ValueError("Repair budget changed.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}','{n.language}',{n.output_cap},{n.reserve},roots[{2 + (n.ordinal - 223) // 2}],stamp,stamp+interval '3 hours')"
        for n in trial.NODES
    )
    pos = source.index("IF after_final THEN\n")
    end = source.index("ELSIF blind_pair THEN\n", pos)
    branch = (
        source[pos : source.index(" VALUES ", pos)]
        + " VALUES "
        + values
        + ";\n        ELS"
    )
    branch = replace_once(branch, "IF after_final THEN", "IF edition_scope THEN")
    branch = replace_once(branch, previous.PARENTS, PARENTS)
    for old, new in (
        (
            "after_final boolean :=",
            "edition_scope boolean := p_action IN ('open_edition_scope','read_edition_scope','stop_edition_scope');\n    after_final boolean :=",
        ),
        (
            "first_case := CASE WHEN after_final",
            "first_case := CASE WHEN edition_scope THEN 223 WHEN after_final",
        ),
        (
            "last_case := CASE WHEN after_final",
            "last_case := CASE WHEN edition_scope THEN 226 WHEN after_final",
        ),
        (
            "OR comparison OR qualified OR blind_pair OR after_final THEN",
            "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope THEN",
        ),
        (
            "IF after_final AND p_action='open' THEN",
            f"""IF edition_scope AND p_action='open' THEN
        IF p_root IS NULL OR p_root !~ '^{trial.ROOT}(:[0-9a-f]{{64}}){{2}}$' THEN RAISE EXCEPTION 'Different preview scope'; END IF;
        roots:=string_to_array(p_root,':');
        IF (SELECT count(DISTINCT v) FROM unnest(roots[2:3]) v)<>2 THEN RAISE EXCEPTION 'Repeated preview'; END IF;
        p_root:=roots[1];
    ELSIF after_final AND p_action='open' THEN""",
        ),
        (source[pos:end], branch + source[pos:end]),
        (
            "CASE WHEN after_final THEN roots",
            "CASE WHEN edition_scope THEN roots[2+(ordinal-223)/2] WHEN after_final THEN roots",
        ),
        (
            "OR farm_repair OR blind_pair OR after_final THEN",
            "OR farm_repair OR blind_pair OR after_final OR edition_scope THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR comparison OR qualified OR blind_pair OR after_final)",
        "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope)",
        2,
    )


def claim_definition(source: str) -> str:
    # Both new terminals have the same title, owner and translation checks as
    # the corresponding prior terminal. Keep the old reading grants closed.
    start = source.index("    IF starts_with(p_lineage,'after_final_read/') THEN")
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    reader = replace_once(template, "after_final_read/", "edition_scope_read/")
    reader = _replace_count(reader, previous.FINALS, FINALS, 2)
    reader = replace_once(reader, "r.ordinal =212", "r.ordinal =224")
    reader = replace_once(reader, "r.ordinal IN (214,216,218)", "r.ordinal =226")
    source = replace_once(source, template, reader + "\n" + template)
    historic = f"""(r.ordinal IN (200,208,212,214) AND r.owner_id=p_owner AND r.stopped_at IS NOT NULL
        AND r.reading_claims ? 'stopped' AND ({PARENTS})
        AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=223)
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=223
                AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    anchor = (
        "(r.ordinal IN (132,138,144,162,168,200,208,212,214,216,218) AND r.stopped_at"
    )
    for old, new in (
        (
            "OR r.ordinal BETWEEN 211 AND 212 THEN",
            "OR r.ordinal BETWEEN 211 AND 212 OR r.ordinal BETWEEN 223 AND 224 THEN",
        ),
        (
            "OR r.ordinal BETWEEN 213 AND 218 THEN",
            "OR r.ordinal BETWEEN 213 AND 218 OR r.ordinal BETWEEN 225 AND 226 THEN",
        ),
        (
            "(ordinal>=211)=(r.ordinal>=211)",
            "(ordinal>=211)=(r.ordinal>=211) AND (ordinal>=223)=(r.ordinal>=223)",
        ),
        (
            "CASE WHEN r.ordinal>=211 THEN",
            f"CASE WHEN r.ordinal>=223 THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal>=211 THEN",
        ),
        ("215,217) AND p_hash", f"215,217,{STARTS}) AND p_hash"),
        ("215,217))) AND", f"215,217,{STARTS}))) AND"),
        (
            anchor,
            historic + " OR " + replace_once(anchor, "216,218)", f"216,218,{FINALS})"),
        ),
    ):
        source = replace_once(source, old, new)
    group = "(r.ordinal BETWEEN 211 AND 218 AND p.ordinal BETWEEN 211 AND 218 AND (p.ordinal-211)/2=(r.ordinal-211)/2)"
    return _replace_count(
        source,
        group,
        group
        + " OR (r.ordinal BETWEEN 223 AND 226 AND p.ordinal BETWEEN 223 AND 226 AND (p.ordinal-223)/2=(r.ordinal-223)/2)",
        6,
    )


def receipt_definition(source: str) -> str:
    source = replace_once(
        source,
        "214,216,218) AND r.ordinal NOT",
        f"214,216,218,{STARTS},{FINALS}) AND r.ordinal NOT",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        f"(r.ordinal=9 AND p_next=10) OR (r.ordinal IN ({STARTS}) AND p_next=r.ordinal+1)",
    )
    return replace_once(
        source,
        "IF r.ordinal IN (212,214,216,218) AND p_verdict",
        f"IF r.ordinal IN (212,214,216,218,{FINALS}) AND p_verdict",
    )


def _reading_shape() -> str:
    return replace_once(previous._reading_shape(), previous.FINALS, FINALS)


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
        "ordinal BETWEEN 223 AND 226",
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

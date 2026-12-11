"""SC118. Compare first deliveries with bounded prepublication correction."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import edition_scope_manifest
from game_market_intel.research_reports.quality_pair import (
    prepublication_manifest as trial,
)
from game_market_intel.storage.postgresql import after_final_upgrade as sealed
from game_market_intel.storage.postgresql import edition_scope_catalog as prior
from game_market_intel.storage.postgresql import edition_scope_upgrade as previous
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

CONTRACT = "gml-security-v118-first-delivery"
FINALS = ",".join(map(str, trial.FINALS))
STARTS = "229,238"
TERMINALS = ",".join(
    str(n.ordinal)
    for n in trial.NODES
    if n.ordinal >= trial.FIRST_LANGUAGE[trial.BY_ORDINAL[n.ordinal]] + 2
)


def edges(current: str, following: str) -> str:
    return " OR ".join(
        f"({current}={n.ordinal} AND {following} IN ({','.join(map(str, trial.following(n.ordinal)))}))"
        for n in trial.NODES
        if trial.following(n.ordinal)
    )


def control_definition(source: str) -> str:
    if sum(n.reserve for n in trial.NODES) != trial.MAXIMUM_NANO_USD:
        raise ValueError("First-delivery allowance changed.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}','{n.language}',{n.output_cap},{n.reserve},roots[{2 + (n.ordinal - 229) // 9}],stamp,stamp+interval '3 hours')"
        for n in trial.NODES
    )
    pos = source.index("IF edition_scope THEN\n")
    branch = source[pos : source.index(" VALUES ", pos)]
    branch = replace_once(branch, "IF edition_scope THEN", "IF before_delivery THEN")
    branch = replace_once(branch, previous.PARENTS, sealed.PARENTS)
    source = replace_once(
        source,
        "IF edition_scope THEN\n",
        branch + " VALUES " + values + ";\n        ELSIF edition_scope THEN\n",
    )
    left = source.index("IF edition_scope AND p_action='open' THEN")
    right = source.index("ELSIF after_final AND p_action='open' THEN", left)
    opening = source[left:right]
    new_opening = replace_once(
        replace_once(opening, "IF edition_scope", "IF before_delivery"),
        edition_scope_manifest.ROOT,
        trial.ROOT,
    )
    source = replace_once(source, opening, new_opening + "ELS" + opening)
    for old, new in (
        (
            "edition_scope boolean :=",
            "before_delivery boolean := p_action IN ('open_before_delivery','read_before_delivery','stop_before_delivery');\n    edition_scope boolean :=",
        ),
        (
            "first_case := CASE WHEN edition_scope",
            "first_case := CASE WHEN before_delivery THEN 229 WHEN edition_scope",
        ),
        (
            "last_case := CASE WHEN edition_scope",
            "last_case := CASE WHEN before_delivery THEN 246 WHEN edition_scope",
        ),
        (
            "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope THEN",
            "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope OR before_delivery THEN",
        ),
        (
            "CASE WHEN edition_scope THEN roots",
            "CASE WHEN before_delivery THEN roots[2+(ordinal-229)/9] WHEN edition_scope THEN roots",
        ),
        (
            "OR farm_repair OR blind_pair OR after_final OR edition_scope THEN",
            "OR farm_repair OR blind_pair OR after_final OR edition_scope OR before_delivery THEN",
        ),
    ):
        source = replace_once(source, old, new)
    return _replace_count(
        source,
        "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope)",
        "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope OR before_delivery)",
        2,
    )


def claim_definition(source: str) -> str:
    start = source.index("    IF starts_with(p_lineage,'edition_scope_read/') THEN")
    end = source.index("\n    END IF;", start) + len("\n    END IF;")
    template = source[start:end]
    reader = replace_once(template, "edition_scope_read/", "prepublication_read/")
    reader = _replace_count(reader, previous.FINALS, FINALS, 2)
    reader = replace_once(reader, "r.ordinal =224", "r.ordinal BETWEEN 229 AND 231")
    reader = replace_once(reader, "r.ordinal =226", "r.ordinal BETWEEN 238 AND 240")
    source = replace_once(source, template, reader + "\n" + template)
    anchor = "(r.ordinal IN (200,208,212,214) AND r.owner_id=p_owner"
    historic = f"""(r.ordinal IN (200,208) AND r.owner_id=p_owner AND r.stopped_at IS NOT NULL
        AND r.reading_claims ? 'stopped' AND ({sealed.PARENTS})
        AND (NOT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE ordinal=229)
            OR EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal=229
                AND x.stopped_at IS NULL AND clock_timestamp()>=x.opened_at AND clock_timestamp()<x.deadline)))"""
    group = "(r.ordinal BETWEEN 223 AND 226 AND p.ordinal BETWEEN 223 AND 226 AND (p.ordinal-223)/2=(r.ordinal-223)/2)"
    source = _replace_count(
        source,
        group,
        group
        + " OR (r.ordinal BETWEEN 229 AND 246 AND p.ordinal BETWEEN 229 AND 246 AND (p.ordinal-229)/9=(r.ordinal-229)/9)",
        6,
    )
    for old, new in (
        (anchor, historic + " OR " + anchor),
        (
            "OR r.ordinal BETWEEN 223 AND 224 THEN",
            "OR r.ordinal BETWEEN 223 AND 224 OR r.ordinal BETWEEN 229 AND 237 THEN",
        ),
        (
            "OR r.ordinal BETWEEN 225 AND 226 THEN",
            "OR r.ordinal BETWEEN 225 AND 226 OR r.ordinal BETWEEN 238 AND 246 THEN",
        ),
        (
            "(ordinal>=223)=(r.ordinal>=223)",
            "(ordinal>=223)=(r.ordinal>=223) AND (ordinal>=229)=(r.ordinal>=229)",
        ),
        (
            "CASE WHEN r.ordinal>=223 THEN",
            f"CASE WHEN r.ordinal>=229 THEN {trial.MAXIMUM_NANO_USD} WHEN r.ordinal>=223 THEN",
        ),
        ("223,225) AND p_hash", f"223,225,{STARTS}) AND p_hash"),
        ("223,225))) AND", f"223,225,{STARTS}))) AND"),
    ):
        source = replace_once(source, old, new)
    return source


def receipt_definition(source: str) -> str:
    source = replace_once(
        source,
        "223,225,224,226) AND r.ordinal NOT",
        f"223,225,224,226,{TERMINALS}) AND r.ordinal NOT",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR " + edges("r.ordinal", "p_next"),
    )
    anchor = "IF r.ordinal IN (212,214,216,218,224,226) AND p_verdict"
    # Reading claims belong to the three first-final rows. They are unlocked
    # together only at the end of the actual correction path for this report.
    grant = f"""IF r.ordinal IN ({TERMINALS}) AND p_verdict='usable' AND p_next IS NULL AND r.stopped_at IS NULL
        AND clock_timestamp()<r.deadline AND (SELECT count(*) FROM gmi.paired_followup_cases x
          WHERE x.owner_id=r.owner_id AND x.ordinal BETWEEN 229+9*((r.ordinal-229)/9) AND 231+9*((r.ordinal-229)/9)
          AND x.deadline=r.deadline AND x.stopped_at IS NULL AND x.reading_claims IS NULL
          AND x.settled_at IS NOT NULL AND x.released_at IS NULL AND x.actual_units IS NOT NULL
          AND x.verdict='usable' AND x.response_id IS NOT NULL AND x.parsed_sha256 IS NOT NULL)=3 THEN
        UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',opened_at)
          WHERE owner_id=r.owner_id AND ordinal BETWEEN 229+9*((r.ordinal-229)/9) AND 231+9*((r.ordinal-229)/9);
    END IF;
    """
    return replace_once(source, anchor, grant + anchor)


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
        "ordinal BETWEEN 229 AND 246",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": f"next_ordinal IS NULL OR (verdict='usable' AND ({edges('ordinal', 'next_ordinal')}))",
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

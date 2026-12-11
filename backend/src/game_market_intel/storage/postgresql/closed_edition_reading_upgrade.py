"""Deliver one closed first-edition comparison on its existing receipts."""

# The installed predecessor definitions and their permission predicates are matched exactly.
# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    prepublication_manifest as batch,
)
from game_market_intel.research_reports.quality_pair import scoped_passage_finals
from game_market_intel.storage.postgresql import (
    prepublication_history_catalog as previous,
)
from game_market_intel.storage.postgresql import prepublication_upgrade as first
from game_market_intel.storage.postgresql import scoped_reading_upgrade as scoped
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.after_final_upgrade import PARENTS
from game_market_intel.storage.postgresql.blind_editions_upgrade import owned
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import CLAIM, CONTROL
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)
from game_market_intel.storage.postgresql.valley_redelivery_upgrade import (
    OWNER_HASH,
    POLICY,
)

CONTRACT = "gml-security-v120-closed-edition-reading"
LANGUAGES = "229,230,231"
ORIGINAL = f"EXISTS ({owned(batch.REDELIVERY_SAMPLE)})"
ACTIVE = scoped.ACTIVE.replace("reading_claims", "replacement_reading")
# The hash input contains only integer ordinals, UUIDs, ASCII tokens and null.
# Separators are the only difference between jsonb's text and compact canonical JSON.
CHAIN = f"""(SELECT count(*)=9 AND count(DISTINCT x.response_id)=9
    AND count(DISTINCT x.opened_at)=1 AND count(DISTINCT x.deadline)=1
    AND sum(x.actual_units)=28417575
    AND encode(sha256(convert_to(replace(jsonb_agg(jsonb_build_array(
        x.ordinal,x.operation_id::text,x.request_hash,x.receipt#>>'{{observation,response_sha256}}',
        x.parsed_sha256,x.verdict,x.next_ordinal) ORDER BY x.ordinal)::text,', ',','),'UTF8')),'hex')='{batch.REDELIVERY_CHAIN}'
    FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal BETWEEN 229 AND 237
    AND x.invoked_at IS NOT NULL AND x.stopped_at IS NOT NULL AND x.settled_at IS NOT NULL
    AND x.released_at IS NULL AND x.actual_units IS NOT NULL AND x.verdict='usable')"""
CLOSED = f"""r.stopped_at IS NOT NULL AND r.reading_claims ?& ARRAY['opened','stopped']
    AND r.reading_claims-ARRAY['opened','stopped']::text[]='{{}}'::jsonb AND {CHAIN}"""


def _branch(source: str, start: str) -> str:
    pos = source.index(start)
    end = "\n    END IF;"
    return source[pos : source.index(end, pos) + len(end)]


def _restricted_branch(template: str, ordinal_occurrences: int) -> str:
    result = template.replace("reading_claims", "replacement_reading")
    result = _replace_count(result, scoped.ORDINALS, LANGUAGES, ordinal_occurrences)
    result = replace_once(result, scoped.ORIGINAL, ORIGINAL)
    return replace_once(result, scoped.CLOSED, CLOSED)


def control_definition(source: str) -> str:
    original = _branch(source, "IF p_action IN ('open_scoped_reading',")
    grant = _restricted_branch(original, 6).replace(
        "_scoped_reading'", "_closed_editions'"
    )
    grant = replace_once(grant, scoped_passage_finals.ROOT, batch.REDELIVERY_CHAIN)
    grant = replace_once(grant, ")<>4", ")<>3")
    return replace_once(source, original, grant + "\n    " + original)


def claim_definition(source: str) -> str:
    original = _branch(source, "IF starts_with(p_lineage,'pair_read/') THEN")
    grant = _restricted_branch(original, 2)
    grant = replace_once(
        grant, "fields[3] NOT IN ('baseline','candidate')", "fields[3]<>'candidate'"
    )
    grant = replace_once(
        grant,
        "starts_with(p_lineage,'pair_read/')",
        f"""starts_with(p_lineage,'prepublication_read/')
      AND EXISTS (SELECT FROM gmi.paired_followup_cases x WHERE x.operation_id=p_op AND x.owner_id=p_owner
          AND x.ordinal IN ({LANGUAGES}) AND x.stopped_at IS NOT NULL)""",
    )
    source = replace_once(source, "\nBEGIN\n", "\nBEGIN\n    " + grant + "\n")
    active = ACTIVE.replace("r.replacement_reading", "delivery.replacement_reading")
    history = f"""(r.owner_id=p_owner AND encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')='{OWNER_HASH}'
        AND r.stopped_at IS NOT NULL AND r.verdict='usable' AND r.response_id IS NOT NULL
        AND ((r.ordinal=200 AND r.reading_claims ? 'stopped' AND ({PARENTS})) OR r.ordinal=237)
        AND gmi.password_saved_read_guard(p_owner) IS TRUE AND gmi.designated_test_account(p_owner) IS TRUE
        AND {POLICY} AND {ORIGINAL} AND {CHAIN}
        AND EXISTS (SELECT FROM gmi.paired_followup_cases delivery WHERE delivery.owner_id=p_owner
            AND delivery.ordinal=229 AND ({active})))"""
    anchor = "RETURN (CASE WHEN ((r.ordinal BETWEEN 231 AND 246"
    return replace_once(
        source,
        anchor,
        "RETURN (CASE WHEN (" + history + " OR (r.ordinal BETWEEN 231 AND 246",
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    previous.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (
        QUIESCENT,
        BOUND_WORK,
        PRODUCTS_QUIESCENT,
        QUEUE_QUIESCENT,
    ):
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
        *(
            replace_once(body(c, sig), previous.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    shape = replace_once(first._reading_shape(), first.FINALS, LANGUAGES).replace(
        "reading_claims", "replacement_reading"
    )
    sql(f"""ALTER TABLE gmi.paired_followup_cases ADD COLUMN replacement_reading jsonb
        CONSTRAINT closed_edition_delivery CHECK (replacement_reading IS NULL OR
        (({shape}) AND stopped_at IS NOT NULL AND reading_claims ? 'stopped'
        AND NOT replacement_reading ?| ARRAY['baseline_web','baseline_pdf']) IS TRUE)""")
    sql(
        "GRANT UPDATE(replacement_reading) ON gmi.paired_followup_cases TO gmi_auth_function_owner"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

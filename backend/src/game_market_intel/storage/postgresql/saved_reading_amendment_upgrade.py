"""Admit two account-bound follow-up operations on a settled Chinese edition."""

# Previous functions are matched literally; their old accounting and grants stay in place.
# ruff: noqa: E501
from collections.abc import Callable

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import hike_reading_repair as batch
from game_market_intel.research_reports.quality_pair.blind_manifest import CITIES, HIKE
from game_market_intel.research_reports.quality_pair.graph import Node
from game_market_intel.storage.postgresql import closed_edition_reading_catalog as prior
from game_market_intel.storage.postgresql import (
    closed_edition_reading_upgrade as closed,
)
from game_market_intel.storage.postgresql import edition_scope_upgrade as scope
from game_market_intel.storage.postgresql import prepublication_upgrade as first
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.after_final_upgrade import (
    PARENTS as SEALED_PARENTS,
)
from game_market_intel.storage.postgresql.blind_editions_upgrade import owned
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

CONTRACT = "gml-security-v121-saved-reading-amendment"
SLOTS = "249,250"
BUDGET = 497_864_000
ACTIVE = f"""EXISTS (SELECT FROM gmi.paired_followup_cases g WHERE g.ordinal=249
    AND g.owner_id=p_owner AND g.edition_hash='{batch.ROOT}' AND g.stopped_at IS NULL
    AND clock_timestamp()>=g.opened_at AND clock_timestamp()<g.deadline)"""
DONORS = f"""(SELECT count(*)=2 AND count(DISTINCT d.response_id)=2 FROM gmi.paired_followup_cases d
    JOIN (VALUES (223,'{batch.DONOR_PINS[0]}'),(224,'{batch.DONOR_PINS[1]}')) seal(n,digest)
      ON d.ordinal=seal.n WHERE d.owner_id=p_owner AND d.stopped_at IS NOT NULL AND d.invoked_at IS NOT NULL
    AND d.settled_at IS NOT NULL AND d.actual_units IS NOT NULL AND d.released_at IS NULL AND d.verdict='usable'
    AND encode(sha256(convert_to(d.request_hash||':'||(d.receipt#>>'{{observation,response_sha256}}')||':'||d.parsed_sha256,'UTF8')),'hex')=seal.digest)"""


def control_definition(source: str) -> str:
    if sum(n.reserve for n in batch.NODES) != BUDGET:
        raise ValueError("Reading amendment cost changed.")
    values = ",\n".join(
        f"({n.ordinal},p_owner,'{n.operation}'::uuid,'{n.arm}','{n.role}','{n.language}',{n.output_cap},{n.reserve},p_root,stamp,stamp+interval '3 hours')"
        for n in batch.NODES
    )
    start = source.index("IF before_delivery THEN\n")
    opening = source[start : source.index(" VALUES ", start)]
    opening = replace_once(opening, "IF before_delivery THEN", "IF hike_amendment THEN")
    opening = replace_once(
        opening,
        SEALED_PARENTS,
        f"({scope.PARENTS}) AND {closed.CHAIN} AND {DONORS}",
    )
    opening = replace_once(
        opening,
        " AND EXISTS (" + owned(CITIES) + ") INTO original_visible",
        " INTO original_visible",
    )
    opening = replace_once(
        opening,
        "(reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')",
        "(reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR (replacement_reading ? 'opened' AND NOT replacement_reading ? 'stopped')",
    )
    # The operator opens a bounded preview and binds its digest before the website can reserve.
    # Both writes have the same original deadline. Neither operation reserves money.
    for old, new in (
        (
            "before_delivery boolean :=",
            "hike_amendment boolean := p_action IN ('open_hike_amendment','bind_hike_amendment','read_hike_amendment','stop_hike_amendment');\n    before_delivery boolean :=",
        ),
        (
            "first_case := CASE WHEN before_delivery",
            "first_case := CASE WHEN hike_amendment THEN 249 WHEN before_delivery",
        ),
        (
            "last_case := CASE WHEN before_delivery",
            "last_case := CASE WHEN hike_amendment THEN 250 WHEN before_delivery",
        ),
        (
            "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope OR before_delivery THEN",
            "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope OR before_delivery OR hike_amendment THEN",
        ),
        (
            "OR farm_repair OR blind_pair OR after_final OR edition_scope OR before_delivery THEN",
            "OR farm_repair OR blind_pair OR after_final OR edition_scope OR before_delivery OR hike_amendment THEN",
        ),
        (
            "OR p_action IS NULL OR p_action NOT IN ('open','stop','read')",
            "OR p_action IS NULL OR (p_action NOT IN ('open','stop','read') AND NOT (hike_amendment AND p_action='bind'))",
        ),
        (
            "IF before_delivery AND p_action='open' THEN",
            f"IF hike_amendment AND p_action='open' AND p_root IS DISTINCT FROM '{batch.ROOT}' THEN RAISE EXCEPTION 'Different reading amendment'; END IF;\n    IF before_delivery AND p_action='open' THEN",
        ),
        (
            "(p_action<>'open' AND p_root IS NOT NULL)",
            "(p_action='bind' AND (p_root IS NULL OR p_root !~ '^[0-9a-f]{64}$')) OR (p_action NOT IN ('open','bind') AND p_root IS NOT NULL)",
        ),
        (
            "IF p_action='open' AND NOT EXISTS(",
            f"""IF hike_amendment AND p_action='bind' THEN
        UPDATE gmi.paired_followup_cases SET request_hash=p_root,lineage=encode(sha256(convert_to('[]','UTF8')),'hex')
          WHERE ordinal=249 AND owner_id=p_owner AND edition_hash='{batch.ROOT}'
          AND stopped_at IS NULL AND reserved_at IS NULL AND request_hash IS NULL AND lineage IS NULL
          AND clock_timestamp()>=opened_at AND clock_timestamp()<deadline;
        IF NOT FOUND THEN RAISE EXCEPTION 'Reading amendment is closed or already bound'; END IF;
    ELSIF p_action='open' AND NOT EXISTS(""",
        ),
        (
            "IF before_delivery THEN\n",
            opening + " VALUES " + values + ";\n        ELSIF before_delivery THEN\n",
        ),
    ):
        source = replace_once(source, old, new)
    guard = "OR comparison OR qualified OR blind_pair OR after_final OR edition_scope OR before_delivery)"
    return _replace_count(source, guard, guard[:-1] + " OR hike_amendment)", 2)


def claim_definition(source: str) -> str:
    reader = closed._branch(
        source, "    IF starts_with(p_lineage,'edition_scope_read/') THEN"
    )
    new_reader = replace_once(reader, "edition_scope_read/", "hike_amendment_read/")
    new_reader = _replace_count(new_reader, scope.FINALS, SLOTS, 2)
    old_titles = f"((r.ordinal =224 AND EXISTS ({owned(HIKE)})) OR (r.ordinal =226 AND EXISTS ({owned(CITIES)})))"
    new_reader = replace_once(new_reader, old_titles, f"EXISTS ({owned(HIKE)})")
    source = replace_once(source, reader, new_reader + "\n" + reader)
    original = "(r.ordinal IN (200,208,212,214) AND r.owner_id=p_owner"
    history = f"""(r.owner_id=p_owner AND {ACTIVE} AND (
        (r.ordinal IN (200,212,224,237) AND r.stopped_at IS NOT NULL AND r.invoked_at IS NOT NULL
          AND r.verdict='usable' AND r.response_id IS NOT NULL AND r.released_at IS NULL
          AND ({scope.PARENTS}) AND {DONORS} AND {closed.CHAIN})
        OR (r.ordinal=250 AND r.stopped_at IS NULL AND r.reading_claims ? 'opened'
          AND NOT r.reading_claims ? 'stopped' AND clock_timestamp()<r.deadline
          AND r.verdict='usable' AND r.next_ordinal IS NULL AND r.released_at IS NULL)))"""
    for old, new in (
        (original, history + " OR " + original),
        (
            "OR r.ordinal BETWEEN 229 AND 237 THEN",
            "OR r.ordinal BETWEEN 229 AND 237 OR r.ordinal BETWEEN 249 AND 250 THEN",
        ),
        (
            "(ordinal>=229)=(r.ordinal>=229)",
            "(ordinal>=229)=(r.ordinal>=229) AND (ordinal>=249)=(r.ordinal>=249)",
        ),
        (
            "CASE WHEN r.ordinal>=229 THEN",
            f"CASE WHEN r.ordinal>=249 THEN {BUDGET} WHEN r.ordinal>=229 THEN",
        ),
        ("229,238))) AND", "229,238,249))) AND"),
        (
            "OR (r.request_hash IS NOT NULL AND (r.request_hash<>p_hash",
            "OR (r.ordinal=249 AND r.request_hash IS NULL) OR (r.request_hash IS NOT NULL AND (r.request_hash<>p_hash",
        ),
    ):
        source = replace_once(source, old, new)
    group = "(r.ordinal BETWEEN 229 AND 246 AND p.ordinal BETWEEN 229 AND 246 AND (p.ordinal-229)/9=(r.ordinal-229)/9)"
    return _replace_count(
        source,
        group,
        group + " OR (r.ordinal BETWEEN 249 AND 250 AND p.ordinal BETWEEN 249 AND 250)",
        6,
    )


def receipt_definition(source: str) -> str:
    source = replace_once(
        source,
        f"224,226,{first.TERMINALS}) AND r.ordinal NOT",
        f"224,226,{first.TERMINALS},250) AND r.ordinal NOT",
    )
    source = replace_once(
        source,
        "(r.ordinal=9 AND p_next=10)",
        "(r.ordinal=9 AND p_next=10) OR (r.ordinal=249 AND p_next=250)",
    )
    previous = "IF r.ordinal IN (212,214,216,218,224,226) AND p_verdict"
    return replace_once(
        source,
        previous,
        """IF r.ordinal=250 AND p_verdict='usable' AND p_next IS NULL AND r.stopped_at IS NULL
        AND clock_timestamp()<r.deadline AND (SELECT count(*) FROM gmi.paired_followup_cases x
            WHERE x.owner_id=r.owner_id AND x.ordinal IN (249,250) AND x.opened_at=r.opened_at AND x.deadline=r.deadline
              AND x.stopped_at IS NULL AND x.settled_at IS NOT NULL AND x.released_at IS NULL AND x.verdict='usable'
              AND x.actual_units IS NOT NULL AND x.response_id IS NOT NULL AND x.parsed_sha256 IS NOT NULL
              AND x.reading_claims IS NULL)=2 THEN
        UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',opened_at)
            WHERE owner_id=r.owner_id AND ordinal IN (249,250);
    END IF;
    """
        + previous,
    )


def install(c: Connection) -> None:
    install_pair(
        c,
        prior.admit_catalog,
        prior.CONTRACT,
        CONTRACT,
        batch.NODES,
        batch.ROOT,
        control_definition,
        claim_definition,
        receipt_definition,
    )


def install_pair(
    c: Connection,
    admit_previous: Callable[[Connection], None],
    previous_contract: str,
    contract: str,
    nodes: tuple[Node, Node],
    root: str,
    control: Callable[[str], str],
    claim: Callable[[str], str],
    receipt: Callable[[str], str],
) -> None:
    first_case, last_case = (n.ordinal for n in nodes)
    slots = f"{first_case},{last_case}"
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_previous(c)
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
    if sql("""SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE
        (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR
        (replacement_reading ? 'opened' AND NOT replacement_reading ? 'stopped'))""").scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        control(body(c, CONTROL)),
        claim(body(c, CLAIM)),
        receipt(body(c, RECEIPT)),
        *(
            replace_once(body(c, sig), previous_contract, contract)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    fixed = " OR ".join(
        f"(ordinal={n.ordinal} AND operation_id='{n.operation}'::uuid AND arm='{n.arm}' AND purpose='{n.role}' AND language='{n.language}' AND output_cap={n.output_cap} AND due_units={n.reserve} AND edition_hash='{root}')"
        for n in nodes
    )
    extend_checks(
        c,
        "paired_followup_cases",
        f"ordinal BETWEEN {first_case} AND {last_case}",
        {
            "paired_followup_cases_ordinal_check": "true",
            "paired_followup_cases_check": f"next_ordinal IS NULL OR (ordinal={first_case} AND verdict='usable' AND next_ordinal={last_case})",
            "paired_followup_cases_check1": fixed,
            "paired_followup_reading_claims": replace_once(
                scope._reading_shape(), scope.FINALS, slots
            ),
        },
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")

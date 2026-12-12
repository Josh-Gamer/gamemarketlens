"""Register a separate pair only after the earlier preview closed without a reservation."""

# Database function fragments are matched against the admitted predecessor.
# ruff: noqa: E501
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import hike_reading_repair as batch
from game_market_intel.storage.postgresql import (
    saved_reading_amendment_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    saved_reading_amendment_upgrade as amendment,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v122-reading-continuation"
UNUSED = f"""(SELECT count(*)=2 AND count(DISTINCT x.opened_at)=1 AND count(DISTINCT x.deadline)=1
    FROM gmi.paired_followup_cases x WHERE x.ordinal IN (249,250) AND x.owner_id=p_owner
      AND x.edition_hash='{batch.ROOT}' AND x.stopped_at IS NOT NULL
      AND x.request_hash IS NULL AND x.lineage IS NULL AND x.reserved_at IS NULL
      AND x.invoked_at IS NULL AND x.response_id IS NULL AND x.actual_units IS NULL
      AND x.released_at IS NULL AND x.settled_at IS NULL AND x.receipt IS NULL
      AND x.verdict IS NULL AND x.next_ordinal IS NULL AND x.reading_claims IS NULL)"""


def control_definition(source: str) -> str:
    old_root = f"'{batch.ROOT}'"
    window_root = (
        f"(CASE WHEN continuation THEN '{batch.CONTINUATION_ROOT}' ELSE {old_root} END)"
    )
    for old, new in (
        (
            "hike_amendment boolean := p_action IN",
            """continuation boolean := p_action IN ('open_hike_continuation','bind_hike_continuation','read_hike_continuation','stop_hike_continuation');
    hike_amendment boolean := continuation OR p_action IN""",
        ),
        (
            "WHEN hike_amendment THEN 249",
            "WHEN continuation THEN 252 WHEN hike_amendment THEN 249",
        ),
        (
            "WHEN hike_amendment THEN 250",
            "WHEN continuation THEN 253 WHEN hike_amendment THEN 250",
        ),
        (
            f"p_root IS DISTINCT FROM {old_root}",
            f"p_root IS DISTINCT FROM {window_root}",
        ),
        (
            f"WHERE ordinal=249 AND owner_id=p_owner AND edition_hash={old_root}",
            f"WHERE ordinal=first_case AND owner_id=p_owner AND edition_hash={window_root}",
        ),
        (
            "        IF hike_amendment THEN\n",
            f"""        IF continuation AND NOT {UNUSED} THEN
            RAISE EXCEPTION 'The original preview did not close unused';
        END IF;
        IF hike_amendment THEN\n""",
        ),
    ):
        source = replace_once(source, old, new)
    for ordinal, case, first, second in zip(
        (249, 250),
        ("first_case", "last_case"),
        batch.NODES,
        batch.CONTINUATION,
        strict=True,
    ):
        source = replace_once(
            source,
            f"({ordinal},p_owner,'{first.operation}'::uuid",
            f"({case},p_owner,(CASE WHEN continuation THEN '{second.operation}' ELSE '{first.operation}' END)::uuid",
        )
    return source


def claim_definition(source: str) -> str:
    # A terminal may only be replayed while its own window remains open.
    active = amendment.ACTIVE.replace(
        f"g.ordinal=249\n    AND g.owner_id=p_owner AND g.edition_hash='{batch.ROOT}'",
        f"""g.owner_id=p_owner AND ((g.ordinal=249 AND r.ordinal<>253 AND g.edition_hash='{batch.ROOT}')
        OR (g.ordinal=252 AND r.ordinal<>250 AND g.edition_hash='{batch.CONTINUATION_ROOT}'))""",
    )
    if active == amendment.ACTIVE:
        raise ValueError("Expected the preceding reading-window check.")
    source = replace_once(source, amendment.ACTIVE, active)
    for old, new in (
        (
            "OR (r.ordinal=250 AND r.stopped_at IS NULL",
            "OR (r.ordinal IN (250,253) AND r.stopped_at IS NULL",
        ),
        (
            "OR r.ordinal BETWEEN 249 AND 250 THEN",
            "OR r.ordinal IN (249,250,252,253) THEN",
        ),
        (
            "OR (r.ordinal=249 AND r.request_hash IS NULL)",
            "OR (r.ordinal IN (249,252) AND r.request_hash IS NULL)",
        ),
        ("229,238,249))) AND", "229,238,249,252))) AND"),
        (
            "(ordinal>=249)=(r.ordinal>=249)",
            "(ordinal>=249)=(r.ordinal>=249) AND (ordinal>=252)=(r.ordinal>=252)",
        ),
    ):
        source = replace_once(source, old, new)
    source = _replace_count(
        source,
        "AND operation_id=p_op AND ordinal IN (249,250)",
        "AND operation_id=p_op AND ordinal IN (249,250,252,253)",
        2,
    )
    group = "(r.ordinal BETWEEN 249 AND 250 AND p.ordinal BETWEEN 249 AND 250)"
    return _replace_count(
        source,
        group,
        group + " OR (r.ordinal BETWEEN 252 AND 253 AND p.ordinal BETWEEN 252 AND 253)",
        6,
    )


def receipt_definition(source: str) -> str:
    for old, new in (
        (",246,250) AND r.ordinal NOT", ",246,250,253) AND r.ordinal NOT"),
        (
            "(r.ordinal=249 AND p_next=250)",
            "(r.ordinal=249 AND p_next=250) OR (r.ordinal=252 AND p_next=253)",
        ),
        (
            "IF r.ordinal=250 AND p_verdict='usable'",
            "IF r.ordinal IN (250,253) AND p_verdict='usable'",
        ),
        (
            "x.ordinal IN (249,250) AND x.opened_at=r.opened_at",
            "x.ordinal BETWEEN r.ordinal-1 AND r.ordinal AND x.opened_at=r.opened_at",
        ),
        (
            "WHERE owner_id=r.owner_id AND ordinal IN (249,250);",
            "WHERE owner_id=r.owner_id AND ordinal BETWEEN r.ordinal-1 AND r.ordinal;",
        ),
    ):
        source = replace_once(source, old, new)
    return source


def install(connection: Connection) -> None:
    amendment.install_pair(
        connection,
        prior.admit_catalog,
        prior.CONTRACT,
        CONTRACT,
        batch.CONTINUATION,
        batch.CONTINUATION_ROOT,
        control_definition,
        claim_definition,
        receipt_definition,
    )

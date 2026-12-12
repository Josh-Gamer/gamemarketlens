"""One reviewed successor for a pair of unused, unbound reading previews."""

# Match the exact preceding PostgreSQL function definitions.
# ruff: noqa: E501
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import hike_reading_repair as batch
from game_market_intel.storage.postgresql import (
    reading_continuation_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    reading_continuation_upgrade as continuation,
)
from game_market_intel.storage.postgresql import (
    saved_reading_amendment_upgrade as amendment,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v123-verified-reading"


def control_definition(source: str) -> str:
    # Keep the original unused-pair guard and require both successor rows
    # to have closed without even binding a request.
    unused = replace_once(continuation.UNUSED, "(249,250)", "(252,253)")
    unused = replace_once(unused, batch.ROOT, batch.CONTINUATION_ROOT)
    for old, new in (
        (
            "continuation boolean := p_action IN",
            """verified_pair boolean := p_action IN ('open_hike_verified','bind_hike_verified','read_hike_verified','stop_hike_verified');
    continuation boolean := verified_pair OR p_action IN""",
        ),
        (
            "WHEN continuation THEN 252",
            "WHEN verified_pair THEN 255 WHEN continuation THEN 252",
        ),
        (
            "WHEN continuation THEN 253",
            "WHEN verified_pair THEN 256 WHEN continuation THEN 253",
        ),
        (
            "IF hike_amendment AND p_action='bind' THEN",
            f"""IF verified_pair AND p_action='bind' AND p_root IS DISTINCT FROM '{batch.VERIFIED_REQUEST}' THEN
        RAISE EXCEPTION 'Different verified reading request';
    END IF;
    IF hike_amendment AND p_action='bind' THEN""",
        ),
        (
            "IF continuation AND NOT ",
            f"""IF verified_pair AND NOT {unused} THEN
            RAISE EXCEPTION 'The continuation must close unused';
        END IF;
        IF continuation AND NOT """,
        ),
    ):
        source = replace_once(source, old, new)
    for old_id, new_id in zip(
        (batch.CONTINUATION_ROOT, *(str(n.operation) for n in batch.CONTINUATION)),
        (batch.VERIFIED_ROOT, *(str(n.operation) for n in batch.VERIFIED)),
        strict=True,
    ):
        old = f"WHEN continuation THEN '{old_id}'"
        source = _replace_count(
            source,
            old,
            f"WHEN verified_pair THEN '{new_id}' {old}",
            2 if old_id == batch.CONTINUATION_ROOT else 1,
        )
    return source


def claim_definition(source: str) -> str:
    # Each terminal belongs only to its own pair, including for read-only replay.
    for old, new in (
        (
            "g.ordinal=249 AND r.ordinal<>253",
            "g.ordinal=249 AND r.ordinal NOT IN (253,256)",
        ),
        (
            f"g.ordinal=252 AND r.ordinal<>250 AND g.edition_hash='{batch.CONTINUATION_ROOT}')",
            f"""g.ordinal=252 AND r.ordinal NOT IN (250,256) AND g.edition_hash='{batch.CONTINUATION_ROOT}')
        OR (g.ordinal=255 AND r.ordinal NOT IN (250,253) AND g.edition_hash='{batch.VERIFIED_ROOT}')""",
        ),
        ("OR (r.ordinal IN (250,253) AND", "OR (r.ordinal IN (250,253,256) AND"),
        ("OR (r.ordinal IN (249,252) AND", "OR (r.ordinal IN (249,252,255) AND"),
        ("229,238,249,252))) AND", "229,238,249,252,255))) AND"),
        (
            "(ordinal>=252)=(r.ordinal>=252)",
            "(ordinal>=252)=(r.ordinal>=252) AND (ordinal>=255)=(r.ordinal>=255)",
        ),
    ):
        source = replace_once(source, old, new)
    source = _replace_count(
        source,
        "ordinal IN (249,250,252,253)",
        "ordinal IN (249,250,252,253,255,256)",
        3,
    )
    group = "(r.ordinal BETWEEN 252 AND 253 AND p.ordinal BETWEEN 252 AND 253)"
    return _replace_count(
        source,
        group,
        group + " OR (r.ordinal BETWEEN 255 AND 256 AND p.ordinal BETWEEN 255 AND 256)",
        6,
    )


def receipt_definition(source: str) -> str:
    for old, new in (
        (",246,250,253) AND r.ordinal NOT", ",246,250,253,256) AND r.ordinal NOT"),
        (
            "(r.ordinal=252 AND p_next=253)",
            "(r.ordinal=252 AND p_next=253) OR (r.ordinal=255 AND p_next=256)",
        ),
        (
            "IF r.ordinal IN (250,253) AND p_verdict='usable'",
            "IF r.ordinal IN (250,253,256) AND p_verdict='usable'",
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
        batch.VERIFIED,
        batch.VERIFIED_ROOT,
        control_definition,
        claim_definition,
        receipt_definition,
    )

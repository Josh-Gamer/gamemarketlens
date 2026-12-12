"""One recovery of the exact, unbound Chinese reading request."""

# Match the preceding PostgreSQL function bodies literally.
# ruff: noqa: E501
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import hike_reading_repair as batch
from game_market_intel.storage.postgresql import (
    reading_continuation_upgrade as continuation,
)
from game_market_intel.storage.postgresql import (
    saved_reading_amendment_upgrade as amendment,
)
from game_market_intel.storage.postgresql import (
    verified_reading_catalog as prior,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.valley_quote_review_upgrade import (
    _replace_count,
)

CONTRACT = "gml-security-v124-reading-recovery"


def control_definition(source: str) -> str:
    # Inherit the request pin and both older unused-window checks.
    unused = replace_once(continuation.UNUSED, "(249,250)", "(255,256)")
    unused = replace_once(unused, batch.ROOT, batch.VERIFIED_ROOT)
    source = replace_once(
        source,
        "verified_pair boolean := p_action IN",
        """recovery_pair boolean := p_action IN ('open_hike_recovery','bind_hike_recovery','read_hike_recovery','stop_hike_recovery');
    verified_pair boolean := recovery_pair OR p_action IN""",
    )
    source = replace_once(
        source,
        "IF verified_pair AND NOT ",
        f"""IF recovery_pair AND NOT {unused} THEN
            RAISE EXCEPTION 'The verified pair must close unused';
        END IF;
        IF verified_pair AND NOT """,
    )
    for old, new in zip(batch.VERIFIED, batch.RECOVERY, strict=True):
        for left, right in (
            (str(old.ordinal), str(new.ordinal)),
            (f"'{old.operation}'", f"'{new.operation}'"),
        ):
            arm = f"WHEN verified_pair THEN {left}"
            source = replace_once(source, arm, f"WHEN recovery_pair THEN {right} {arm}")
    arm = f"WHEN verified_pair THEN '{batch.VERIFIED_ROOT}'"
    return _replace_count(
        source, arm, f"WHEN recovery_pair THEN '{batch.RECOVERY_ROOT}' {arm}", 2
    )


def claim_definition(source: str) -> str:
    # A historical parent can be read under any active grant. A new final
    # can be read only through the grant that actually paid for it.
    for old, new in (
        (
            "g.ordinal=249 AND r.ordinal NOT IN (253,256)",
            "g.ordinal=249 AND r.ordinal NOT IN (253,256,259)",
        ),
        (
            "g.ordinal=252 AND r.ordinal NOT IN (250,256)",
            "g.ordinal=252 AND r.ordinal NOT IN (250,256,259)",
        ),
        (
            f"g.ordinal=255 AND r.ordinal NOT IN (250,253) AND g.edition_hash='{batch.VERIFIED_ROOT}')",
            f"""g.ordinal=255 AND r.ordinal NOT IN (250,253,259) AND g.edition_hash='{batch.VERIFIED_ROOT}')
        OR (g.ordinal=258 AND r.ordinal NOT IN (250,253,256) AND g.edition_hash='{batch.RECOVERY_ROOT}')""",
        ),
        (
            "OR (r.ordinal IN (250,253,256) AND",
            "OR (r.ordinal IN (250,253,256,259) AND",
        ),
        (
            "OR (r.ordinal IN (249,252,255) AND",
            "OR (r.ordinal IN (249,252,255,258) AND",
        ),
        ("229,238,249,252,255))) AND", "229,238,249,252,255,258))) AND"),
        (
            "(ordinal>=255)=(r.ordinal>=255)",
            "(ordinal>=255)=(r.ordinal>=255) AND (ordinal>=258)=(r.ordinal>=258)",
        ),
    ):
        source = replace_once(source, old, new)
    source = _replace_count(
        source,
        "ordinal IN (249,250,252,253,255,256)",
        "ordinal IN (249,250,252,253,255,256,258,259)",
        3,
    )
    group = "(r.ordinal BETWEEN 255 AND 256 AND p.ordinal BETWEEN 255 AND 256)"
    return _replace_count(
        source,
        group,
        group + " OR (r.ordinal BETWEEN 258 AND 259 AND p.ordinal BETWEEN 258 AND 259)",
        6,
    )


def receipt_definition(source: str) -> str:
    for old, new in (
        (
            ",246,250,253,256) AND r.ordinal NOT",
            ",246,250,253,256,259) AND r.ordinal NOT",
        ),
        (
            "(r.ordinal=255 AND p_next=256)",
            "(r.ordinal=255 AND p_next=256) OR (r.ordinal=258 AND p_next=259)",
        ),
        (
            "IF r.ordinal IN (250,253,256) AND p_verdict='usable'",
            "IF r.ordinal IN (250,253,256,259) AND p_verdict='usable'",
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
        batch.RECOVERY,
        batch.RECOVERY_ROOT,
        control_definition,
        claim_definition,
        receipt_definition,
    )

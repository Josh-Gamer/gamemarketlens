"""Candidate C runtime entry points; exact migration admission remains separate.

Only the application-facing functions below gain EXECUTE. Their existing owner,
search path and guards stay intact. No table, role membership, model authority or
configuration is granted here. The enclosing migration owns atomic rollback.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import news_absence_publication as absence
from game_market_intel.storage.postgresql import news_model_completion as completion
from game_market_intel.storage.postgresql import news_model_continuation as continuation
from game_market_intel.storage.postgresql import news_model_cost as cost
from game_market_intel.storage.postgresql import news_model_lifecycle as lifecycle
from game_market_intel.storage.postgresql import news_reviewed_publication as reviewed
from game_market_intel.storage.postgresql import (
    product_job_collection_handoff as collection,
)
from game_market_intel.storage.postgresql import product_job_news_handoff as news
from game_market_intel.storage.postgresql import product_job_phase_handoff as research
from game_market_intel.storage.postgresql import product_job_phase_resume as resume
from game_market_intel.storage.postgresql import product_job_phase_source as source
from game_market_intel.storage.postgresql import (
    product_job_strategy_handoff as strategy,
)
from game_market_intel.storage.postgresql import (
    product_job_translation_handoff as translation,
)

# Each is called directly by an owned repository. Internal reference, queue,
# recovery and validation helpers receive no runtime EXECUTE. Collection binding
# is an owned repository call; it retains the phase/session/lease identity gates.
INTERFACES = (
    source.BIND_SIGNATURE,
    resume.SIGNATURE,
    research.SIGNATURE,
    collection.SIGNATURE,
    news.SIGNATURE,
    strategy.SIGNATURE,
    translation.SIGNATURE,
    cost.RESERVE_SIGNATURE,
    lifecycle.SIGNATURE,
    continuation.INPUT_SIGNATURE,
    completion.SIGNATURE,
    absence.PUBLISH_SIGNATURE,
    absence.READ_SIGNATURE,
    reviewed.SIGNATURE,
)
_EXISTING_DEFINERS = frozenset(
    (
        source.BIND_SIGNATURE,
        absence.PUBLISH_SIGNATURE,
        absence.READ_SIGNATURE,
        reviewed.SIGNATURE,
    )
)
_METADATA = text(
    "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
    "NOT EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,"
    "acldefault('f',p.proowner))) a WHERE a.grantee<>p.proowner) "
    "FROM pg_proc p WHERE p.oid=to_regprocedure(:signature) AND p.prokind='f'"
)


def install(connection: Connection) -> None:
    """Caller has installed reviewed candidate bodies in an admitted transaction."""
    if len(INTERFACES) != 14 or len(set(INTERFACES)) != len(INTERFACES):
        raise ValueError("News runtime interface inventory differs.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    # Validate the entire finite set before the first privilege mutation.
    for signature in INTERFACES:
        row = connection.execute(
            _METADATA, {"signature": "gmi." + signature}
        ).one_or_none()
        if row is None or tuple(row) != (
            "gmi_auth_function_owner",
            signature in _EXISTING_DEFINERS,
            ["search_path=pg_catalog, gmi, pg_temp"],
            True,
        ):
            raise ValueError("News runtime interface predecessor differs.")
    for signature in INTERFACES:
        if signature not in _EXISTING_DEFINERS:
            connection.exec_driver_sql(
                f"ALTER FUNCTION gmi.{signature} SECURITY DEFINER"
            )
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql("RESET ROLE")

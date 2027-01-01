"""SC134. Authenticated intake and product receipts for observed intervals."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import disposition_catalog as prior
from game_market_intel.storage.postgresql.intake_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

INTAKE_PROFILES = (
    CONTRACT,
    "gml-security-v135-study-continuation",
    "gml-security-v136-cited-custody",
    "gml-security-v137-source-review",
    "gml-security-v138-study-transfer",
    "gml-security-v139-acquisition-lease",
    "gml-security-v140-retained-draft",
    "gml-security-v141-draft-recheck",
    "gml-security-v142-review-resume",
    "gml-security-v143-review-revisit",
    "gml-security-v144-inventory-transfer",
    "gml-security-v145-review-transfer",
    "gml-security-v146-key-order",
    "gml-security-v147-scoped-review",
    "gml-security-v148-client-delivery",
    "gml-security-v149-sealed-pair",
    "gml-security-v150-lookup-retry",
    "gml-security-v151-source-lease",
    "gml-security-v152-observer-retry",
    "gml-security-v153-comparison-resume",
    "gml-security-v154-citation-recovery",
    "gml-security-v155-dispatch-recovery",
    "gml-security-v156-registered-recovery",
    "gml-security-v157-standing-extension",
    "gml-security-v158-operator-recovery",
    "gml-security-v159-seal-recovery",
    "gml-security-v160-third-recovery",
    "gml-security-v161-frozen-segments",
    "gml-security-v162-independent-panel",
    "gml-security-v163-combined-panel",
    "gml-security-v164-ordered-panel",
    "gml-security-v165-citation-panel",
    "gml-security-v166-replacement-panel",
    "gml-security-v167-choice-panel",
    "gml-security-v168-panel-execution",
    "gml-security-v169-panel-recovery",
    "gml-security-v170-panel-inline",
    "gml-security-v171-panel-blocks",
    "gml-security-v172-panel-renewal",
    "gml-security-v173-panel-assessment",
    "gml-security-v174-standing-followon",
    "gml-security-v175-review-preparation",
    "gml-security-v176-observation-validity",
    "gml-security-v177-standing-final",
    "gml-security-v178-standing-continuation",
    "gml-security-v179-standing-successor",
    "gml-security-v180-standing-resume",
    "gml-security-v181-standing-reentry",
    "gml-security-v182-standing-return",
    "gml-security-v183-position-zero",
    "gml-security-v184-standing-tenth",
    "gml-security-v185-standing-eleventh",
    "gml-security-v186-standing-twelfth",
    "gml-security-v187-standing-successions",
    "gml-security-v188-standing-expired",
    "gml-security-v189-standing-replacement",
)
DUAL_RISK = (prior.CONTRACT, *INTAKE_PROFILES)
REVISION = "r6it0165"
FULL_SHA256 = "e23213c5ad8322b5fe06e5644bb700442a96973ac8764c2b4ffb1c8b30724268"
COMPACT_SHA256 = "2ec2a213ee51be498570561d3cd50a40ab2f0e5d53e35ac2e8f89a8ff2d7a8f4"

LIMITS = prior.LIMITS._replace(
    tables=204, columns=1802, constraints=3452, indexes=456, policies=371, functions=612
)
FUNCTION_LIMIT = 611
RELATION_LIMIT = 659
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(prior.LIMITS, LIMITS, strict=True))
    bounds[prior.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[prior.RELATION_LIMIT] = RELATION_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(prior.COMPACT_SQL)
FUNCTION_NAMES_SQL = _inventory(prior.FUNCTION_NAMES_SQL)
RELATIONS_SQL = _inventory(prior.RELATIONS_SQL)
CATALOG_SQL = _inventory(prior.CATALOG_SQL)
TRIGGERS_SQL = prior.TRIGGERS_SQL
SCHEMA_SQL = prior.SCHEMA_SQL
EXTRA_TYPES_SQL = prior.EXTRA_TYPES_SQL


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return bounded_snapshot(
        connection,
        compact=compact,
        compact_sql=COMPACT_SQL,
        function_names_sql=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        triggers_sql=TRIGGERS_SQL,
        catalog_sql=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        trigger_limit=TRIGGER_LIMIT,
        limits=LIMITS,
    )


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Provider catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if catalog_fingerprint(compact) != COMPACT_SHA256:
        raise ValueError("Provider catalog differs.")
    actual = definition_digest(
        connection,
        compact["catalog"]["counts"],
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=4_821_968,
    )
    if actual != FULL_SHA256:
        raise ValueError("Intake definitions differ.")

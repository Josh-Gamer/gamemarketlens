"""SC41 historical risk disposition; separately frozen bounded catalog."""

import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v41-historical-risk"
REVISION = "r6hr0072"
# Isolated PostgreSQL 18.6 capture; each fixed bound adds one overflow sentinel.
HISTORICAL_RISK_SHA256 = (
    "3b143021ef331193eb3577f54de6f0856918ead45296fd6a140f3bce74859ae2"
)
HISTORICAL_RISK_COMPACT_SHA256 = (
    "02769f8592aae96bb48eccb6c57cec108f189a3f88a691da90ad9f68993f058e"
)
LIMITS = CatalogLimits(116, 922, 1799, 234, 261, 258)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
# Hash every byte of the same bounded JSONB projection in PostgreSQL. No field,
# function body or ACL is omitted; outer schema/type/trigger checks remain below.
# Avoid repeatedly transferring and decoding its large function-body payload.
_COUNT_FIELDS = ",".join(
    f"'{name}',jsonb_array_length(value->'{name}')" for name in LIMITS._fields
)
CATALOG_DIGEST_SQL = f"""
WITH observed(value) AS MATERIALIZED ({CATALOG_SQL})
SELECT jsonb_build_object(
    'sha256',encode(sha256(convert_to(value::text,'UTF8')),'hex'),
    'counts',jsonb_build_object({_COUNT_FIELDS})
) FROM observed
"""
RELATION_LIMIT = 349
FUNCTION_LIMIT = 257
TRIGGER_LIMIT = 32
RELATIONS_SQL = f"""
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT {RELATION_LIMIT}
"""
FUNCTION_NAMES_SQL = f"""
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT {FUNCTION_LIMIT}
"""
TRIGGERS_SQL = f"""
SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='gmi' AND NOT t.tgisinternal
ORDER BY c.relname,t.tgname LIMIT {TRIGGER_LIMIT}
"""


# One statement keeps the exact frozen projection and overflow sentinels while
# avoiding six round trips. Every invocation still rereads the live catalog.
_SCOPED_DIGEST_SQL = CATALOG_DIGEST_SQL.replace(
    ":tables",
    "ARRAY(SELECT relname FROM observed_relations WHERE relkind<>'i')",
).replace(":functions", "ARRAY(SELECT proname FROM observed_functions)")
COMPACT_SNAPSHOT_SQL = f"""
WITH observed_relations AS MATERIALIZED ({RELATIONS_SQL}),
observed_functions AS MATERIALIZED ({FUNCTION_NAMES_SQL}),
observed_triggers(relname,tgname,tgenabled,definition)
    AS MATERIALIZED ({TRIGGERS_SQL}),
observed_schema(owner,acl) AS MATERIALIZED ({SCHEMA_SQL})
SELECT jsonb_build_object(
    'function_count',(SELECT count(*) FROM observed_functions),
    'snapshot',jsonb_build_object(
        'relations',(SELECT coalesce(jsonb_agg(jsonb_build_array(relname,relkind)
            ORDER BY relname),'[]'::jsonb) FROM observed_relations),
        'schema',(SELECT coalesce(jsonb_agg(jsonb_build_array(owner,acl)),
            '[]'::jsonb) FROM observed_schema),
        'extra_types',({EXTRA_TYPES_SQL}),
        'catalog',({_SCOPED_DIGEST_SQL}),
        'triggers',(SELECT coalesce(jsonb_agg(jsonb_build_array(
            relname,tgname,tgenabled,definition) ORDER BY relname,tgname),
            '[]'::jsonb) FROM observed_triggers)))
"""


def _compact_snapshot(connection: Connection) -> dict[str, Any]:
    observed = connection.execute(text(COMPACT_SNAPSHOT_SQL)).scalar_one()
    if (
        type(observed) is not dict
        or observed.keys() != {"function_count", "snapshot"}
        or type(observed["function_count"]) is not int
        or not 0 <= observed["function_count"] < FUNCTION_LIMIT
        or type(observed["snapshot"]) is not dict
    ):
        raise ValueError("Historical risk catalog snapshot is incomplete or oversized.")
    snapshot = observed["snapshot"]
    if (
        snapshot.keys() != {"relations", "schema", "extra_types", "catalog", "triggers"}
        or any(
            type(snapshot[key]) is not list
            for key in ("relations", "schema", "triggers")
        )
        or len(snapshot["relations"]) >= RELATION_LIMIT
        or len(snapshot["triggers"]) >= TRIGGER_LIMIT
        or type(snapshot["extra_types"]) is not bool
    ):
        raise ValueError("Historical risk catalog snapshot is incomplete or oversized.")
    return snapshot


def historical_risk_snapshot(
    connection: Connection, *, compact: bool = False
) -> dict[str, Any]:
    if compact:
        snapshot = _compact_snapshot(connection)
        catalog = snapshot["catalog"]
    else:
        snapshot = _full_snapshot(connection)
        catalog = snapshot["catalog"]
    if compact:
        if (
            type(catalog) is not dict
            or catalog.keys() != {"sha256", "counts"}
            or type(catalog["sha256"]) is not str
            or re.fullmatch(r"[0-9a-f]{64}", catalog["sha256"]) is None
            or type(catalog["counts"]) is not dict
            or catalog["counts"].keys() != LIMITS._asdict().keys()
            or any(
                type(catalog["counts"][name]) is not int
                or not 0 <= catalog["counts"][name] < bound
                for name, bound in LIMITS._asdict().items()
            )
        ):
            raise ValueError(
                "Historical risk catalog digest is incomplete or oversized."
            )
    elif type(catalog) is not dict or any(
        type(catalog.get(name)) is not list or len(catalog[name]) >= bound
        for name, bound in LIMITS._asdict().items()
    ):
        raise ValueError("Historical risk catalog is incomplete or oversized.")
    return snapshot


def _full_snapshot(connection: Connection) -> dict[str, Any]:
    relations = connection.execute(text(RELATIONS_SQL)).all()
    functions = connection.execute(text(FUNCTION_NAMES_SQL)).scalars().all()
    triggers = connection.execute(text(TRIGGERS_SQL)).all()
    if (
        len(relations) >= RELATION_LIMIT
        or len(functions) >= FUNCTION_LIMIT
        or len(triggers) >= TRIGGER_LIMIT
    ):
        raise ValueError("Historical risk catalog exceeds its frozen scope.")
    catalog = connection.execute(
        text(CATALOG_SQL),
        {
            "tables": [name for name, kind in relations if kind != "i"],
            "functions": list(functions),
        },
    ).scalar_one()
    return {
        "relations": [list(row) for row in relations],
        "schema": [list(row) for row in connection.execute(text(SCHEMA_SQL)).all()],
        "extra_types": connection.scalar(text(EXTRA_TYPES_SQL)),
        "catalog": catalog,
        "triggers": [list(row) for row in triggers],
    }


def admit_historical_risk_catalog(connection: Connection) -> None:
    if (
        not HISTORICAL_RISK_COMPACT_SHA256
        or catalog_fingerprint(historical_risk_snapshot(connection, compact=True))
        != HISTORICAL_RISK_COMPACT_SHA256
    ):
        raise ValueError("Historical risk catalog is incompatible.")

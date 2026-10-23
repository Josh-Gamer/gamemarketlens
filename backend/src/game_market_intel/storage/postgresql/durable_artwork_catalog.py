"""SC42 durable artwork; exact successor inventory, including every prior guard."""

import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import historical_risk_catalog as prior
from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v42-durable-artwork"
REVISION = "r6da0073"
# Isolated PostgreSQL 18.6 capture; each fixed bound adds an overflow sentinel.
ARTWORK_SHA256 = "a2068df277dc2a96b339a07490d32f35f361e71eb182589cf1cd6531ab4bf008"
ARTWORK_COMPACT_SHA256 = (
    "ac2bcaf5f52367f52e6fdc93a010bf1b86cbc2dc4f987f52ed4ac0437cec2ac7"
)
LIMITS = CatalogLimits(116, 924, 1801, 234, 261, 261)
FUNCTION_LIMIT = 260
RELATIONS_SQL = prior.RELATIONS_SQL
TRIGGERS_SQL = prior.TRIGGERS_SQL
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
FUNCTION_NAMES_SQL = (
    "SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n "
    "ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
    f"ORDER BY p.proname LIMIT {FUNCTION_LIMIT}"
)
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
_SCOPED_DIGEST_SQL = CATALOG_DIGEST_SQL.replace(
    ":tables", "ARRAY(SELECT relname FROM observed_relations WHERE relkind<>'i')"
).replace(":functions", "ARRAY(SELECT proname FROM observed_functions)")
COMPACT_SNAPSHOT_SQL = f"""
WITH observed_relations AS MATERIALIZED ({prior.RELATIONS_SQL}),
observed_functions AS MATERIALIZED ({FUNCTION_NAMES_SQL}),
observed_triggers(relname,tgname,tgenabled,definition)
    AS MATERIALIZED ({prior.TRIGGERS_SQL}),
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


def artwork_snapshot(
    connection: Connection, *, compact: bool = False
) -> dict[str, Any]:
    if compact:
        observed = connection.execute(text(COMPACT_SNAPSHOT_SQL)).scalar_one()
        if (
            type(observed) is not dict
            or observed.keys() != {"function_count", "snapshot"}
            or type(observed["function_count"]) is not int
            or not 0 <= observed["function_count"] < FUNCTION_LIMIT
        ):
            raise ValueError("Artwork function inventory is incomplete or oversized.")
        snapshot = observed["snapshot"]
    else:
        functions = connection.execute(text(FUNCTION_NAMES_SQL)).scalars().all()
        if len(functions) >= FUNCTION_LIMIT:
            raise ValueError("Artwork function inventory is oversized.")
        relations = [list(row) for row in connection.execute(text(prior.RELATIONS_SQL))]
        snapshot = dict(
            relations=relations,
            schema=[list(row) for row in connection.execute(text(SCHEMA_SQL))],
            extra_types=connection.scalar(text(EXTRA_TYPES_SQL)),
            triggers=[
                list(row) for row in connection.execute(text(prior.TRIGGERS_SQL))
            ],
            catalog=connection.execute(
                text(CATALOG_SQL),
                dict(
                    tables=[name for name, kind in relations if kind != "i"],
                    functions=list(functions),
                ),
            ).scalar_one(),
        )
    if (
        type(snapshot) is not dict
        or snapshot.keys()
        != {"relations", "schema", "extra_types", "catalog", "triggers"}
        or any(
            type(snapshot[key]) is not list
            for key in ("relations", "schema", "triggers")
        )
        or len(snapshot["relations"]) >= prior.RELATION_LIMIT
        or len(snapshot["triggers"]) >= prior.TRIGGER_LIMIT
        or type(snapshot["extra_types"]) is not bool
    ):
        raise ValueError("Artwork catalog envelope is incomplete or oversized.")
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
            raise ValueError("Artwork catalog digest is incomplete or oversized.")
    elif type(catalog) is not dict or any(
        type(catalog.get(name)) is not list or len(catalog[name]) >= bound
        for name, bound in LIMITS._asdict().items()
    ):
        raise ValueError("Artwork catalog is incomplete or oversized.")
    return snapshot


def admit_artwork_catalog(connection: Connection) -> None:
    if (
        not ARTWORK_COMPACT_SHA256
        or catalog_fingerprint(artwork_snapshot(connection, compact=True))
        != ARTWORK_COMPACT_SHA256
    ):
        raise ValueError("Durable artwork catalog is incompatible.")

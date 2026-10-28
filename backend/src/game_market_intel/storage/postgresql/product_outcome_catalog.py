"""SC45 saved outcomes; exact inventory preserves predecessor guards and ACLs."""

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

CONTRACT = "gml-security-v45-product-outcomes"
REVISION = "r6po0076"
# Restricted PostgreSQL 18.6 capture; bounds include overflow sentinels.
PRODUCT_OUTCOME_SHA256 = (
    "5ba30662856892dd33c3346a625e28d16726c1bdee0522a1f207a4a588a7d475"
)
PRODUCT_OUTCOME_COMPACT_SHA256 = (
    "711e4114ff2f02e215491eac1d4a411b9d34622d6d6a3d9ca5181273aac42042"
)
LIMITS = CatalogLimits(121, 992, 1946, 243, 266, 312)
RELATION_LIMIT = 363
FUNCTION_LIMIT = 311
TRIGGER_LIMIT = 34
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
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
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


def product_outcome_snapshot(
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
            raise ValueError("Product outcome function inventory is invalid.")
        snapshot = observed["snapshot"]
    else:
        functions = connection.execute(text(FUNCTION_NAMES_SQL)).scalars().all()
        if len(functions) >= FUNCTION_LIMIT:
            raise ValueError("Product outcome function inventory is oversized.")
        relations = [list(row) for row in connection.execute(text(RELATIONS_SQL))]
        snapshot = dict(
            relations=relations,
            schema=[list(row) for row in connection.execute(text(SCHEMA_SQL))],
            extra_types=connection.scalar(text(EXTRA_TYPES_SQL)),
            triggers=[list(row) for row in connection.execute(text(TRIGGERS_SQL))],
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
        or len(snapshot["relations"]) >= RELATION_LIMIT
        or len(snapshot["triggers"]) >= TRIGGER_LIMIT
        or type(snapshot["extra_types"]) is not bool
    ):
        raise ValueError("Product outcome catalog envelope is incomplete or oversized.")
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
            raise ValueError("Product outcome catalog digest is invalid.")
    elif type(catalog) is not dict or any(
        type(catalog.get(name)) is not list or len(catalog[name]) >= bound
        for name, bound in LIMITS._asdict().items()
    ):
        raise ValueError("Product outcome catalog is incomplete or oversized.")
    return snapshot


def admit_product_outcome_catalog(connection: Connection) -> None:
    if (
        not PRODUCT_OUTCOME_COMPACT_SHA256
        or catalog_fingerprint(product_outcome_snapshot(connection, compact=True))
        != PRODUCT_OUTCOME_COMPACT_SHA256
    ):
        raise ValueError("Product outcome catalog is incompatible.")

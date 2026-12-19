"""SC129. Exact inventory for reviewed provider turns and observation."""

import json
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import lookup_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pt0160"
FULL_SHA256 = "75e55f45c649887214cd2d7cb8ec07d413469508264ead810af83ed2c52a4245"
COMPACT_SHA256 = "5ede0f26e06ec5469b10a12a3b6091357eb64ffb463bb9fc9df039dacb58480a"

LIMITS = prior.LIMITS._replace(
    tables=189, columns=1645, constraints=3160, indexes=408, policies=356, functions=588
)
FUNCTION_LIMIT = 587
RELATION_LIMIT = 596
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


# Match catalog_fingerprint byte for byte without shipping multi-megabyte
# function definitions over the migration link. No new database objects.
_CANONICAL = r"""
, items AS (
 SELECT section.key AS name, section.value AS val, jsonb_typeof(section.value) AS kind
 FROM raw, LATERAL jsonb_each(raw.value) section
), assembled AS (
 SELECT name,
 CASE WHEN kind='array' THEN
   (SELECT '['||coalesce(string_agg('{'||entry.fields||'}',',' ORDER BY r.pos),'')||']'
    FROM jsonb_array_elements(val) WITH ORDINALITY AS r(obj,pos)
    CROSS JOIN LATERAL (
      SELECT string_agg(to_jsonb(f.key)::text||':'||
         CASE WHEN jsonb_typeof(f.value)='array' THEN
          (SELECT '['||coalesce(string_agg(a.element::text,',' ORDER BY a.idx),'')||']'
           FROM jsonb_array_elements(f.value) WITH ORDINALITY AS a(element,idx))
          ELSE f.value::text END,',' ORDER BY f.key COLLATE "C") AS fields
      FROM jsonb_each(r.obj) f
    ) entry)
 ELSE val::text END AS fragment
 FROM items
), serial AS (
 SELECT '{"catalog":{'||string_agg(
         to_jsonb(name)::text||':'||fragment,',' ORDER BY name COLLATE "C")
     ||'},'||CAST(:rest AS text) AS j FROM assembled
), canonical AS (
 SELECT CASE WHEN j COLLATE "C" ~ '[^ -~]' THEN (
    SELECT string_agg(CASE
      WHEN ascii(m[1]) BETWEEN 32 AND 126 THEN m[1]
      WHEN ascii(m[1])<=65535 THEN chr(92)||'u'||lpad(to_hex(ascii(m[1])),4,'0')
      ELSE chr(92)||'u'||to_hex(55296+((ascii(m[1])-65536)>>10))
          ||chr(92)||'u'||to_hex(56320+((ascii(m[1])-65536)&1023)) END,'' ORDER BY n)
    FROM regexp_matches(j COLLATE "C",'[ -~]+|[^ -~]','g') WITH ORDINALITY a(m,n))
    ELSE j END AS s
 FROM serial
)
SELECT encode(sha256(convert_to(s,'UTF8')),'hex'),octet_length(s),
       (SELECT jsonb_object_agg(name,jsonb_array_length(val))
        FROM items WHERE kind='array')
FROM canonical
"""


def definition_inventory(
    connection: Connection, function_names: str, relations_sql: str
) -> tuple[list[str], dict[str, Any]]:
    """Read all five bounded lists from one snapshot of the full catalog.

    Only repository-owned inventory queries enter this SQL. Preserve their
    ordering, limits and nullable ACLs. Never borrow the compact projection.
    """
    statement = f"""
        SELECT ARRAY(SELECT n::text FROM ({function_names}) AS f(n)),
               ARRAY(SELECT ARRAY[n::text,k::text] FROM ({relations_sql}) AS r(n,k)),
               ARRAY(SELECT ARRAY[n::text,t::text,e::text,d::text]
                       FROM ({TRIGGERS_SQL}) AS g(n,t,e,d)),
               ({EXTRA_TYPES_SQL}),
               ARRAY(SELECT ARRAY[o::text,a::text] FROM ({SCHEMA_SQL}) AS s(o,a))
    """
    names, relations, triggers, extra, schema = connection.execute(
        text(statement)
    ).one()
    return names, dict(
        relations=relations, schema=schema, extra_types=extra, triggers=triggers
    )


def definition_digest(
    connection: Connection,
    counts: dict[str, int],
    *,
    function_names: str,
    relations_sql: str,
    catalog: str,
    function_limit: int,
    relation_limit: int,
    expected_size: int,
) -> str:
    functions, envelope = definition_inventory(
        connection, function_names, relations_sql
    )
    relations = envelope["relations"]
    if (
        not 0 < len(functions) < function_limit
        or not 0 < len(relations) < relation_limit
        or not 0 < len(envelope["triggers"]) < TRIGGER_LIMIT
        or type(envelope["extra_types"]) is not bool
    ):
        raise ValueError("Invalid provider inventory bounds.")
    sql = "WITH raw(value) AS MATERIALIZED (" + catalog + ")" + _CANONICAL
    fingerprint, size, observed = connection.execute(
        text(sql),
        {
            "functions": list(functions),
            "tables": [name for name, kind in relations if kind != "i"],
            "rest": json.dumps(envelope, sort_keys=True, separators=(",", ":"))[1:],
        },
    ).one()
    if observed != counts or type(fingerprint) is not str or size != expected_size:
        raise ValueError("Provider catalog dimensions differ.")
    return fingerprint


def _full_fingerprint(connection: Connection, counts: dict[str, int]) -> str:
    return definition_digest(
        connection,
        counts,
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=4_574_182,
    )


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if catalog_fingerprint(compact) != COMPACT_SHA256:
        raise ValueError("Provider catalog differs.")
    if _full_fingerprint(connection, compact["catalog"]["counts"]) != FULL_SHA256:
        raise ValueError("Provider definitions differ.")

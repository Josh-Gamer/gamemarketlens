"""Field allowlist for the isolated PostgreSQL publication checkpoint."""

# ruff: noqa: E501  -- Embedded PL/pgSQL follows the existing schema layout.
import json
from typing import Any

from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)


def shape_rules() -> str:
    """Enumerate allowed JSON children from the same typed report projections."""
    schema = PublicationSource.model_json_schema(mode="serialization")
    paths: dict[str, set[str]] = {}

    def visit(node: dict[str, Any], path: str) -> None:
        paths.setdefault(path, set())
        if "$ref" in node:
            visit(schema["$defs"][node["$ref"].rsplit("/", 1)[1]], path)
        for choice in node.get("anyOf", []) + node.get("oneOf", []):
            visit(choice, path)
        for key, child in node.get("properties", {}).items():
            paths[path].add(key)
            visit(child, f"{path}.{key}")
        if node.get("type") == "array":
            for child in node.get("prefixItems", []):
                visit(child, f"{path}[]")
            if isinstance(node.get("items"), dict):
                visit(node["items"], f"{path}[]")
        if path == ".wikidata.projection_limitations[]":
            # The source projector emits only these keys for a limitation.
            for key in ("code", "detail", "property_id"):
                paths[path].add(key)
                paths.setdefault(f"{path}.{key}", set())

    visit(schema, "")
    return json.dumps(
        {p: sorted(keys) for p, keys in sorted(paths.items())}, separators=(",", ":")
    )


def validate_sources() -> str:
    rule = shape_rules()
    if "'" in rule or "$fields$" in rule:
        raise ValueError("Unexpected character in static field names")
    return GUARD.replace("$FIELD_RULES$", rule)


GUARD = """
        IF p_material ? 'publication_sources' THEN
            IF jsonb_typeof(p_material->'publication_sources') IS DISTINCT FROM 'array'
               OR jsonb_array_length(p_material->'publication_sources') NOT BETWEEN 1 AND 6
               OR NOT (p_material ? 'publication_reference') OR command#>>'{parent,report_id}' IS NOT NULL
               OR EXISTS (SELECT 1 FROM jsonb_array_elements(p_material->'publication_sources') s
                   GROUP BY s#>>'{source,stream}' HAVING count(*)<>1)
            THEN RAISE EXCEPTION 'Invalid publication source set.'; END IF;
            fields := $fields$$FIELD_RULES$$fields$::jsonb;
            FOR f IN SELECT s FROM jsonb_array_elements(p_material->'publication_sources') s LOOP
                SELECT entry INTO u FROM jsonb_array_elements(scope->'use_versions') entry
                    WHERE entry->>'stream'=f#>>'{source,stream}';
                IF u->'storage' IS DISTINCT FROM 'true'::jsonb OR u->'display' IS DISTINCT FROM 'true'::jsonb
                   OR u->'export' IS DISTINCT FROM 'true'::jsonb OR (u->>'retention_until')::timestamptz<job.execution_deadline
                   OR NOT EXISTS (SELECT 1 FROM jsonb_array_elements(p_material->'outcomes') o
                       WHERE o->>'stream'=u->>'stream' AND o->>'disposition'='acquired')
                   OR (u->>'stream'='steam_store' AND command->>'steam_projection_sha256' IS NOT NULL)
                   OR jsonb_typeof(f->'source') IS DISTINCT FROM 'object'
                   OR jsonb_typeof(f->'fact_order') IS DISTINCT FROM 'array'
                   OR jsonb_typeof(f->'display_facts') IS DISTINCT FROM 'array'
                   OR jsonb_array_length(f->'fact_order') > (CASE u->>'stream' WHEN 'igdb' THEN 12 WHEN 'wikidata' THEN 8
                        WHEN 'steam_store' THEN 8 WHEN 'steam_reviews' THEN 16 WHEN 'opencritic' THEN 14 WHEN 'itad' THEN 6 ELSE -1 END)
                   OR jsonb_array_length(f->'display_facts')>jsonb_array_length(f->'fact_order')
                   OR EXISTS (SELECT 1 FROM jsonb_array_elements(f->'fact_order') id WHERE jsonb_typeof(id)<>'string'
                       OR id#>>'{}' !~ '^fact-[0-9a-f]{12}$')
                   OR EXISTS (SELECT 1 FROM jsonb_array_elements(f->'display_facts') d WHERE d->'model_eligible' IS DISTINCT FROM 'false'::jsonb
                       OR d->>'source_id' IS DISTINCT FROM f#>>'{source,source_id}' OR d->>'stream' IS DISTINCT FROM u->>'stream'
                       OR NOT (f->'fact_order' ? (d->>'fact_id')))
                   OR (NULLIF(f->'critic','null'::jsonb) IS NOT NULL)<>(u->>'stream'='opencritic')
                   OR (NULLIF(f->'prices','null'::jsonb) IS NOT NULL)<>(u->>'stream'='itad')
                   OR (NULLIF(f->'igdb','null'::jsonb) IS NOT NULL)<>(u->>'stream'='igdb')
                   OR (NULLIF(f->'wikidata','null'::jsonb) IS NOT NULL)<>(u->>'stream'='wikidata')
                   OR (NULLIF(f->'edition_base','null'::jsonb) IS NOT NULL AND u->>'stream'<>'igdb')
                   OR (NULLIF(f->'steam_purchase','null'::jsonb) IS NOT NULL AND u->>'stream'<>'steam_store')
                   OR (NULLIF(f->'official_site_record','null'::jsonb) IS NOT NULL AND
                       (u->>'stream' NOT IN ('igdb','steam_store') OR f#>>'{official_site_record,stream}' IS DISTINCT FROM u->>'stream'))
                   OR jsonb_array_length(COALESCE(f#>'{critic,reviews}','[]'))>10
                   OR jsonb_array_length(COALESCE(f#>'{prices,offers}','[]'))>2
                THEN RAISE EXCEPTION 'Publication source permission or projection unavailable.'; END IF;
                IF EXISTS (
                    WITH RECURSIVE walk(path,node) AS (
                        SELECT ''::text, f
                        UNION ALL
                        SELECT child.path,child.node FROM walk w CROSS JOIN LATERAL (
                            SELECT w.path||'.'||kv.key,kv.value FROM jsonb_each(
                                CASE jsonb_typeof(w.node) WHEN 'object' THEN w.node ELSE '{}'::jsonb END) kv
                            UNION ALL SELECT w.path||'[]',v FROM jsonb_array_elements(
                                CASE jsonb_typeof(w.node) WHEN 'array' THEN w.node ELSE '[]'::jsonb END) v
                        ) child(path,node)
                        WHERE fields ? w.path
                    ) SELECT 1 FROM walk WHERE NOT (fields ? path)
                        OR EXISTS (SELECT 1 FROM jsonb_object_keys(CASE jsonb_typeof(node) WHEN 'object'
                            THEN node ELSE '{}'::jsonb END) k WHERE NOT ((fields->path) ? k))
                ) THEN RAISE EXCEPTION 'Unrecognized publication field.'; END IF;
            END LOOP;
            IF EXISTS (SELECT 1 FROM jsonb_array_elements(p_material->'outcomes') o
                WHERE o->>'disposition'='acquired' AND NOT(o->>'stream'='steam_store' AND command->>'steam_projection_sha256' IS NOT NULL)
                AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_material->'publication_sources') s WHERE s#>>'{source,stream}'=o->>'stream'))
            THEN RAISE EXCEPTION 'Incomplete publication checkpoint.'; END IF;
        END IF;
"""

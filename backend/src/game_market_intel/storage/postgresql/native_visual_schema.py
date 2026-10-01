"""Bound private artwork to the saved game's verified IGDB source relation."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

NATIVE_VISUAL_SECURITY_CONTRACT = "gml-security-v6-native-visual"


def visual_body(source: str) -> str:
    return replace_once(
        source,
        """          AND m.scope->'research_object'->>'canonical_source'='IGDB'
          AND m.scope->'research_object'->>'canonical_source_id'=p_game::text)""",
        """          AND (
            (m.scope->'research_object'->>'canonical_source'='IGDB'
             AND m.scope->'research_object'->>'canonical_source_id'=p_game::text)
            OR (m.scope->'research_object'->>'canonical_source' IN ('Wikidata','Steam')
                AND EXISTS (
                    SELECT 1 FROM jsonb_array_elements(m.scope->'bindings') b
                    WHERE b->>'stream'='igdb'
                      AND b->>'provider_id'=p_game::text
                      AND b->>'method'='official_cross_id'
                ))
          ))""",
    )

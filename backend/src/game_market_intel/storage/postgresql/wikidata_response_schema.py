"""Exact Wikidata profile response successor; other source bounds stay fixed."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

WIKIDATA_SECURITY_CONTRACT = "gml-security-v5-wikidata"

PERMIT_CONSTRAINT = """
ALTER TABLE gmi.joint_source_permits
    DROP CONSTRAINT joint_source_permits_maximum_bytes_check;
ALTER TABLE gmi.joint_source_permits
    ADD CONSTRAINT joint_source_permits_maximum_bytes_check CHECK (
        maximum_bytes BETWEEN 1 AND 1048576 OR
        (stream='wikidata' AND request_key='entity' AND maximum_bytes=1572864)
    );
"""


def source_body(source: str) -> str:
    source = replace_once(
        source,
        "RETURN jsonb_build_object('outcome','source_ready'); END IF;",
        """RETURN jsonb_build_object('outcome','source_ready',
            'wikidata_entity_response_bytes',1572864); END IF;""",
    )
    return replace_once(
        source,
        "WHEN p_stream='wikidata' AND p_key='entity' THEN 524288",
        "WHEN p_stream='wikidata' AND p_key='entity' THEN 1572864",
    )

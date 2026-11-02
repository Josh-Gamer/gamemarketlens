"""Exact canonical successor with scalar leaves handled in their parent call.

The enclosing JSON size bound also bounds every child. Depth is still checked
for leaves; integer syntax, C key ordering, array ordering and string escaping
are unchanged. No authorization, custody hash or fee check is removed.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL only; no installation, grants or production changes on import.
# ruff: noqa: E501

_LEAF = """CASE
            WHEN jsonb_typeof(value) IN ('object','array') THEN
                convert_from(gmi.news_binding_canonical(value,p_depth+1),'UTF8')
            WHEN p_depth<24 AND (jsonb_typeof(value) IN ('string','boolean','null')
                OR (jsonb_typeof(value)='number' AND value::text ~ '^(0|-?[1-9][0-9]*)$'))
                THEN value::text
            ELSE convert_from(gmi.news_binding_canonical(value,p_depth+1),'UTF8')
        END"""


def canonical(previous: str) -> str:
    """Replace both recursive scalar conversions, preserving rejected inputs."""
    original = "convert_from(gmi.news_binding_canonical(value,p_depth+1),'UTF8')"
    object_branch = original + ",\n            ',' ORDER BY key COLLATE"
    array_branch = original + ",\n            ',' ORDER BY ordinality)"
    updated = replace_once(
        previous, object_branch, _LEAF + ",\n            ',' ORDER BY key COLLATE"
    )
    return replace_once(
        updated, array_branch, _LEAF + ",\n            ',' ORDER BY ordinality)"
    )

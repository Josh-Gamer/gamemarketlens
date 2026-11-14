"""SC54: same-scope child custody in both commercial capture paths."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL identifiers and predicates only; no caller-built SQL.
# ruff: noqa: E501
_PARENT_SHAPE = """(
            v.command#>'{command,parent}'='null'::jsonb OR (
                jsonb_typeof(v.command#>'{command,parent}')='object'
                AND (v.command#>'{command,parent}') ?& ARRAY['report_id','original_sha256']
                AND (v.command#>'{command,parent}')-ARRAY['report_id','original_sha256']='{}'::jsonb
                AND (v.command#>>'{command,parent,report_id}') ~ '^report-[0-9a-f]{12}$'
                AND (v.command#>>'{command,parent,original_sha256}') ~ '^[0-9a-f]{64}$'
                AND v.command->'steam_projection'='null'::jsonb))"""
_PARENT_RETAINED = """(
            v.command#>'{command,parent}'='null'::jsonb OR EXISTS(
                SELECT 1 FROM gmi.automatic_reports r
                JOIN gmi.automatic_report_artifacts original USING(owner_user_id,report_id)
                WHERE r.owner_user_id=p_owner
                    AND r.report_id=v.command#>>'{command,parent,report_id}'
                    AND r.lifecycle_state='active' AND r.report_family='joint_game_evidence'
                    AND r.regeneration_descriptor->'scope'=v.command#>'{command,identity,scope}'
                    AND r.regeneration_descriptor->>'report_language'
                        IS NOT DISTINCT FROM v.command#>>'{command,report_language}'
                    AND r.regeneration_descriptor->>'steam_supplement' IS NULL
                    AND original.artifact_kind='json'
                    AND original.sha256=v.command#>>'{command,parent,original_sha256}'
                    AND original.sha256=encode(sha256(original.content),'hex')
                    AND original.byte_count=octet_length(original.content)
                    AND EXISTS(SELECT 1 FROM gmi.automatic_report_artifacts markdown
                        WHERE markdown.owner_user_id=r.owner_user_id AND markdown.report_id=r.report_id
                            AND markdown.artifact_kind='markdown'
                            AND markdown.sha256=encode(sha256(markdown.content),'hex')
                            AND markdown.byte_count=octet_length(markdown.content))))"""


def capture(previous: str) -> str:
    """Keep live/expired phase guards; independently reread the owned parent."""
    return replace_once(
        previous,
        "AND v.command#>>'{command,kind}'='report' AND v.command#>'{command,parent}'='null'::jsonb",
        "AND v.command#>>'{command,kind}'='report' AND "
        + _PARENT_SHAPE
        + "\n        AND "
        + _PARENT_RETAINED,
    )


def derive(previous: str) -> str:
    """Derivation checks shape, while capture owns current parent authorization."""
    return replace_once(
        previous,
        "OR command#>'{command,parent}' IS DISTINCT FROM 'null'::jsonb",
        "OR ("
        + _PARENT_SHAPE.replace("v.command", "command")
        + ") IS DISTINCT FROM true",
    )


TRANSFORMS = {
    "capture_automatic_gamalytic_input(uuid,uuid,text,text)": capture,
    "capture_expired_gamalytic_input(uuid,uuid,text,text)": capture,
    "derive_automatic_gamalytic_target(jsonb,uuid,timestamp with time zone)": derive,
}

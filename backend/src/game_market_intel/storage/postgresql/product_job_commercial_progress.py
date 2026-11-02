"""Inactive commercial successors for fixed-plan phase progress.

Transforms consume the exact SC43 definitions. The authoritative inventory owns
phase positions; publication, original custody and paid-stage checks remain.
No installer, grant or production activation is performed by importing this file.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed predecessor anchors; neither identifiers nor phases come from a caller.
# ruff: noqa: E501


def research(previous: str) -> str:
    changes = (
        (
            "stamp timestamptz; session_until timestamptz; format_value text; paused boolean;",
            "stamp timestamptz; session_until timestamptz; format_value text; paused boolean; completed integer; remaining integer;",
        ),
        (
            """    IF jsonb_array_length(value->'completed')>0 THEN
        -- A lost response may read the exact committed receipt, never restart
        -- its next phase clock, create another event or repeat the root work.
        IF jsonb_array_length(value->'completed')<>1
           OR value#>>'{completed,0,phase}' IS DISTINCT FROM 'research'
        THEN RAISE EXCEPTION 'Research handoff has already advanced further.'; END IF;
        RETURN job.execution_checkpoint_content;
    END IF;""",
            """    completed:=jsonb_array_length(value->'completed');
    IF completed>0 AND value#>>'{completed,-1,phase}'='research' THEN
        -- Replaying the last completed phase never restarts its successor.
        RETURN job.execution_checkpoint_content;
    END IF;""",
        ),
        (
            "    next_phase:=value#>'{inventory,phases,1}';",
            "    next_phase:=value#>'{inventory,phases}'->(completed+1);",
        ),
        (
            "    value:=value || jsonb_build_object('completed',jsonb_build_array(finished),'current',",
            "    value:=value || jsonb_build_object('completed',(value->'completed') || jsonb_build_array(finished),'current',",
        ),
        (
            """    IF stamp+make_interval(secs=>job.execution_seconds
        -(value#>>'{inventory,phases,0,seconds}')::integer)>job.execution_deadline""",
            """    SELECT sum((item->>'seconds')::integer) INTO remaining
        FROM jsonb_array_elements(value#>'{inventory,phases}') WITH ORDINALITY s(item,ordinal)
        WHERE ordinal>completed+1;
    remaining:=remaining+(value#>>'{inventory,protected_headroom_seconds}')::integer;
    IF remaining IS NULL OR stamp+make_interval(secs=>remaining)>job.execution_deadline""",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def collection(previous: str) -> str:
    changes = (
        (
            "format_value text; paused boolean; remaining integer;",
            "format_value text; paused boolean; remaining integer; completed integer;",
        ),
        (
            """    IF jsonb_array_length(value->'completed')=2
       AND value#>>'{completed,1,phase}'='competition_collection' THEN""",
            """    completed:=jsonb_array_length(value->'completed');
    IF completed>0 AND value#>>'{completed,-1,phase}'='competition_collection' THEN""",
        ),
        (
            """    IF jsonb_array_length(value->'completed')<>1
       OR value#>>'{current,phase}' IS DISTINCT FROM 'competition_collection'""",
            "    IF value#>>'{current,phase}' IS DISTINCT FROM 'competition_collection'",
        ),
        (
            "    next_phase:=value#>'{inventory,phases,2}';",
            "    next_phase:=value#>'{inventory,phases}'->(completed+1);",
        ),
        ("        WHERE ordinal>2;", "        WHERE ordinal>completed+1;"),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def collection_reference(previous: str) -> str:
    # Commercial execution preserves B's existing v7 evidence contract.
    return replace_once(
        previous,
        "        AND e.plan->>'version'='automatic-research-plan-v5'",
        """        AND ((e.plan->>'version'='automatic-research-plan-v5'
                AND e.plan#>>'{policy,version}'='uniform-research-policy-v7')
            OR (e.plan->>'version'='automatic-research-plan-v6'
                AND e.plan#>>'{policy,version}'='uniform-research-policy-v8'))""",
    )


def initialize(previous: str) -> str:
    changes = (
        (
            """       OR execution.plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM 'uniform-research-policy-v7'""",
            """       OR COALESCE(execution.plan->>'version','') NOT IN('automatic-research-plan-v5','automatic-research-plan-v6')
       OR execution.plan#>>'{policy,version}' IS DISTINCT FROM
            (CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
                THEN 'uniform-research-policy-v8' ELSE 'uniform-research-policy-v7' END)""",
        ),
        (
            "    value:=jsonb_build_object('version','product-job-checkpoint-v1',",
            """    value:=jsonb_build_object('version',CASE WHEN execution.plan->>'version'='automatic-research-plan-v6'
            THEN 'product-job-checkpoint-v2' ELSE 'product-job-checkpoint-v1' END,""",
        ),
        (
            "            'phase','research',",
            "            'phase',inventory#>'{phases,0,phase}',",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous


def transition(previous: str) -> str:
    """Keep append-only clocks, fencing and custody; use the validated inventory."""
    changes = (
        (
            "jsonb->'completed') NOT IN(0,1,2,3,4)",
            "jsonb->'completed')>=jsonb_array_length(checkpoint_value#>'{inventory,phases}')",
        ),
        (
            "checkpoint_value#>>'{completed,-1,phase}' NOT IN('research','competition_collection','news','strategy','translation')",
            "checkpoint_value#>>'{completed,-1,phase}' NOT IN('commercial_target','research','competition_collection','commercial_comparisons','news','strategy','translation')",
        ),
        (
            "           OR checkpoint_value#>>'{current,phase}' IS DISTINCT FROM 'research'",
            "           OR checkpoint_value#>'{current,phase}' IS DISTINCT FROM checkpoint_value#>'{inventory,phases,0,phase}'",
        ),
        (
            "OR (checkpoint_value#>>'{completed,-1,completed_at}')::timestamptz>clock_timestamp()",
            """OR (checkpoint_value#>>'{completed,-1,completed_at}')::timestamptz>clock_timestamp()
               OR (checkpoint_value#>>'{completed,-1,phase}' IN('commercial_target','commercial_comparisons')
                   AND (checkpoint_value#>>'{completed,-1,completed_at}')::timestamptz IS DISTINCT FROM (
                       SELECT published_at FROM gmi.gamalytic_collection_phases
                       WHERE owner_user_id=NEW.owner_user_id AND attempt_id=NEW.request_id
                           AND phase=checkpoint_value#>>'{completed,-1,phase}'))""",
        ),
        (
            "checkpoint_value#>'{current,started_at}' IS DISTINCT FROM checkpoint_value#>'{completed,-1,completed_at}'",
            """CASE WHEN checkpoint_value#>>'{completed,-1,phase}'
                            IN('commercial_target','commercial_comparisons') THEN
                        -- A sealed phase may be handed off later; no clock renewal.
                        (checkpoint_value#>>'{current,started_at}')::timestamptz
                            <(checkpoint_value#>>'{completed,-1,completed_at}')::timestamptz
                        OR (checkpoint_value#>>'{current,started_at}')::timestamptz>clock_timestamp()
                    ELSE checkpoint_value#>'{current,started_at}' IS DISTINCT FROM
                        checkpoint_value#>'{completed,-1,completed_at}' END""",
        ),
    )
    for old, new in changes:
        previous = replace_once(previous, old, new)
    return previous

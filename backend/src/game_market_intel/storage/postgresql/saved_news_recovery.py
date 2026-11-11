"""Scope saved-news recovery reads to the stored job owner, then restore context."""

from game_market_intel.storage.postgresql.event_absence_publication import (
    REFERENCE_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_job_resume import ELIGIBLE_SIGNATURE

# Fixed, exact SQL fragments retain their installed whitespace.
# ruff: noqa: E501


def eligible(previous: str) -> str:
    """Move only the historical reference read into the existing protected scope.

    Background recovery has no request owner. The historical event reader still
    requires one, so capture its checked reference alongside the checkpoint and
    strategy references. Both normal and exceptional exits retain the caller's
    original context. No lease, fee, evidence or no-redispatch check is removed.
    """
    value = replace_once(
        previous,
        "strategy_reference jsonb;",
        "strategy_reference jsonb; news_reference jsonb;",
    )
    value = replace_once(
        value,
        "                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);\n",
        """                checkpoint_value:=gmi.validate_product_job_checkpoint(j,j.execution_checkpoint_content);
                IF checkpoint_value#>>'{completed,-1,phase}'='news' THEN
                    news_reference:=gmi.product_job_news_reference(j,stamp);
                END IF;
""",
    )
    return replace_once(
        value,
        "checkpoint_value#>'{completed,-1,reference}'=gmi.product_job_news_reference(j,stamp)",
        "checkpoint_value#>'{completed,-1,reference}'=news_reference",
    )


def absence_reference(previous: str) -> str:
    """Match typed UTC receipt timestamps without changing sealed evidence.

    Native command receipts use +00:00 while retained NewsCollectionRun bytes
    use Z. Apply the same canonical timestamp projection as reviewed events;
    the exact journal/hash, owner, stage and fee comparisons remain intact.
    """
    return replace_once(
        previous,
        "        ||jsonb_build_object('version','news-collection-run-v1',\n"
        "            'created_at',",
        """        ||jsonb_build_object('version','news-collection-run-v1',
            'collection_receipts',(SELECT COALESCE(jsonb_agg(r||jsonb_build_object(
                'updated_at',gmi.news_binding_time((r->>'updated_at')::timestamptz)) ORDER BY ord),'[]'::jsonb)
                FROM jsonb_array_elements(run.collection_receipts) WITH ORDINALITY receipts(r,ord)),
            'created_at',""",
    )


TRANSFORMS = {
    ELIGIBLE_SIGNATURE: eligible,
    REFERENCE_SIGNATURE: absence_reference,
}

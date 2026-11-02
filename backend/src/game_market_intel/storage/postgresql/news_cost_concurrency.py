"""SC46 news command: recapture input once under unchanged execution locks."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed successor SQL; no historical definition, signature or grant changes.
# ruff: noqa: E501
SIGNATURE = "news_model_cost_command(uuid,uuid,text,text,text,bigint)"


def command(previous: str) -> str:
    # The former operation guard reconstructs running input, discards it, then
    # the command reconstructs it again. Keep its exact operation link explicitly;
    # read_running_news_model_input still checks live phase, lease, session,
    # policy, stage progress and all source custody before any dispatch mutation.
    value = replace_once(
        previous,
        "        PERFORM gmi.require_product_job_operation(p_owner,'news',p_operation,true);",
        """        IF NOT EXISTS(SELECT 1 FROM gmi.daily_product_operations
            WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id
                AND kind='news' AND operation_id=p_operation)
        THEN RAISE EXCEPTION 'News requires its bound product operation.'; END IF;
        records:=gmi.read_running_news_model_input(p_owner,item.attempt_id);""",
    )
    return replace_once(
        value,
        """        records:=gmi.read_running_news_model_input(p_owner,item.attempt_id);
        IF item.binding->>'records_sha256' IS DISTINCT FROM encode(sha256(records),'hex')""",
        """        IF item.binding->>'records_sha256' IS DISTINCT FROM encode(sha256(records),'hex')""",
    )

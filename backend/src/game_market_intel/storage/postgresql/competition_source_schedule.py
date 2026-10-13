"""Candidate SC30 successor bindings for finite competitive collection turns.

Transforms the actual predecessor bodies with exact anchors. Historical source
queue definitions, fairness, per-turn bounds and ordinary parents remain intact.
This module does not install or enable the candidate by itself.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Frozen SQL receives restricted PostgreSQL acceptance before any adoption.
# ruff: noqa: E501
STEP_CONSTRAINT = """
ALTER TABLE gmi.source_turns DROP CONSTRAINT source_turns_step_check;
ALTER TABLE gmi.source_turns ADD CONSTRAINT source_turns_step_check CHECK(
    step IN ('primary','alias','igdb','wikidata','steam_store','steam_reviews','opencritic','itad')
    OR (purpose='report' AND provider='igdb' AND step ~ '^competition-igdb-[1-9][0-9]{0,9}$')
    OR (purpose='report' AND provider='itad' AND step ~ '^competition-history-[0-5]$')
);
"""


def parent_body(previous: str) -> str:
    return replace_once(
        previous,
        "    ELSIF p_purpose IN ('search','prepare') THEN",
        """        IF end_at IS NULL THEN
            SELECT r.source_deadline_at INTO end_at FROM gmi.competition_collection_runs r
                WHERE r.owner_user_id=p_owner AND r.run_id=p_operation
                    AND r.state='collecting' AND r.session_id=session_value
                    AND r.credential_digest=credential
                    AND r.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
                    AND EXISTS(SELECT 1 FROM gmi.daily_product_operations o
                        WHERE o.owner_user_id=p_owner AND o.attempt_id=r.product_attempt_id
                            AND o.kind='strategy' AND o.operation_id=r.run_id);
        END IF;
    ELSIF p_purpose IN ('search','prepare') THEN""",
    )


def command_body(previous: str) -> str:
    value = replace_once(
        previous,
        "    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;",
        """    IF p_action IN ('enter','claim') AND p_purpose='report'
       AND (p_step LIKE 'competition-%' OR EXISTS(
            SELECT 1 FROM gmi.competition_collection_runs WHERE run_id=p_operation)) THEN
        IF NOT EXISTS(
            SELECT 1 FROM gmi.competition_collection_runs r,
                LATERAL jsonb_array_elements(r.collection_receipts) AS receipt
            WHERE r.owner_user_id=p_owner AND r.run_id=p_operation AND r.state='collecting'
                AND r.session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
                AND r.credential_digest=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
                AND r.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
                AND r.source_deadline_at>clock_timestamp()
                AND EXISTS(SELECT 1 FROM gmi.competition_collection_control a
                    WHERE a.owner_user_id=p_owner AND a.enabled AND a.plan=r.plan)
                AND ((p_provider='igdb' AND receipt#>>'{call,stage}'='token'
                        AND p_step='competition-igdb-' || split_part(receipt#>>'{call,call_id}','-',2))
                    OR (p_provider='itad' AND receipt#>>'{call,stage}'='history'
                        AND p_step='competition-' || (receipt#>>'{call,call_id}'))))
        THEN RAISE EXCEPTION 'Competition source step unavailable.'; END IF;
    END IF;
    PERFORM singleton FROM gmi.source_schedule_control WHERE singleton=1 FOR UPDATE;""",
    )
    value = replace_once(
        value,
        "            WHEN p_purpose='report' THEN CASE p_step",
        """            WHEN p_purpose='report' AND p_provider='igdb'
                AND p_step ~ '^competition-igdb-[1-9][0-9]{0,9}$' THEN 24
            WHEN p_purpose='report' AND p_provider='itad'
                AND p_step ~ '^competition-history-[0-5]$' THEN 12
            WHEN p_purpose='report' THEN CASE p_step""",
    )
    return replace_once(
        value,
        "                CASE WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)",
        """                CASE WHEN p_step ~ '^competition-igdb-[1-9][0-9]{0,9}$' THEN 'igdb'
                    WHEN p_step ~ '^competition-history-[0-5]$' THEN 'itad'
                    WHEN p_step IN ('steam_store','steam_reviews') THEN 'steam' ELSE p_step END)""",
    )

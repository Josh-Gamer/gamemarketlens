"""Read existing image grants without serializing all reports of one owner."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def concurrent_visual_body(source: str) -> str:
    """Preserve frozen predecessor and creation fence; never renew existing grants."""
    return replace_once(
        source,
        """    -- Serialize only this member's new grants. Never replenish an old report.
    PERFORM 1 FROM gmi.private_research_members
        WHERE trial_id=p_trial AND owner_user_id=owner_id FOR UPDATE;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions""",  # noqa: E501
        """    -- Existing immutable grants require no owner-wide write lock.
    -- Cache and delivery still independently recheck owner, session and closure.
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
        WHERE owner_user_id=owner_id AND report_id=p_report;
    IF FOUND THEN
        IF item.closed OR item.configuration->>'canonical_sha256'<>p_digest
           OR item.configuration->>'game_id'<>p_game::text
        THEN RETURN NULL; END IF;
        RETURN item.configuration;
    END IF;
    -- Serialize creation and recheck after waiting. Never replenish an old report.
    PERFORM 1 FROM gmi.private_research_members
        WHERE trial_id=p_trial AND owner_user_id=owner_id FOR UPDATE;
    IF NOT gmi.private_research_member(owner_id,p_trial)
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions""",
    )

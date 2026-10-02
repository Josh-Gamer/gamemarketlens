"""Finite alias-search successor; old catalogs and recovery receipts are immutable."""

from game_market_intel.storage.postgresql.discovery_recovery_schema import INSPECT
from game_market_intel.storage.postgresql.native_identity_schema import DISCOVERY
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# SC7 accidentally rebuilt this function from its pre-native predecessor.
# Preserve native Steam permission and provider-independent locking as well as
# the exact recovery exemption; old deployed migrations stay immutable.
DISCOVERY_ALIAS = replace_once(
    DISCOVERY,
    """        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=p_trial AND (NOT closed OR failed))""",
    """        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs r
            WHERE r.trial_id=p_trial AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id))""",
)
DISCOVERY_ALIAS = replace_once(
    DISCOVERY_ALIAS,
    "        WHEN 'wikidata:search' THEN 131072",
    """        WHEN 'wikidata:search' THEN 131072
        WHEN 'wikidata:alias_search' THEN 131072""",
)
DISCOVERY_ALIAS = replace_once(
    DISCOVERY_ALIAS,
    "       OR (NOT cleanup AND clock_timestamp()>=run.admitted_at"
    "+interval '20 seconds')\n",
    "",
)
DISCOVERY_ALIAS = replace_once(
    DISCOVERY_ALIAS,
    """    IF allowance.requests_occupied>=allowance.request_limit
       OR allowance.bytes_occupied+cap>allowance.byte_limit""",
    """    IF p_key='wikidata:alias_search' AND NOT trial.private_enabled THEN
        RAISE EXCEPTION 'Trial alias discovery permission unavailable.'; END IF;
    IF NOT cleanup AND clock_timestamp()>=run.admitted_at+interval '20 seconds' THEN
        IF p_key='wikidata:alias_search'
           OR (p_key='wikidata:match_enrichment' AND EXISTS(
                SELECT 1 FROM gmi.research_trial_discovery
                WHERE operation_id=p_operation
                    AND request_key='wikidata:alias_search' AND completed))
        THEN RETURN jsonb_build_object('outcome','optional_timeout'); END IF;
        RAISE EXCEPTION 'Trial discovery dispatch unavailable.';
    END IF;
    IF allowance.requests_occupied>=allowance.request_limit
       OR allowance.bytes_occupied+cap>allowance.byte_limit""",
)
INSPECT_ALIAS = replace_once(
    replace_once(
        replace_once(
            INSPECT,
            "CREATE FUNCTION gmi.inspect_discovery_recovery",
            "CREATE OR REPLACE FUNCTION gmi.inspect_discovery_recovery",
        ),
        "ORDER BY permit_id LIMIT 12",
        "ORDER BY permit_id LIMIT 14",
    ),
    "jsonb_array_length(permits)>11",
    "jsonb_array_length(permits)>13",
)

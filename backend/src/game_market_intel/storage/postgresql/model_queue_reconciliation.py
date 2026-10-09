"""Permit only an immutable receipt's exact settlement on an expired queue.

The original execution fence still rejects redispatch, publication and unrelated
row changes. A receipt is inserted by the bound reconciler in the same transaction;
application and operator roles cannot insert or edit these immutable receipts.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed catalog SQL stays byte-exact.
# ruff: noqa: E501
_RECEIPT_TRANSITION = """
        -- A fenced execution may account for a verified terminal response, but
        -- only after its local slot was released and with an exact prior receipt.
        IF ticket.state='expired' AND item->>'slot_released'='true'
           AND to_jsonb(OLD)->>'slot_released'='true'
           AND ticket.owner_user_id=(item->>'owner_user_id')::uuid
           AND EXISTS(
            SELECT 1 FROM gmi.model_cost_recoveries r
            WHERE r.kind=selected_kind AND r.operation_id=identifier
              AND r.owner_user_id=ticket.owner_user_id
              AND r.prior_state=to_jsonb(OLD)-
                  ARRAY['session_id','credential_digest','session_policy']
              AND r.prior_sha256=encode(sha256(convert_to(r.prior_state::text,'UTF8')),'hex')
              AND item=CASE
                WHEN selected_kind='research' AND r.stage IN ('extraction','synthesis')
                     AND r.prior_state->>'closed'='true'
                     AND r.prior_state->>(r.stage || '_state')='dispatched'
                  THEN to_jsonb(OLD) || jsonb_build_object(
                      r.stage || '_state','settled',
                      r.stage || '_spent',r.settled_usd_nano)
                WHEN selected_kind='translation' AND r.stage='translation'
                     AND r.prior_state->>'progress'='uncertain'
                     AND (item->>'updated_at')::timestamptz >=
                         (to_jsonb(OLD)->>'updated_at')::timestamptz
                     AND (item->>'updated_at')::timestamptz <= clock_timestamp()
                  THEN to_jsonb(OLD) || jsonb_build_object(
                      'progress','failed_after_settlement',
                      'settled_usd_nano',r.settled_usd_nano,'updated_at',item->'updated_at')
                WHEN selected_kind='strategy' AND r.stage IN ('extraction','synthesis')
                     AND r.prior_state->>'state'='uncertain'
                     AND r.prior_state->>(CASE r.stage WHEN 'extraction'
                         THEN 'synthesis_state' ELSE 'review_state' END)='dispatched'
                     AND (item->>'updated_at')::timestamptz >=
                         (to_jsonb(OLD)->>'updated_at')::timestamptz
                     AND (item->>'updated_at')::timestamptz <= clock_timestamp()
                  THEN to_jsonb(OLD) || jsonb_build_object(
                      CASE r.stage WHEN 'extraction' THEN 'synthesis_state'
                          ELSE 'review_state' END,'settled',
                      CASE r.stage WHEN 'extraction' THEN 'synthesis_spent'
                          ELSE 'review_spent' END,r.settled_usd_nano,
                      'state',CASE WHEN r.prior_state->>(CASE r.stage WHEN 'extraction'
                          THEN 'review_state' ELSE 'synthesis_state' END)<>'dispatched'
                          THEN 'failed' ELSE 'uncertain' END,
                      'updated_at',item->'updated_at')
                ELSE NULL END)
        THEN RETURN NEW; END IF;
"""


def settlement_guard(predecessor: str) -> str:
    return replace_once(
        predecessor,
        "        -- Only the independently reviewed operator path may settle fenced work.",
        _RECEIPT_TRANSITION
        + "        -- All other fenced updates still require the operator path.",
    )

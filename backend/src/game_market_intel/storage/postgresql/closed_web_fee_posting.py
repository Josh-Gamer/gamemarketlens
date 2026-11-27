"""Preserve the operator and administrator gates around shared financial checks."""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501
AUDIT = """
ALTER TABLE gmi.administration_web_log_postings ALTER COLUMN actor_user_id DROP NOT NULL,
    ADD COLUMN automatic_read_id uuid,
    ADD FOREIGN KEY(operation_id,automatic_read_id) REFERENCES gmi.closed_web_fee_reads(operation_id,read_id),
    ADD CHECK(num_nonnulls(actor_user_id,automatic_read_id)=1);
CREATE UNIQUE INDEX web_log_used_original ON gmi.administration_web_log_evidence
    ((evidence->>'account_sha256'),(evidence->>'supplier_request_id'))
    WHERE evidence->>'version'='official-web-request-log-v1';
"""


def retain_core(previous: str) -> str:
    definition = replace_once(
        previous,
        "FUNCTION gmi.retain_verified_web_log(",
        "FUNCTION gmi.retain_closed_web_fee_internal(",
    )
    definition = replace_once(definition, "SECURITY DEFINER", "SECURITY INVOKER")
    # Only a committed one-use financial read can reach this private function.
    # The existing operator entry remains unchanged, including its historical exception.
    return replace_once(
        definition,
        OPERATOR_GUARD.strip(),
        """
    IF p_row->>'version' IS DISTINCT FROM 'official-web-request-log-v1'
       OR NOT EXISTS(SELECT 1 FROM gmi.closed_web_fee_reads l
            WHERE l.read_id=p_request AND l.operation_id=p_operation
              AND l.sent_at IS NOT NULL AND l.finished_at IS NULL
              AND p_verified BETWEEN l.sent_at AND l.expires_at)
    THEN RAISE EXCEPTION 'Closed source receipt differs from its lookup.'; END IF;
""".strip(),
    )


def posting_functions(previous: str) -> tuple[str, str]:
    # Only the two origin checks differ. The original transaction still performs
    # every ledger, amount, custody, terminal-state and replay check under its locks.
    core = replace_once(
        previous,
        "assess_administration_web_log(p_actor uuid, p_request uuid, p_operation uuid)",
        "post_closed_web_fee_internal(p_actor uuid, p_request uuid, p_operation uuid, p_read uuid)",
    )
    core = replace_once(core, "SECURITY DEFINER", "SECURITY INVOKER")
    core = replace_once(
        core,
        "IF p_actor IS DISTINCT FROM NULLIF(original_owner,'')::uuid OR p_actor IS NULL OR p_operation IS NULL",
        """IF (p_read IS NULL AND (p_actor IS NULL OR p_actor IS DISTINCT FROM NULLIF(original_owner,'')::uuid))
       OR (p_read IS NOT NULL AND (p_actor IS NOT NULL OR p_request<>p_read OR p_operation IS NULL))
       OR p_operation IS NULL""",
    )
    guard = "    PERFORM gmi.administration_guard(p_actor,'manual_recovery');"
    if core.count(guard) != 2:
        raise ValueError("The two finance permission checks have changed.")
    core = core.replace(
        guard,
        """    IF p_read IS NULL THEN
        PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    ELSIF NOT EXISTS(SELECT 1 FROM gmi.closed_web_fee_reads l JOIN gmi.closed_web_fee_control c
        ON c.singleton=1 AND c.enabled WHERE l.read_id=p_read AND l.operation_id=p_operation
        AND l.finished_at IS NULL AND l.expires_at>clock_timestamp())
    THEN RAISE EXCEPTION 'Closed source fee permission expired.'; END IF;""",
    )
    core = replace_once(
        core,
        "    IF historical AND (",
        """    IF p_read IS NOT NULL AND e->>'version' IS DISTINCT FROM 'official-web-request-log-v1'
    THEN RAISE EXCEPTION 'Automatic recovery requires an exact source ID.'; END IF;
    IF historical AND (""",
    )
    core = replace_once(
        core,
        "actor_user_id,outcome) VALUES(p_operation,p_request,p_actor,result)",
        "actor_user_id,automatic_read_id,outcome) VALUES(p_operation,p_request,p_actor,p_read,result)",
    )
    header, _ = previous.split("AS $function$\n", 1)
    manual = (
        header
        + """AS $function$
BEGIN
    RETURN gmi.post_closed_web_fee_internal(p_actor,p_request,p_operation,NULL);
END
$function$
"""
    )
    return core, manual

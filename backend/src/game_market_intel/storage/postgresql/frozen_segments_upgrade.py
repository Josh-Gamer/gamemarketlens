"""SC161. One replacement after the closed lane's first content-review refusal."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_attestation,
    evaluation_budget,
    evaluation_contacts,
    evaluation_journal,
    evaluation_lane,
    evaluation_prefix,
    evaluation_sealed_sources,
    frozen_history,
    frozen_inputs_sql,
    frozen_segments_dispatch,
    intake_upgrade,
    sealed_pair_gateway,
    third_history,
    third_recovery_catalog,
    third_recovery_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v161-frozen-segments"
_FLAGS = third_recovery_upgrade._FLAGS + ",frozen_retry"
_STORAGE = f"""
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN frozen_retry boolean NOT NULL DEFAULT false
        CHECK (NOT frozen_retry OR third_retry),
    DROP CONSTRAINT evaluation_drafts_paid_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_paid_third_key,
    ADD CONSTRAINT evaluation_drafts_frozen_predecessor_key
        UNIQUE(predecessor,{_FLAGS}),
    ADD CONSTRAINT evaluation_drafts_frozen_third_key
        UNIQUE(third_op,{_FLAGS})
"""


def _marker(sql: str) -> str:
    return replace_once(sql, third_recovery_catalog.CONTRACT, CONTRACT)


def _fresh(sql: str, *, confirm: bool) -> str:
    # The ticket and lease rows are locked by evaluation_fence. A long
    # history or risk check may still consume the last available seconds.
    anchor = (
        "UPDATE gmi.evaluation_contacts SET checked=stamp,"
        if confirm
        else "PERFORM gmi.evaluation_prefix_count(who,task);"
    )
    counter = "num" if confirm else "seq_no"
    guard = f"""
    IF EXISTS (SELECT FROM gmi.evaluation_tickets active
        JOIN gmi.evaluation_tickets first_lane
          ON first_lane.study=active.study AND first_lane.lane=1
        JOIN gmi.evaluation_drafts d ON d.ticket=first_lane.ticket AND d.frozen_retry
        WHERE active.ticket=task)
    THEN
        IF NOT EXISTS (SELECT FROM gmi.evaluation_leases l
            JOIN gmi.evaluation_tickets t ON t.ticket=l.ticket
            WHERE l.ticket=task AND l.worker=agent AND l.fence={counter}
              AND l.token_hash=sha256(uuid_send(token)) AND t.binding=bound
              AND t.stopped IS NULL
              AND least(l.until_at,t.deadline)>clock_timestamp())
        THEN RAISE EXCEPTION 'Expired frozen worker'; END IF;
"""
    if confirm:
        guard += """
        stamp:=clock_timestamp();
        IF stamp>=deadline_at OR (attempt=0 AND (h.account_day<>stamp::date
            OR deadline_at<stamp+interval '30 seconds'))
        THEN RAISE EXCEPTION 'Expired frozen contact'; END IF;
"""
    guard += "    END IF;\n    "
    return replace_once(sql, anchor, guard + anchor if confirm else anchor + guard)


def _credit(sql: str) -> str:
    sql = replace_once(sql, third_history.HISTORY, frozen_history.HISTORY)
    archived = "AND proof.third_retry=" + third_recovery_upgrade._third("packet")
    sql = replace_once(
        sql,
        archived,
        archived + " AND proof.frozen_retry=((packet ? 'frozen') IS TRUE)",
    )
    # Before the inventory and inputs have been committed, the caller may
    # only record the two citations and the authorized inventory transfer.
    earlier = "WHEN lane_no=2 AND " + third_recovery_upgrade._third("packet")
    return replace_once(
        sql,
        earlier,
        """WHEN lane_no=2 AND packet ? 'frozen' AND EXISTS (
            SELECT FROM gmi.evaluation_entries e
            JOIN gmi.evaluation_entries v ON v.ticket=e.ticket
                AND v.seq=3 AND v.head=e.prior AND v.kind='inventory'
            WHERE e.ticket=task AND e.seq=4 AND e.kind='inputs' AND e.position=7)
            THEN 7 """
        + earlier,
    )


def _link(sql: str) -> str:
    sql = replace_once(sql, third_history.HISTORY, frozen_history.HISTORY)
    previous = third_recovery_upgrade._third("wire")
    current = "((wire ? 'frozen') IS TRUE)"
    condition = f"AND (d.third_retry OR NOT {previous})"
    sql = replace_once(
        sql,
        condition + ")",
        condition + f" AND (d.frozen_retry OR NOT {current}))",
    )
    fields = "operator_retry,seal_retry,third_retry"
    sql = replace_once(sql, fields + ")", fields + ",frozen_retry)")
    sql = replace_once(sql, f",{previous});", f",{previous},{current});")
    return frozen_segments_dispatch.opening(sql)


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    third_recovery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            evaluation_attestation.ENDORSE: frozen_inputs_sql.endorse,
            evaluation_sealed_sources.SEALED: frozen_inputs_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_journal.FENCE: lambda s: _fresh(s, confirm=False),
            evaluation_contacts.CHECK: lambda s: _fresh(s, confirm=True),
            evaluation_lane.ENTER: frozen_segments_dispatch.enter,
            evaluation_budget.WITHIN: frozen_segments_dispatch.within,
            evaluation_actions.RESERVE: frozen_segments_dispatch.reserve,
            evaluation_actions.CHECKPOINT: frozen_inputs_sql.checkpoint,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )

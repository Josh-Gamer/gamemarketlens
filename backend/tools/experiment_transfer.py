"""Body-free, independent proof of an interrupted acquisition.

Use only a fresh read-only snapshot. The authority must pin the exact prior
decision and ledger separately. Reading the history cannot grant a transfer.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql import evaluation_draft, evaluation_transfer
from tools.database_plan import checksum


@dataclass(frozen=True, repr=False)
class Transfer:
    previous: UUID
    history: Hash
    settled: bool = False

    def check(self, decision: Decision) -> None:
        if (
            type(self.settled) is not bool
            or not self.previous.int
            or self.previous in (decision.ticket, decision.origin, decision.request)
            or not checksum(self.history)
            or self.history == "0" * 64
        ):
            raise PermissionError("Invalid previous destination.")


def history(
    reader: Connection, previous: UUID, decision: Decision, *, settled: bool = False
) -> Hash:
    """Select the exact closed acquisition or the separately paid third position."""
    if type(settled) is not bool:
        raise PermissionError("Missing transfer mode.")
    if reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Require a read-only auditor.")
    row = reader.execute(
        text(
            """WITH pins AS (SELECT CAST(:previous AS uuid) p_previous,
                  CAST(:origin AS uuid) p_origin, CAST(:who AS uuid) p_owner,
                  CAST(:task AS uuid) p_task, CAST(:first_op AS uuid) p_first,
                  CAST(:second_op AS uuid) p_second)
                SELECT digest FROM pins
                CROSS JOIN LATERAL ("""
            + (evaluation_draft.HISTORY if settled else evaluation_transfer.HISTORY)
            + ") prior(digest)"
        ),
        {
            "previous": previous,
            "origin": decision.origin,
            "who": decision.owner,
            "task": decision.ticket,
            "first_op": decision.operations[0],
            "second_op": decision.operations[1],
        },
    ).scalar_one_or_none()
    if not isinstance(row, str) or not checksum(row):
        raise PermissionError("No closed acquisition.")
    return row


def inspect(
    reader: Connection, link: Transfer, decision: Decision, actor: Hash
) -> bool:
    link.check(decision)
    if history(reader, link.previous, decision, settled=link.settled) != link.history:
        raise PermissionError("Different predecessor history.")
    row = reader.execute(
        text(
            """SELECT d.ticket,d.predecessor,d.history,d.consent,d.basis,
                      d.rights,d.carry,d.actor,d.expires,t.binding,
                      d.approved<=clock_timestamp(),
                      d.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
               FROM """
            + ("gmi.evaluation_drafts" if link.settled else "gmi.evaluation_transfers")
            + """ d
               JOIN gmi.evaluation_tickets t USING(ticket)
               WHERE d.ticket=:task OR d.predecessor=:previous
                  OR d.consent=:consent OR d.basis=:basis OR d.rights=:rights
                  OR d.carry=:carry OR d.history=:history"""
        ),
        {
            "task": decision.ticket,
            "previous": link.previous,
            "history": link.history,
            "consent": decision.request,
            "basis": decision.basis,
            "rights": decision.rights,
            "carry": decision.carry,
        },
    ).one_or_none()
    if row is None:
        return False
    if tuple(row) != (
        decision.ticket,
        link.previous,
        link.history,
        decision.request,
        decision.basis,
        decision.rights,
        decision.carry,
        actor,
        decision.expires,
        decision.head,
        True,
        True,
    ):
        raise PermissionError("Conflicting transfer.")
    return True

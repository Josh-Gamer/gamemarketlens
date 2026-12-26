"""Read authoritative decisions on fresh authenticated transactions.

These methods can neither propose nor sign a placement review. The runtime
verifies the operator's exact bytes and independently rebuilds the rubric.
A lost or ambiguous operator response always requires readback before action.
"""

from dataclasses import dataclass
from uuid import UUID

from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_witness import Receipt


@dataclass(frozen=True, repr=False)
class Confirmations:
    bridge: Bridge

    def active(self, registration: Hash, ticket: Ticket) -> None:
        # apply("authorized") checks current authority before issuing its SQL.
        # The preceding local validations grant no access on their own.
        ticket.schedule(self.bridge.registration.order)
        if (
            registration != self.bridge.approval.scope.seal
            or ticket.stopped is not None
            or not ticket.opens <= self.bridge.clock() < ticket.deadline
            or self.bridge.apply("authorized", ticket.ticket, ticket.binding)
            is not True
        ):
            raise PermissionError("Inactive or unrelated study permission.")

    def receipt(
        self, registration: Hash, ticket: UUID, binding: Hash, head: Hash
    ) -> tuple[bytes, Hash]:
        result = self.observed(registration, ticket, binding, head)
        if result is None:
            raise PermissionError("Missing operator confirmation.")
        return result

    def observed(
        self, registration: Hash, ticket: UUID, binding: Hash, head: Hash
    ) -> tuple[bytes, Hash] | None:
        """Only a successful scalar NULL means no attestation at this head."""
        if registration != self.bridge.approval.scope.seal:
            raise PermissionError("Different study.")
        value = self.bridge.apply("attested", ticket, binding, head)
        if value is None:
            return None
        if type(value) is not bytes or not 32 < len(value) <= 524320:
            raise PermissionError("Missing operator confirmation.")
        self.decode(value, registration, ticket, head)
        return value[32:], value[:32].hex()

    @staticmethod
    def decode(value: object, registration: Hash, ticket: UUID, head: Hash) -> Receipt:
        if type(value) is not bytes or not 32 < len(value) <= 524320:
            raise PermissionError("Missing operator confirmation.")
        saved = Receipt.read(value[32:], value[:32].hex())
        if (
            saved.registration != registration
            or saved.ticket != ticket
            or saved.review.head != head
        ):
            raise PermissionError("Unrelated operator confirmation.")
        return saved

    def inventory(self, ticket: Ticket, head: Hash) -> tuple[Receipt, Trace, Snapshot]:
        """One fresh transaction per check, five sequential authenticated reads.

        Finish the transaction before parsing or checking current terms again.
        The independent gate still reads its books in separate transactions.
        """
        b = self.bridge
        b.current()
        reg, scope = b.registration, b.approval.scope
        ticket.schedule(reg.order)
        if (
            ticket.stopped is not None
            or not ticket.opens <= b.clock() < ticket.deadline
        ):
            raise PermissionError("Inactive inventory.")
        target = (ticket.ticket, ticket.binding)
        with b.factory(scope.owner) as tx:
            db = tx.evaluation
            if db.apply(scope, "authorized", target) is not True:
                raise PermissionError("Inactive inventory.")
            raw = db.apply(scope, "attested", (*target, head))
            sources = db.apply(scope, "source_trace", target)
            frames = db.frames(scope)
            if db.apply(scope, "authorized", target) is not True:
                raise PermissionError("Inactive inventory.")
        b.current()
        receipt = self.decode(raw, scope.seal, ticket.ticket, head)
        trace = b.decode_trace(ticket, None, sources)
        return receipt, trace, b.decode_snapshot(frames)

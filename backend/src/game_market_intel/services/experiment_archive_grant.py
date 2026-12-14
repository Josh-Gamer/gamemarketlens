"""Read-only translation of an SC127 comparison permit into an opening liability.

The authenticated archive supplies the incident and the independent controller
pins the attribution and the approval. Neither a new assignment nor a token is
an input. An opening marker records quota exposure, never a network observation.
"""

from datetime import datetime
from typing import Literal

from pydantic import StrictBool

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_authentication import Event, Journal
from .experiment_incident import Incident, Readback, check_history

_NULL = "0" * 64


class Continuity(Frozen):
    """References to configuration evidence, never secret material or its hash."""

    incident: Hash
    application: Hash
    deployment: Hash
    credential: Hash
    owner: Hash
    statement: Hash
    reviewer: Hash
    review: Hash
    recorded: datetime
    verified: datetime
    until: datetime
    withdrawn: StrictBool

    @property
    def key(self) -> Hash:
        return digest(self.model_dump(mode="json"))


class ArchivedGrant(Frozen):
    """An immutable opening balance. It cannot act as an executable mandate."""

    version: Literal["sc127-comparison-exposure-v1"]
    evidence: Continuity
    account: Hash
    admission: Hash
    ticket: Hash
    quota: Hash
    scope: Hash
    issued: datetime
    failed: datetime
    stopped: datetime

    @property
    def key(self) -> Hash:
        # The opening head describes original facts only. An updated review
        # changes the overall release, never these permit or journal markers.
        original = self.model_dump(mode="json", exclude={"evidence"})
        return digest([self.evidence.incident, self.evidence.application, original])

    @property
    def operation(self) -> Hash:
        # Preserve the identity even when a new reviewer checks continuity.
        return digest([self.version, self.ticket])

    def opening(self) -> Journal:
        """Two views of the same atomic permit. Only issuing counts as a request."""
        return Journal(
            application=self.evidence.application,
            events=(
                Event(
                    operation=self.operation,
                    mandate=self.key,
                    phase="reserved",
                    at=self.issued,
                    receipt=digest([self.ticket, self.quota]),
                ),
                Event(
                    operation=self.operation,
                    mandate=self.key,
                    phase="issuing",
                    at=self.issued,
                    receipt=digest([self.ticket, self.scope]),
                ),
                Event(
                    operation=self.operation,
                    mandate=self.key,
                    phase="unknown",
                    at=self.failed,
                    receipt=self.evidence.incident,
                ),
            ),
        )

    def verify(self, at: datetime) -> None:
        proof = self.evidence
        for stamp in (
            self.issued,
            self.failed,
            self.stopped,
            proof.recorded,
            proof.verified,
            proof.until,
            at,
        ):
            require_utc(stamp)
        if (
            ArchivedGrant.model_validate_json(self.model_dump_json()) != self
            or proof.withdrawn
            or _NULL in proof.model_dump().values()
            or _NULL in self.model_dump().values()
            or not self.issued <= self.failed <= self.stopped <= proof.recorded
            or not proof.recorded <= proof.verified <= at < proof.until
            or proof.owner == proof.reviewer
            or len({proof.statement, proof.review, proof.incident, self.admission}) != 4
        ):
            raise PermissionError("Incomplete or expired configuration continuity.")


def project(
    event: Incident, source: Readback, evidence: Continuity, *, pinned: str
) -> ArchivedGrant:
    """Verify the original journal and three books before importing any risk.

    The host must compare the result with an independently pinned opening
    balance. Never overwrite an existing application journal on revalidation.
    """
    check_history(event, source)
    reg = source.registration
    lost = source.trace.receipts[-1]
    if (
        source.approved != evidence.key
        or pinned != event.key
        or event.key != evidence.incident
        or event.application != evidence.application
        or evidence.deployment != digest(reg.deployment)
        or lost.call.provider != "igdb"
        or lost.call.stage != "token"
        or lost.scope == _NULL
        or not reg.order.owner.int
    ):
        raise PermissionError("Unrelated or unapproved historical issue.")
    origin = ArchivedGrant(
        version="sc127-comparison-exposure-v1",
        evidence=evidence,
        account=digest(str(reg.order.owner)),
        admission=source.trace.approval,
        ticket=digest(["source-permit", str(event.permit)]),
        quota=digest([event.batch, event.closure.usage.model_dump(mode="json")]),
        scope=lost.scope,
        issued=event.issued,
        failed=event.failed,
        stopped=event.closure.stopped,
    )
    origin.verify(source.now)
    return origin

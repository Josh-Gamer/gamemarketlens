"""One independently reconciled, unsent fourth reservation after withdrawal.

The server loads the closed operation from a separate control document.
No browser field selects a beneficiary, ledger entry, amount or release build.
Only the original authenticated session can execute the existing late command.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from hashlib import sha256
from threading import Lock
from typing import Literal
from uuid import UUID, uuid5

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_bridge import Factory
from game_market_intel.services.experiment_control import Command
from game_market_intel.storage.postgresql.evaluation_store import Scope


class Clearance(Frozen):
    version: Literal["withdrawn-unsent-fourth-v1"]
    owner: UUID
    trial: UUID
    study: UUID
    ticket: UUID
    binding: Hash
    seal: Hash
    issuer: str = Field(pattern="^[0-9a-f]{40}$")
    execution: str = Field(pattern="^[0-9a-f]{40}$")
    anchor: Hash
    inventory: Hash
    request: Hash
    held: int = Field(strict=True, gt=0)
    withdrawal: Hash
    audit: Hash
    authorization: Hash
    security: Hash
    compatibility: Hash
    observed: datetime
    until: datetime

    @property
    def key(self) -> Hash:
        return sha256(self.model_dump_json().encode()).hexdigest()

    def require(self, pin: str, release: str, trial: UUID, now: datetime) -> None:
        for stamp in (self.observed, self.until, now):
            require_utc(stamp)
        ids = {self.owner, self.trial, self.study, self.ticket}
        proofs = {
            self.binding,
            self.seal,
            self.anchor,
            self.inventory,
            self.request,
            self.withdrawal,
            self.audit,
            self.authorization,
            self.security,
            self.compatibility,
        }
        if (
            self.key != pin
            or self.trial != trial
            or self.execution != release
            or len(ids) != 4
            or not all(v.int for v in ids)
            or len(proofs) != 10
            or "0" * 64 in proofs
            or self.held != charges()[3]
            or not self.observed <= now < self.until
            or self.until - self.observed > timedelta(minutes=30)
        ):
            raise PermissionError("Inactive reconciliation.")


@dataclass(frozen=True, repr=False)
class Reconciliation:
    grant: Clearance
    pin: str
    release: str
    trial: UUID
    factory: Factory
    clock: Callable[[], datetime]
    _attempt: Lock = field(default_factory=Lock, init=False, compare=False)

    def handle(
        self,
        command: Command,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> dict[str, object]:
        g = self.grant

        def check() -> None:
            if (
                owner != g.owner
                or not session.int
                or command.registration != g.seal
                or cancelled()
            ):
                raise PermissionError("Unrelated reconciliation.")
            g.require(self.pin, self.release, self.trial, self.clock())
            if cancelled():
                raise PermissionError("Disconnected reconciliation.")

        authorize()
        check()
        if command.action == "read":
            if self._attempt.locked():
                raise PermissionError("Check the original ledger independently.")
            # Readiness of the signed instruction only. A closed journal cannot
            # be reopened for a worker snapshot. Owner audit owns final readback.
            return dict(
                status="release",
                lane=1,
                ticket=str(g.ticket),
                cursor=g.key,
                head=g.anchor,
                contacts=0,
            )
        if (
            command.action != "release"
            or command.ticket != g.ticket
            or command.expected != g.key
            or not self._attempt.acquire(blocking=False)
        ):
            raise PermissionError("No matching release instruction.")
        # Never unlock after an attempted operation, even if commit is uncertain.
        # The ticket lock and unique ledger outcome also fence other processes.
        scope = Scope(g.owner, g.study, g.seal, g.issuer)
        args = (g.ticket, g.binding, uuid5(g.ticket, "control-v1/4"), g.anchor)
        # The gateway authenticates and locks the original login in this
        # transaction. Never re-enter session resolution on a second connection
        # while holding those locks.
        with self.factory(owner) as tx:
            check()
            result = tx.evaluation.apply(scope, "release", args)
            if result != g.anchor:
                raise PermissionError("Unconfirmed reservation release.")
            check()
            tx.commit()
        authorize()
        check()
        return {"status": "released"}

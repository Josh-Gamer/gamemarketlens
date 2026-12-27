"""Drive a restricted study through the normal owner transaction boundary.

The service owns the approval, account session and release proof. Never
construct an Approval from an incoming browser request or a packet itself.
No retries, implicit approval, external I/O inside a transaction or new
provider dispatch from a previously recorded creation.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Literal, Protocol
from uuid import UUID, uuid4

from pydantic import Field
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    Rules,
    Triple,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Root,
    Strategic,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_recovery import observe
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Attempt,
    Trace,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services import experiment_request_trace as trace
from game_market_intel.services import experiment_review, experiment_transmission
from game_market_intel.services.experiment_observation import Match, Observation
from game_market_intel.services.experiment_sequence import Admission, State, Statement
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_timing import Timing, stop_cause, transaction
from game_market_intel.storage.postgresql.evaluation_store import (
    EvaluationStore,
    Frame,
    Method,
    Scope,
)

if TYPE_CHECKING:
    from .experiment_fresh_sources import Sources
    from .experiment_origin import Custody
    from .experiment_panel_gate import PanelGate
    from .experiment_reference_gate import Gate
    from .experiment_repair import Association


class Transaction(Protocol):
    @property
    def evaluation(self) -> EvaluationStore: ...
    def commit(self) -> None: ...


type Factory = Callable[[UUID], AbstractContextManager[Transaction]]


@dataclass(frozen=True, repr=False)
class Approval:
    scope: Scope
    trial: UUID
    order: Hash
    budget: Hash
    day: Hash | None
    rules: Rules
    reviewers: Triple

    def match(self, packet: Registration, release: str) -> None:
        for reviewer in self.reviewers:
            _pin(reviewer)
        if (
            packet.seal != self.scope.seal
            or packet.trial != self.trial
            or packet.scope != self.order
            or packet.order.owner != self.scope.owner
            or packet.order.rules.study != self.scope.study
            or packet.order.rules != self.rules
            or not experiment_review.matches_protocol(self.rules.review_protocol)
            or self.scope.release != release
            or packet.deployment != release
            or self.budget != packet.budget.key
            or self.day
            != (packet.budget.daily.receipt if packet.budget.daily else None)
            or len(self.reviewers) != 3
            or len(set(self.reviewers)) != 3
        ):
            raise ValueError("Not the authorized study.")

    def check(self, packet: Registration, at: datetime, release: str) -> None:
        require_utc(at)
        self.match(packet, release)
        packet.require_current(
            at=at,
            expected=self.scope.seal,
            review=self.rules.review_protocol,
            control_config=self.rules.control_config,
            candidate_config=self.rules.candidate_config,
            control=self.rules.control,
            candidate=self.rules.candidate,
        )


class LeaseElapsed(ValueError):
    """Only the local worker lease elapsed. No evidence of dispatch."""


class ReviewElapsed(PermissionError):
    """A review time check failed, distinct from withdrawal or denial."""


class Lease(Frozen):
    permit: UUID = Field(repr=False)
    fence: int = Field(ge=1, strict=True)
    until: datetime
    head: Hash


def _pin(value: object) -> str:
    if (
        type(value) is not str
        or len(value) != 64
        or set(value) - set("0123456789abcdef")
    ):
        raise ValueError("Missing committed head.")
    return value


@dataclass(frozen=True, repr=False)
class Bridge:
    factory: Factory
    registration: Registration
    approval: Approval
    policy: ResearchCostPolicy
    release: Callable[[], str]
    authorize: Callable[[], None]
    clock: Callable[[], datetime]
    # A deployment may withdraw permission for new work independently of
    # session authentication. Prior liabilities still use the latter.
    permit: Callable[[], None] | None = None
    observation_seconds: int = 0
    reference_gate: Gate | None = None
    custody: Custody | None = None
    repair: Association | None = None
    panel_gate: PanelGate | None = None

    def current(self) -> None:
        with trace.step("authorization"):
            self.authorize()
            if self.permit is not None:
                self.permit()
            now, release = self.clock(), self.release()
            if self.repair is not None:
                if self.permit is None:
                    raise PermissionError("Inactive repair.")
                release = self.repair.current(self.registration, release, now)
            self.approval.check(self.registration, now, release)
            self.policy.check_execution()

    def apply(
        self,
        method: Method,
        *args: object,
        reviewed: Action | None = None,
        origin: Worker | None = None,
        fresh: Sources | None = None,
        checkpoint_until: datetime | None = None,
        acceptance_until: datetime | None = None,
        contact: experiment_transmission.ContactWindow | None = None,
    ) -> object:
        if (contact is not None) != (
            method == "contact" and self.registration.continuation is not None
        ):
            raise PermissionError("Missing or misplaced contact timing.")
        cutoff = checkpoint_until
        if self.panel_gate is not None and (
            self.reference_gate is not None
            or self.custody is not None
            or self.registration.order.rules.review_protocol not in PANEL_PROTOCOLS
        ):
            raise PermissionError("Mixed independent panel authority.")
        if cutoff is not None:
            require_utc(cutoff)
            if (
                method != "checkpoint"
                or len(args) != 9
                or (
                    args[6] not in ("inventory", "inputs", "pair")
                    and not (
                        args[6] in ("panel", "review")
                        and self.registration.continuation is not None
                        and (
                            self.panel_gate is not None
                            if self.registration.order.rules.review_protocol
                            in PANEL_PROTOCOLS
                            else self.reference_gate is not None
                        )
                        and self.custody is None
                    )
                )
            ):
                raise PermissionError("Wrong checkpoint deadline.")
        if method == "panel_launch_claim" and acceptance_until is None:
            raise PermissionError("Missing claim deadline.")
        if acceptance_until is not None:
            require_utc(acceptance_until)
            if (
                (method, len(args))
                not in (("panel_launch_claim", 7), ("panel_accept", 9))
                or cutoff is not None
                or self.panel_gate is None
                or acceptance_until > self.panel_gate.until
            ):
                raise PermissionError("Wrong acceptance deadline.")
            # This bounds the write, including the pre-commit check. It is
            # separate from the queue authorization carried by panel_accept.
            cutoff = acceptance_until
        if method == "stage" or (method == "register" and self.repair is not None):
            raise ValueError("Independent deployment mandate required.")
        if (
            method
            in {
                "seen",
                "matches",
                "complete",
                "release",
                "source_result",
                "source_trace",
            }
            or (
                method == "turn"
                and len(args) == 11
                and args[-2] in ("cancel", "finish")
            )
            or (
                method == "supply"
                and len(args) == 10
                and type(args[7]) is int
                and 1 <= args[7] <= len(CALLS)
                and CALLS[args[7] - 1].stage == "revoke"
            )
        ):
            # Authority for recording prior liabilities is distinct from
            # authority for a fresh dispatch. Still require the owner session.
            self.authorize()
            release = self.release()
            if self.repair is not None:
                release = self.repair.match(self.registration, release)
            self.approval.match(self.registration, release)
        else:
            self.current()
            if self.registration.continuation and method == "checkpoint":
                if len(args) < 7:
                    raise PermissionError("Missing checkpoint.")
                if args[6] in ("collection", "strategy"):
                    from .experiment_origin import propose

                    head, kind = args[5], args[6]
                    if (
                        origin is None
                        or origin.bridge is not self
                        or not isinstance(head, str)
                        or not isinstance(kind, str)
                        or args != (*origin.args(head), kind)
                    ):
                        raise PermissionError(
                            "Only the active worker may cite an original."
                        )
                    if (
                        origin.ticket.lane == 1
                        and self.custody is not None
                        and fresh is None
                    ):
                        step, cutoff = propose(
                            origin,
                            self.custody,
                            head,
                            "collection" if kind == "collection" else "strategy",
                        )
                    elif (
                        origin.ticket.lane > 1
                        and self.custody is None
                        and fresh is not None
                    ):
                        from .experiment_fresh_sources import Sources

                        if type(fresh) is not Sources:
                            raise PermissionError("Invalid fresh source review.")
                        step, cutoff = fresh.propose(
                            origin,
                            head,
                            "collection" if kind == "collection" else "strategy",
                        )
                    else:
                        raise PermissionError("No authority for this source lane.")
                    require_utc(cutoff)
                    args = (*args, step.proof, step.payload)
            elif self.registration.continuation and method in (
                "prepare",
                "contact",
                "confirm",
            ):
                linked = (
                    self.registration.order.rules.review_protocol in PANEL_PROTOCOLS
                )
                gate = self.panel_gate if linked else self.reference_gate
                if reviewed is None or gate is None:
                    raise PermissionError(
                        "A referenced model turn requires independent review."
                    )
                with transaction("model_gate"):
                    cutoff = gate.check(self, method, reviewed, args)
                    require_utc(cutoff)
        scope = self.approval.scope
        with (
            transaction("model_unit"),
            trace.step("transaction"),
            self.factory(scope.owner) as tx,
        ):
            if method not in ("supply", "source_result"):
                with transaction("before_sql"):
                    if contact is not None and cutoff is not None:
                        contact.require(self.clock(), cutoff)
                    elif cutoff is not None and self.clock() >= cutoff:
                        stop_cause("review_expired")
                        raise ReviewElapsed("Review expired before write.")
                claiming = method in (
                    "claim",
                    "comparison_resume",
                    "panel_launch_claim",
                )
                with (
                    transaction("claim_sql" if claiming else "model_sql"),
                    trace.step("query"),
                ):
                    result = tx.evaluation.apply(scope, method, args)
                with transaction("precommit"):
                    if contact is not None and cutoff is not None:
                        contact.require(self.clock(), cutoff)
                    elif cutoff is not None and self.clock() >= cutoff:
                        stop_cause("review_expired")
                        raise ReviewElapsed("Review expired during write.")
                with (
                    transaction("claim_commit" if claiming else "model_commit"),
                    trace.step("commit"),
                ):
                    tx.commit()
            else:
                permit = method == "supply"
                with (
                    transaction("permit_sql" if permit else "result_sql"),
                    trace.step("query"),
                ):
                    result = tx.evaluation.apply(scope, method, args)
                with (
                    transaction("permit_commit" if permit else "result_commit"),
                    trace.step("commit"),
                ):
                    tx.commit()
        if cutoff is not None:
            with transaction("model_commit_check"):
                self.current()
                if self.clock() >= cutoff:
                    stop_cause("review_expired")
                    raise ReviewElapsed(
                        "Reconcile committed operation. Review expired."
                    )
            if method == "confirm":
                receipt = experiment_transmission.Confirmation.model_validate_json(
                    json.dumps(result, allow_nan=False)
                )
                return experiment_transmission.Reviewed(
                    **receipt.model_dump(), audit_until=cutoff
                )
        return result

    def register(self) -> None:
        if self.apply("register", self.registration.pack()) is not True:
            raise ValueError("Registration not confirmed.")

    def snapshot(self) -> Snapshot:
        self.current()
        auth = self.approval

        def frames() -> tuple[Frame, ...]:
            with trace.step("transaction"), self.factory(auth.scope.owner) as tx:
                with trace.step("query"):
                    return tx.evaluation.frames(auth.scope)

        if self.observation_seconds:
            data = observe(
                frames,
                self.current,
                lambda: (self.registration.order.closes - self.clock()).total_seconds(),
                self.observation_seconds,
            )
        else:
            data = frames()
        with trace.step("parse"):
            return self.decode_snapshot(data)

    def decode_snapshot(self, data: tuple[Frame, ...]) -> Snapshot:
        auth = self.approval
        snapshot = Snapshot.read(
            self.registration,
            data,
            self.policy,
            seal=auth.scope.seal,
            budget=auth.budget,
            day=auth.day,
        )
        if self.repair is not None:
            self.repair.verify(self.registration, snapshot)
        return snapshot

    def restore(self, statement: Statement) -> tuple[Snapshot, State]:
        snapshot = self.snapshot()
        return snapshot, snapshot.reconstruct(
            self.registration,
            statement,
            self.policy,
            self.approval.reviewers,
            withdrawn=False,
        )

    def enter(self, state: State, permission: UUID, ticket: UUID) -> Ticket:
        if (
            state.registration != self.registration
            or state.reviewers != self.approval.reviewers
            or not isinstance(state.next_step, Admission)
            or (self.repair is not None and state.next_step.lane == 1)
            or not ticket.int
            or not permission.int
        ):
            raise ValueError("Wrong enrollment.")
        started = self.clock()
        bound = state.binding(started)
        until = self.apply("enter", ticket, bound, permission, started)
        if not isinstance(until, datetime):
            raise ValueError("Missing deadline.")
        actual = Ticket(
            ticket=ticket,
            lane=state.next_step.lane,
            binding=bound,
            opens=started,
            deadline=until,
            stopped=None,
        )
        actual.schedule(self.registration.order)
        return actual

    def claim(
        self, ticket: Ticket, head: Hash, *, resume: Hash | None = None
    ) -> Worker:
        # A claim is a standalone observation with a single attempt.
        with Timing(1).turn(), transaction("claim_turn"):
            agent = uuid4()
            initial = ticket.lane == 2 and head == ticket.binding
            if resume is None:
                if initial and self.registration.third is not None:
                    head = ticket.comparison_head(self.registration, agent)
                raw = self.apply("claim", ticket.ticket, ticket.binding, agent)
            else:
                if ticket.lane != 2 or self.registration.comparison is None:
                    raise PermissionError("No authorized comparison.")
                raw = self.apply(
                    "comparison_resume", ticket.ticket, ticket.binding, agent, resume
                )
            return self._worker(ticket, head, agent, raw)

    def source_trace(self, ticket: Ticket, strategy: bool | None) -> Trace:
        """Read current, ordered supplier receipts independently of the lease."""
        packet = self.registration
        order = packet.order
        if not 1 <= ticket.lane <= len(order.selections):
            raise ValueError("Not a research lane.")
        raw = self.apply("source_trace", ticket.ticket, ticket.binding)
        return self.decode_trace(ticket, strategy, raw)

    def decode_trace(self, ticket: Ticket, strategy: bool | None, raw: object) -> Trace:
        packet = self.registration
        order = packet.order
        if not 1 <= ticket.lane <= len(order.selections):
            raise ValueError("Unexpected source lane.")
        if not isinstance(raw, list) or len(raw) > len(CALLS):
            raise ValueError("Invalid source ledger.")
        native = packet.continuation
        path = packet.effective_path(ticket.lane) if native else ()
        attempts = []
        prev = 0
        for offset, row in enumerate(raw):
            if not isinstance(row, dict):
                raise ValueError("Invalid source row.")
            slot = row.get("slot")
            if type(slot) is not int or slot <= prev:
                raise ValueError("Unexpected source order.")
            if native is not None:
                if offset >= len(path) or slot != path[offset]:
                    raise ValueError("Wrong continuation source.")
                call = contacts((slot,))[0]
                later = slot >= HISTORY
            else:
                if slot > len(CALLS):
                    raise ValueError("Unexpected original position.")
                call = CALLS[slot - 1]
                later = slot > 16
            prev = slot
            proof = {k: v for k, v in row.items() if k != "slot"}
            proof["call"] = call.model_dump(mode="json")
            item = Attempt.model_validate_json(json.dumps(proof, allow_nan=False))
            if strategy is None or strategy == later:
                attempts.append(item)
        return Trace(
            version="paired-source-receipts-v1",
            owner=order.owner,
            study=order.rules.study,
            sample=order.selections[ticket.lane - 1].sample,
            approval=order.approval,
            receipts=tuple(attempts),
        )

    def _worker(self, ticket: Ticket, head: Hash, agent: UUID, raw: object) -> Worker:
        lease = Lease.model_validate_json(json.dumps(raw, allow_nan=False))
        require_utc(lease.until)
        if (
            lease.head != head
            or not lease.permit.int
            or ticket.stopped is not None
            or lease.until > ticket.deadline
        ):
            raise ValueError("Lease mismatch.")
        if self.clock() >= lease.until:
            raise LeaseElapsed("Expired lease.")
        return Worker(self, ticket, agent, lease)


@dataclass(frozen=True, repr=False)
class Worker:
    bridge: Bridge
    ticket: Ticket
    agent: UUID
    lease: Lease
    window: experiment_transmission.ContactWindow | None = None

    @property
    def target(self) -> tuple[UUID, str]:
        return self.ticket.ticket, self.ticket.binding

    def args(self, head: Hash) -> tuple[object, ...]:
        if self.bridge.clock() >= self.lease.until:
            stop_cause("lease_expired")
            raise LeaseElapsed("Expired lease.")
        return (*self.target, self.agent, self.lease.fence, self.lease.permit, head)

    def renew(self, head: Hash) -> Worker:
        successor = uuid4()
        if successor == self.agent:
            raise ValueError("Repeated lease identity.")
        raw = self.bridge.apply("renew", *self.args(head), successor)
        new = self.bridge._worker(self.ticket, head, successor, raw)
        if (
            new.lease.fence != self.lease.fence + 1
            or new.lease.permit == self.lease.permit
        ):
            raise ValueError("Unconfirmed worker rotation.")
        return new

    def read(self) -> Journal:
        snapshot = self.bridge.snapshot()
        s = snapshot.slices[-1]
        if s.ticket != self.ticket:
            raise ValueError("Ticket changed.")
        reg = self.bridge.registration
        return Journal.read(
            reg.order,
            s.ticket,
            s.entries,
            s.records,
            head=s.head,
            expected=reg.scope,
            policy=self.bridge.policy,
            registration=reg,
        )

    def prepare(self, action: Action) -> str:
        p = action.proposal
        if action.kind != ("skip" if p.request is None else "prepare"):
            raise ValueError("Not a proposal.")
        p.check(self.bridge.policy)
        return _pin(
            self.bridge.apply(
                "prepare",
                *self.args(action.head),
                p.operation,
                p.sample,
                p.position,
                p.slot,
                p.proof,
                p.checksum,
                p.content,
                reviewed=action,
            )
        )

    def trace(self, *, strategy: bool = False) -> Trace:
        return self._trace(strategy)

    def native_receipts(self) -> Trace:
        """Read both phases without merging unrelated acquisition windows."""
        if self.bridge.registration.continuation is None:
            raise ValueError("Native source receipt unavailable.")
        return self._trace(None)

    def _trace(self, strategy: bool | None) -> Trace:
        return self.bridge.source_trace(self.ticket, strategy)

    def cite(self, head: Hash, kind: Literal["collection", "strategy"]) -> str:
        """Request one derived link. No custody payload from the caller."""
        if self.bridge.registration.continuation is None or kind not in (
            "collection",
            "strategy",
        ):
            raise PermissionError("Not a source reference.")
        return _pin(
            self.bridge.apply("checkpoint", *self.args(head), kind, origin=self)
        )

    def seal_fresh(
        self, head: Hash, kind: Literal["collection", "strategy"], sources: Sources
    ) -> str:
        if self.bridge.registration.continuation is None or self.ticket.lane <= 1:
            raise PermissionError("Not a new target.")
        return _pin(
            self.bridge.apply(
                "checkpoint", *self.args(head), kind, origin=self, fresh=sources
            )
        )

    def checkpoint(self, step: Checkpoint, *, until: datetime | None = None) -> str:
        if step.kind in ("collection", "strategy"):
            if self.bridge.registration.continuation is not None:
                raise PermissionError(
                    "Ordinary collection not permitted on this route."
                )
            record = (
                Root.model_validate_json(step.payload)
                if step.kind == "collection"
                else Strategic.model_validate_json(step.payload)
            )
            if (
                record.key != step.proof
                or record.trace != self.trace(strategy=step.kind == "strategy")
                or not record.trace.receipts
                or not all(r.confirmed for r in record.trace.receipts)
            ):
                raise ValueError("Unreconciled source receipts.")
        return _pin(
            self.bridge.apply(
                "checkpoint",
                *self.args(step.head),
                step.kind,
                step.proof,
                step.payload,
                checkpoint_until=until,
            )
        )

    def issue(self, action: Action, attempt: int, identifier: UUID) -> str:
        return _pin(
            self.bridge.apply(
                "contact",
                *self.args(action.head),
                action.proposal.operation,
                attempt,
                identifier,
                reviewed=action,
                contact=self.window,
            )
        )

    def confirm(
        self, action: Action, attempt: int, identifier: UUID
    ) -> experiment_transmission.Confirmation:
        result = self.bridge.apply(
            "confirm",
            *self.args(action.head),
            action.proposal.operation,
            attempt,
            identifier,
            reviewed=action,
        )
        if self.bridge.registration.continuation:
            if not isinstance(result, experiment_transmission.Reviewed):
                raise PermissionError("No independent confirmation.")
            return result
        parsed = experiment_transmission.Confirmation.model_validate_json(
            json.dumps(result, allow_nan=False)
        )
        return parsed

    def seen(
        self, action: Action, identifier: UUID, remote: ModelExecutionObservation
    ) -> None:
        if (
            self.bridge.apply(
                "seen",
                *self.target,
                action.proposal.operation,
                action.head,
                identifier,
                remote.model_dump(mode="json"),
            )
            is not True
        ):
            raise ValueError("Unconfirmed binding.")

    def receipt(
        self, identifier: UUID, result: Observation, final: str | None
    ) -> Journal | Match:
        """Never reopen a withdrawn study for settlement of an earlier contact."""
        if self.bridge.clock() >= self.ticket.deadline:
            return self.match(identifier, result, final)
        try:
            return self.read()
        except DBAPIError as exc:
            # SELECT INTO STRICT finds no active roster after a stop. No
            # automatic recovery after transport, identity or commit errors.
            if getattr(exc.orig, "sqlstate", None) != "P0002":
                raise
        except PermissionError:
            # A lost dispatch permission leaves the original liability.
            # apply() still authenticates the same session and deployment.
            pass
        return self.match(identifier, result, final)

    def match(self, identifier: UUID, result: Observation, final: str | None) -> Match:
        proof = result.proof(final)
        action = result.action
        if (
            self.bridge.apply(
                "matches",
                *self.target,
                action.proposal.operation,
                action.head,
                identifier,
                proof,
            )
            is not True
        ):
            raise ValueError("Contact not independently confirmed.")
        return Match(action.head, proof)

    def complete(
        self, action: Action, identifier: UUID, bill: Row, document: bytes
    ) -> str:
        return _pin(
            self.bridge.apply(
                "complete",
                *self.target,
                action.proposal.operation,
                action.head,
                identifier,
                bill,
                document,
            )
        )

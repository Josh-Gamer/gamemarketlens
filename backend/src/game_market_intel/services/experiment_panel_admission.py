"""Independently verify two withdrawn research lanes before blind work.

An R2 enrollment contains no executable research tickets. Read only the
restricted research and accounting views and compare a second transaction's
digests. R5 and R6 require a complete, separately authorized R4 cell.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING

from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    ExcludedReview,
    OrderedHistory,
    PanelHistory,
    UnresolvedChoice,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.research_reports.strategy_contract import Hash

from . import experiment_panel_accounts
from . import experiment_request_trace as trace
from .experiment_bridge import Bridge
from .experiment_cited_round import Round
from .experiment_closed_pair import restore_fresh
from .experiment_confirmation import Confirmations
from .experiment_panel_cell import inherit
from .experiment_panel_projection import project_panel
from .experiment_reference_gate import REFERENCE_TTL
from .experiment_sealed_restore import restore
from .experiment_snapshot import Frame, Snapshot
from .experiment_statement import independent

if TYPE_CHECKING:
    from game_market_intel.research_reports.quality_pair.experiment_accounting import (
        Record,
    )

    from .experiment_panel_comparison import Unit
    from .experiment_panel_preflight import Measurement
    from .experiment_panel_runtime import PanelGrant
    from .experiment_successor import Position, Successor


class _Binding(Frozen):
    seal: Hash
    binding: Hash
    paid: int = Field(strict=True, ge=0)
    signatures: tuple[Hash, Hash]
    closed: tuple[datetime, datetime]
    opened: datetime
    withdrawn: datetime
    heads: tuple[Hash, Hash]
    excluded: ExcludedReview | None = None
    prior_combined: ExcludedReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_ordered: OrderedHistory | None = None
    prior_citation: ExcludedReview | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_choice: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_launch: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    prior_inline: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    prior_blocks: UnresolvedChoice | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    def attach(self, history: PanelHistory, grant: PanelGrant) -> PanelHistory:
        """Preserve all earlier liabilities independently of voting eligibility."""
        if history.exclusions or history.prior_ordered is not None or history.contacts:
            raise ValueError("Earlier charges already attached.")
        if (grant.protocol == CHOICE) != (self.prior_citation is not None):
            raise ValueError("Missing or unexpected R5 settlement.")
        if (
            grant.allocated != (self.prior_choice is not None)
            or (grant.inline or grant.blocks) != (self.prior_launch is not None)
            or grant.blocks != (self.prior_inline is not None)
            or grant.renewed != (self.prior_blocks is not None)
        ):
            raise ValueError("Missing or unexpected unresolved R6 execution.")
        linked = history.model_copy(
            update={
                "excluded": self.excluded,
                "prior_combined": self.prior_combined,
                "prior_ordered": self.prior_ordered,
                "prior_citation": self.prior_citation,
                "prior_choice": self.prior_choice,
                "prior_launch": self.prior_launch,
                "prior_inline": self.prior_inline,
                "prior_blocks": self.prior_blocks,
            }
        )
        reserved = {
            self.seal,
            self.binding,
            *self.signatures,
            *self.heads,
            grant.seal,
            grant.approval,
            grant.history,
            grant.projection,
            grant.ledger,
        }
        identities = {grant.trial, grant.study, grant.owner, grant.ticket}
        for choice in linked.contacts:
            if (
                grant.protocol != CHOICE
                or grant.execution is None
                or choice.identities & identities
                or choice.pins & (reserved | {grant.execution})
            ):
                raise ValueError("Conflicting historical execution.")
            identities.update(choice.identities)
            reserved.update(choice.pins)
        for failed in linked.exclusions:
            if grant.trial in failed.identities or failed.pins & reserved:
                raise ValueError("Reused historical panel evidence.")
        if self.prior_ordered is not None and (
            grant.trial in self.prior_ordered.identities
            or self.prior_ordered.pins & reserved
        ):
            raise ValueError("Conflicting ordered panel evidence.")
        return linked


def _fingerprint(rows: tuple[Frame, ...], *, bodies: bool) -> Hash:
    # Addresses repeat across studies. Preserve multiplicity and hash the
    # complete tuple, including the immutable operation in each ledger row.
    pins = []
    for name, lane, index, fields, raw in rows:
        if type(lane) is not int or type(index) is not int or type(fields) is not dict:
            raise ValueError("Malformed panel address.")
        code = None
        if raw is not None:
            if type(raw) is not bytes or (not bodies and len(raw) != 32):
                raise ValueError("Malformed panel receipt.")
            code = sha256(raw).hexdigest() if bodies else raw.hex()
        pins.append(digest([name, lane, index, fields, code]))
    if not pins:
        raise ValueError("Empty panel receipt.")
    return digest(sorted(pins))


def _read(
    bridge: Bridge,
    grant: PanelGrant,
    *,
    bodies: bool,
    witness: tuple[Unit, ...] | None = None,
    until: datetime | None = None,
) -> tuple[Frame, ...]:
    if witness is not None and (bodies or not grant.blocks or not grant.preview):
        raise PermissionError("Preview attestation only.")
    stage: trace.Stage = "history_read" if bodies else "readback"

    def read(projection: str, *, comparing: bool = True) -> tuple[Frame, ...]:
        # The protected gateway requires a fresh transaction for each call.
        # Bind every unit to the same grant, then check the historical digest.
        bridge.current()
        queue = grant.queue(bridge.registration, bridge.release())
        queue._session(bridge)
        with (
            trace.step("transaction"),
            bridge.factory(grant.owner) as tx,
            trace.step("comparison_read" if comparing else stage),
        ):
            if until is not None and bridge.clock() >= until:
                raise TimeoutError("Expired preview before query.")
            rows = tx.evaluation.panel_research(
                queue.scope,
                grant.ticket,
                grant.history,
                projection,
                grant.ledger,
                bodies=bodies,
                preview=grant.preview is True,
            )
        bridge.current()
        return rows

    if witness is not None:
        from .experiment_panel_comparison import attest

        if until is None:
            raise PermissionError("Missing comparison deadline.")
        with trace.step("comparison_query"):
            attest(witness, read, bridge.clock, until)
    return read(grant.projection, comparing=False)


def verify_history(
    bridge: Bridge,
    grant: PanelGrant,
    fingerprint: Hash,
    *,
    witness: tuple[Unit, ...] | None = None,
    largest: int = 0,
    until: datetime | None = None,
) -> None:
    from .experiment_panel_comparison import ReceiptError

    if grant.preview is True and grant.blocks and not witness:
        raise ReceiptError("receipt_missing")
    if witness is not None and max((u.largest for u in witness), default=0) != largest:
        raise ReceiptError("receipt_binding")
    rows = _read(bridge, grant, bodies=False, witness=witness, until=until)
    if witness is not None and not rows:
        raise ReceiptError("receipt_missing")
    if _fingerprint(rows, bodies=False) != fingerprint:
        if witness is not None:
            raise ReceiptError("receipt_digest")
        raise PermissionError("Historical binding changed.")


def _split(
    rows: tuple[Frame, ...],
) -> tuple[_Binding, tuple[Frame, ...], tuple[Frame, ...], tuple[Frame, ...]]:
    binding = None
    first: list[Frame] = []
    second: list[Frame] = []
    accounts: list[Frame] = []
    for item in rows:
        tag, n, i, info, content = item
        if tag == "binding" and binding is None and (n, i, content) == (0, 0, None):
            binding = _Binding.model_validate_json(json.dumps(info, allow_nan=False))
        elif tag.startswith("first_"):
            first.append((tag[6:], n, i, info, content))
        elif tag.startswith("second_"):
            second.append((tag[7:], n, i, info, content))
        elif tag in ("research", "panel") and content is None:
            accounts.append(item)
        else:
            raise ValueError("Foreign history row.")
    if binding is None or not first or not second or len(accounts) != 50:
        raise ValueError("Incomplete historical binding.")
    return binding, tuple(first), tuple(second), tuple(accounts)


def _original(rows: tuple[Frame, ...], stamp: _Binding) -> Registration:
    (raw,) = (r[4] for r in rows if r[:3] == ("packet", -1, 0))
    if raw is None or sha256(raw).hexdigest() != stamp.seal:
        raise ValueError("Unbound prior packet.")
    old = Registration.model_validate_json(raw)
    if old.pack() != raw or old.frozen is None or old.continuation is None:
        raise ValueError("Missing frozen trial.")
    sealed = old.continuation.sealed
    if sealed is None or sealed.receipt != stamp.signatures[0]:
        raise ValueError("Different first-lane sign-off.")
    return old


def _previous(
    lane: Successor,
    old: Registration,
    stamp: _Binding,
    first: tuple[Frame, ...],
    second: tuple[Frame, ...],
) -> CitedPanel:
    b = lane.study.bridge
    pair = Snapshot.read(
        old,
        second,
        b.policy,
        seal=stamp.seal,
        budget=old.budget.key,
        day=old.budget.daily.receipt if old.budget.daily else None,
    )
    pointer, part = pair.slices
    if (
        lane.data.following != lane.plan
        or lane.plan.ticket != part.ticket.ticket
        or lane.plan.sample != old.targets[1].sample
        or (pointer.head, part.head) != stamp.heads
        or (pointer.ticket.stopped, part.ticket.stopped) != stamp.closed
        or any(c.received is None for c in pair.events)
    ):
        raise ValueError("Unconfirmed research closure.")
    journal = Journal.read(
        old.order,
        part.ticket,
        part.entries,
        part.records,
        expected=old.scope,
        head=part.head,
        policy=b.policy,
        registration=old,
    )
    cases = (
        restore(lane.data, old, first, b.policy, stamp.opened),
        restore_fresh(
            old, journal, b.policy, at=stamp.opened, history=lane.plan.history
        ),
    )
    panel = CitedPanel(
        old.order, cases, b.approval.reviewers, stamp.opened, old, stamp.heads, False
    )
    if panel.key != stamp.binding:
        raise ValueError("Different original panel.")
    return panel


class PanelPreviewError(ValueError):
    """Expose only a bounded phase through the diagnostic allowlist."""

    def __init__(self, stage: str) -> None:
        super().__init__("Panel preflight stopped.")
        self.stage = stage


class PreviewDenied(PermissionError):
    """Preserve the authorization refusal and identify its safe phase."""

    def __init__(self, stage: str) -> None:
        super().__init__("Restricted panel preflight denied.")
        self.stage = stage


def _authority(lane: Successor, grant: PanelGrant) -> tuple[datetime, datetime]:
    b = lane.study.bridge
    reg = b.registration
    observed = b.clock()
    until = min(observed + REFERENCE_TTL, grant.deadline, reg.order.closes)
    if (
        lane.study.panel != grant
        or lane.study.roster.synthetic
        or lane.study.roster.registration != reg.seal
        or b.reference_gate is not None
        or b.panel_gate is not None
        or b.custody is not None
        or observed >= until
    ):
        raise PermissionError("Unapproved independent panel.")
    lane.review.bind(reg)
    source = lane.review.order.lanes[0].retained
    if source is None:
        raise PermissionError("Missing signed source trace.")
    return observed, until


def _history(
    lane: Successor, grant: PanelGrant, rows: tuple[Frame, ...]
) -> tuple[_Binding, PanelHistory, Record, CitedPanel]:
    b = lane.study.bridge
    reg = b.registration
    stamp, first, second, accounts = _split(rows)
    old = _original(second, stamp)
    with trace.step("books"):
        history, held = experiment_panel_accounts.read(
            old, b.policy, stamp.binding, accounts, stamp.paid
        )
    history = stamp.attach(history, grant)
    if (
        history.pin(held, reg.order, reg.budget, grant.ticket, grant.deadline)
        != grant.history
        or history.heads != stamp.heads
        or history.withdrawn != stamp.withdrawn
        or history.ticket.opens != stamp.opened
        or tuple(item.closed for item in grant.lanes) != stamp.closed
    ):
        raise PermissionError("Unverified historical costs or timing.")
    with trace.step("reconstruction"):
        previous = _previous(lane, old, stamp, first, second)
    return stamp, history, held, previous


def _project(
    lane: Successor,
    grant: PanelGrant,
    previous: CitedPanel,
    stamp: _Binding,
    opened: datetime,
) -> CitedPanel:
    b = lane.study.bridge
    reg = b.registration
    panel = project_panel(
        previous,
        reg,
        grant.lanes,
        expected=grant.projection,
        heads=stamp.heads,
        signatures=stamp.signatures,
        withdrawn=stamp.withdrawn,
        opened=opened,
        at=b.clock(),
        allocation=lane.review.order.key,
    )
    if grant.execution is None:
        return panel
    return replace(
        panel, execution=grant.execution, inline=grant.inline, blocks=grant.blocks
    )


def preview(
    lane: Successor, grant: PanelGrant, *, started: datetime
) -> tuple[Measurement, datetime]:
    """Keep a single observation through binding, readback and final authorization."""
    from game_market_intel.authentication.business_session import current_authorization

    from .experiment_panel_comparison import Comparison
    from .experiment_panel_preflight import PanelSchemaError, measure

    stage = "authority"
    try:
        if grant.preview is not True:
            raise PermissionError("Separate preflight grant required.")
        b = lane.study.bridge
        with trace.step("authorization"):
            observed, _ = _authority(lane, grant)
            proof = current_authorization()
            limits = {
                "observation": started + REFERENCE_TTL,
                "ticket": grant.deadline,
                "order": b.registration.order.closes,
            }
            if proof is not None:
                limits["session"] = proof.admission_deadline
            source, until = min(limits.items(), key=lambda pair: pair[1])
            trace.preview_limit(source, until)
            if not started <= observed < until:
                raise TimeoutError("Expired before history.")
        stage = "history"
        rows = _read(b, grant, bodies=True, until=until)
        pin = _fingerprint(rows, bodies=True)
        # Unlike position(), fail closed on ANY cell frame in this projection.
        stamp, history, _, previous = _history(lane, grant, rows)
        if history.prior_ordered is None or grant.predecessor is None:
            raise ValueError("Missing authorized English cell.")
        stage = "projection"
        with trace.step("projection"):
            copied = _project(lane, grant, previous, stamp, b.clock())
        stage = "candidates"
        with trace.step("candidates"):
            comparison = Comparison() if grant.blocks else None
            if comparison is not None:
                report = measure(copied, grant.ticket, b.policy, comparison=comparison)
                if grant.renewed:
                    summary = report.summary
                    if (
                        summary is None
                        or summary.pairs != 66
                        or summary.measured_pairs != summary.pairs
                        or not summary.valid_counts()
                    ):
                        raise PanelSchemaError("schema_metrics_unavailable")
                with trace.step("comparison_encode"):
                    witness = comparison.binding(
                        grant.projection, renewed=grant.renewed
                    )
            else:
                report = measure(copied, grant.ticket, b.policy)
                witness = None
        stage = "readback"
        verify_history(
            b, grant, pin, witness=witness, largest=report.largest, until=until
        )
        stage = "deadline"
        b.current()
        if not observed <= b.clock() < until:
            raise TimeoutError("Expired preflight observation.")
        return report, until
    except PermissionError as exc:
        raise PreviewDenied(stage) from exc
    except ResearchCostUnavailable as exc:
        # SessionAuthorizationRequired also derives from this class.
        if type(exc) is not ResearchCostUnavailable:
            raise
        raise PanelPreviewError(stage) from exc
    except (ValueError, TypeError, LookupError, TimeoutError, SQLAlchemyError) as exc:
        raise PanelPreviewError(stage) from exc


def position(lane: Successor, grant: PanelGrant) -> Position:
    """Replay R1 only as evidence. Only the separately bound R2 may execute."""
    from .experiment_panel_gate import PanelGate, require_observation
    from .experiment_successor import Position, Prior

    if grant.preview is not None:
        raise PermissionError("No execution from a preflight grant.")
    b = lane.study.bridge
    observed, until = _authority(lane, grant)
    reg = b.registration
    # A worker may rebuild several independent snapshots. Only these two
    # bounds apply throughout the operation. The read fence remains local.
    trace.limit(grant.deadline, reg.order.closes)
    source = lane.review.order.lanes[0].retained
    if source is None:
        raise PermissionError("Missing signed source trace.")
    snap = b.snapshot()
    independent(b, snap)
    if len(snap.slices) not in (2, 3):
        raise PermissionError("Missing panel pointers.")
    rows = _read(b, grant, bodies=True)
    pin = _fingerprint(rows, bodies=True)
    cells = tuple(r for r in rows if r[0].startswith("cell_"))
    stamp, history, held, previous = _history(
        lane, grant, tuple(r for r in rows if not r[0].startswith("cell_"))
    )
    verify_history(b, grant, pin)
    ticket = snap.slices[2].ticket if len(snap.slices) == 3 else None
    opened = ticket.opens if ticket else b.clock()
    with trace.step("projection"):
        copied = _project(lane, grant, previous, stamp, opened)
    with trace.step("inheritance"):
        copied = inherit(previous, copied, grant, stamp, cells, b.policy)
    a, c = copied.cases
    prior = Prior(snap.slices[0].head, source.report, grant.projection, a)
    vote = None
    gate = None
    if ticket is not None:
        if ticket.ticket != grant.ticket or ticket.deadline > grant.deadline:
            raise PermissionError("Unbound panel ticket.")
        until = min(until, ticket.deadline)
        vote = Round.read(copied, snap, b)
        if ticket.stopped is None:
            Confirmations(b).active(reg.seal, ticket)
            gate = PanelGate(grant, copied, history, held, snap, observed, until, pin)
    b.current()
    hard_stop = min(grant.deadline, reg.order.closes)
    if ticket is not None:
        hard_stop = min(hard_stop, ticket.deadline)
    require_observation(observed, b.clock(), until, hard_stop)
    return Position(
        snap,
        prior,
        vote.journal if vote else None,
        panel_gate=gate,
        second=c,
        vote=vote,
    )

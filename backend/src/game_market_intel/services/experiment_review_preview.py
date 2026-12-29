"""Synthetic-only paired sizing and pre-reservation checks for light ballots.

A separately pinned preview covers both orientations, not two billable calls.
Only ephemeral sizing nonces are reproducible. Rebuild the chosen request from
the actual proposal nonce and preceding journal before comparing SDK bytes.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import uuid5

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.research_reports.quality_pair.experiment_review_budget import (
    ReviewBudget,
)
from game_market_intel.research_reports.quality_pair.experiment_review_wire import (
    VERSION,
    ReviewWire,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Request,
    _request,
    _texts,
)
from game_market_intel.research_reports.strategy_contract import Hash

from .experiment_panel import _recover, _replay, _start
from .experiment_panel_preflight import _block_schema, _measure, _sides
from .experiment_review_audit import ReviewRun, witness_scope


def _scope(run: ReviewRun, policy: ResearchCostPolicy, at: datetime) -> Hash:
    require_utc(at)
    reg, ticket, panel = run.registration, run.ticket, run.panel
    if policy.synthetic is not True or panel.synthetic is not True:
        raise PermissionError("Synthetic review only.")
    if (
        reg.witness != witness_scope(ticket)
        or ticket.lane != 0
        or ticket.binding != panel.key
        or ticket.stopped is not None
        or ticket.opens != panel.opened
        or not ticket.opens <= at < ticket.deadline <= panel.batch.closes
        or any(not c.plan.at <= at < c.plan.deadline for c in panel.cases)
        or len(reg.contexts) != 33
        or not run.inherited.identities.isdisjoint(reg.contexts)
        or "0" * 64 in reg.contexts
        or len(set(reg.contexts)) != 33
    ):
        raise ValueError("Inactive light preview.")
    operations = {uuid5(ticket.ticket, f"blind-v1/{n}") for n in range(1, 37)}
    if (
        len(operations | {ticket.ticket}) != 37
        or not (operations | {ticket.ticket}).isdisjoint(run.history.operations)
        or type(policy) is not ResearchCostPolicy
        or policy != calibrated_cost_policy(synthetic=True)
    ):
        raise ValueError("Different synthetic panel or pricing.")
    quote = ReviewBudget.worst_case(history=run.history, expected_history=reg.history)
    if quote.over or quote.net_nano < 0:
        raise ValueError("Insufficient review budget.")
    return digest(
        [
            "paired-preview-v1",
            VERSION,
            blind_wire.SDK_VERSION,
            blind_wire.POLICY.limit,
            reg.commitment,
            policy.model_dump(mode="json"),
            quote.commitment,
        ]
    )


@dataclass(frozen=True, slots=True, repr=False)
class ReviewPreview:
    scope: Hash
    # Ordered by position, then left and right. No text or private codebook.
    probes: tuple[tuple[Hash, int, int], ...]

    @property
    def commitment(self) -> Hash:
        return digest([self.scope, self.probes])

    @classmethod
    def measure(
        cls, run: ReviewRun, policy: ResearchCostPolicy, *, expected: Hash, at: datetime
    ) -> "ReviewPreview":
        """No provider, vote, reservation or permission to execute."""
        scope = _scope(run, policy, at)
        if run.entries or run.records or run.cuts or run.pins:
            raise ValueError("Late light preview.")
        run._load(policy, expected)
        panel = run.panel
        run.inherited.check(panel.key, panel.cases[0])
        ticket = run.ticket.ticket
        rows: list[tuple[Hash, int, int]] = []

        def record(position: int, ask: Request, native: Row, size: int) -> None:
            operation = uuid5(ticket, f"blind-v1/{position}")
            side = ask.packet.assignment.candidate
            direction = ("left", "right")[len(rows) % 2]
            if (position, side) != (4 + len(rows) // 2, direction):
                raise ValueError("Misordered light preview.")
            wire = ReviewWire.build(ask, operation, synthetic=True)
            wire.verify_envelope(ask, native)
            _block_schema(wire.envelope["text"]["format"]["schema"], "candidate")
            rows.append((wire.commitment, size, len(wire.body)))

        _measure(panel, ticket, policy, synthetic_check=record)
        if len(rows) != 66 or len({row[0] for row in rows}) != 66:
            raise ValueError("Incomplete light preview.")
        return cls(scope, tuple(rows))

    def prepare(
        self,
        run: ReviewRun,
        action: Action,
        policy: ResearchCostPolicy,
        *,
        expected: Hash,
        at: datetime,
    ) -> tuple[Request, ReviewWire]:
        """Resolve the next simulated call only. Check SDK bytes before delivery."""
        if (
            self.commitment != expected
            or self.scope != _scope(run, policy, at)
            or len(self.probes) != 66
        ):
            raise ValueError("Changed light preview.")
        p = action.proposal
        pos = len(run.records) + 1
        ticket = run.ticket.ticket
        if (
            action.kind != "prepare"
            or action.head != run.head
            or not 4 <= pos <= 36
            or p.position != pos
            or p.operation != uuid5(ticket, f"blind-v1/{pos}")
            or p.request is None
            or not p.request.nonce
            or any(p.request.nonce in _sides(ticket, n) for n in range(4, 37))
            or p.parser is not None
            or not run.entries
            or run.entries[-1].recorded > at
        ):
            raise ValueError("Wrong light proposal.")
        p.check(policy)
        registration = run.registration.commitment
        journal = (
            run._prefix(policy, registration, at)
            if pos % 3 == 0
            else run._load(policy, registration)
        )
        if (
            len(journal.checkpoints) != 1
            or journal.checkpoints[0].kind != "panel"
            or journal.checkpoints[0].content != _start(run.panel)
            or journal.checkpoints[0].evidence != run.panel.key
            or any(step.state != "done" for step in journal.steps)
            or run.cuts != run._checkpoints()
        ):
            raise ValueError("Incomplete light prefix.")
        history, _ = _recover(journal, run.panel)
        progress, requests = run.panel.inspect(
            history, expected=run.panel.key, at=at, nonce=p.request.nonce
        )
        run._bound_votes(requests, history)
        ask = progress.next_vote
        replayed = _replay(run.panel, journal, policy, history, progress, requests)
        if (
            not ask
            or not isinstance(replayed, Action)
            or replayed != action
            or replayed.proposal.content != p.content
        ):
            raise ValueError("Wrong light request.")
        wire = ReviewWire.build(ask, p.operation, synthetic=True)
        wire.verify_envelope(ask, p.request.envelope)
        # The sizing nonce cannot substitute for a ballot nonce. Rebuild its
        # exact masked exemplar separately from the same authenticated case.
        assignment = ask.packet.assignment
        view = assignment.display
        index = 0 if assignment.candidate == "left" else 1
        seeds = _sides(ticket, pos)
        case = next(c for c in run.panel.cases if c.inputs.spec.sample == ask.sample)
        stage = view.stage
        if stage != "first_visible" and stage != "raw":
            raise ValueError("Invalid light stage.")
        texts = _texts(case.restore(at), stage, view.language)
        if texts is None:
            raise ValueError("Invalid light material or nonce.")
        probe = _request(
            case,
            texts,
            stage,
            view.language,
            view.reviewer,
            ask.ordinal,
            seeds[index],
            digest(["size-only", run.panel.key]),
            blocks=True,
        )
        check = ReviewWire.build(probe, p.operation, synthetic=True)
        native_size = len(blind_wire.request_body(p.request.envelope))
        if (
            probe.packet.assignment != assignment
            or len(check.body) != len(wire.body)
            or self.probes[(pos - 4) * 2 + index]
            != (check.commitment, native_size, len(wire.body))
        ):
            raise ValueError("Changed light direction or size.")
        return ask, wire

"""Persistent blind rounds. No ballot history or nonce goes into the wire.

Checkpoints and proposals stay internal. Only a separate confirmed dispatch
can release the request envelope. Unknown charges and failed ballots stop
this path, including after a worker restart.
"""

from __future__ import annotations

from dataclasses import dataclass
from secrets import token_hex
from uuid import uuid5

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_blind import Response
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    PANEL_PROTOCOLS,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_summary import (
    closure_fields,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
    Proposal,
    answered,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    DispatchPanel,
    Progress,
    Receipt,
    require_dispatch,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Request as Ballot,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_review import (
    _checked_envelope,
    matches_protocol,
)


@dataclass(frozen=True, repr=False)
class Reviewed:
    history: tuple[Receipt, ...]
    assessment: Progress


def _references(panel: DispatchPanel) -> dict[str, tuple[Hash, Hash, Hash]]:
    if isinstance(panel, CitedPanel) and panel.inherited is not None:
        return {"inherited": panel.inherited.references}
    return {}


def _start(panel: DispatchPanel) -> bytes:
    return encoded(
        dict(
            version="paired-panel-v1",
            batch=panel.batch.key,
            reviewers=panel.reviewers,
            opened=panel.opened.isoformat(),
            cases=[x.key for x in panel.cases],
            **_references(panel),
        )
    ).encode()


def _finish(panel: DispatchPanel, result: Reviewed) -> bytes:
    return encoded(
        dict(
            version="paired-review-v1",
            panel=panel.key,
            root=result.assessment.root,
            ballots=[vote.model_dump(mode="json") for vote in result.history],
            skipped=[[str(s), i] for s, i in result.assessment.skipped],
            **_references(panel),
            **closure_fields(panel, result.assessment),
        )
    ).encode()


def _recover(
    journal: Journal, panel: DispatchPanel
) -> tuple[tuple[Receipt, ...], Hash]:
    value = panel.batch.rules.review_protocol
    linked = value in PANEL_PROTOCOLS
    if panel.key != journal.ticket.binding or not matches_protocol(
        value, synthetic=isinstance(panel, CitedPanel) and panel.synthetic
    ):
        raise ValueError("Different review scope.")
    schema = LinkedResponse if linked else Response
    votes = []
    nonce = token_hex(32)
    for step in journal.steps:
        request = step.request
        if request is None:
            continue
        if not request.nonce:
            raise ValueError("Missing review nonce.")
        if step.state != "done":
            nonce = request.nonce
            break
        reply = answered(step)
        if not reply.review_seal:
            raise ValueError("Missing sealed rating.")
        votes.append(
            Receipt(
                nonce=request.nonce,
                request=step.ledger.pin,
                context=digest(["private-context-v1", reply.remote.response_id]),
                accounting=step.ledger.binding(),
                response=schema.model_validate_json(encoded(reply.value)),
                sealed=reply.review_seal,
            )
        )
    return tuple(votes), nonce


def advance(
    panel: DispatchPanel, journal: Journal, policy: ResearchCostPolicy
) -> Checkpoint | Action | Reviewed:
    """Reconstruct votes, outcomes and required arbitration in frozen order."""
    require_dispatch(panel, synthetic=policy.synthetic)
    ticket = journal.ticket
    pinned = ticket.binding
    batch = panel.batch
    if (
        ticket.lane != 0
        or ticket.opens != panel.opened
        or ticket.deadline > batch.closes
        or pinned != panel.key
        or not matches_protocol(batch.rules.review_protocol, synthetic=policy.synthetic)
    ):
        raise ValueError("Unapproved review panel.")
    payload = _start(panel)
    marks = journal.checkpoints
    if not marks:
        if ticket.stopped is not None:
            raise ValueError("Closed panel.")
        if isinstance(panel, CitedPanel) and panel.inherited is not None:
            from .experiment_panel_preflight import check_remaining

            check_remaining(panel, ticket.ticket, policy)
        panel.advance((), expected=pinned, at=panel.opened)
        return Checkpoint("panel", journal.head, pinned, payload)
    if (
        marks[0].kind != "panel"
        or marks[0].content != payload
        or marks[0].evidence != pinned
    ):
        raise ValueError("Different panel contents.")
    history, nonce = _recover(journal, panel)
    final, verified = panel.inspect(
        history, expected=pinned, at=panel.opened, nonce=nonce
    )
    return _replay(panel, journal, policy, history, final, verified)


def _replay(
    panel: DispatchPanel,
    journal: Journal,
    policy: ResearchCostPolicy,
    history: tuple[Receipt, ...],
    final: Progress,
    verified: tuple[Ballot, ...],
) -> Checkpoint | Action | Reviewed:
    """Match every position after inspection, including inherited and skipped rows."""
    ticket = journal.ticket
    pinned = ticket.binding
    batch = panel.batch
    marks = journal.checkpoints
    cursor = 0
    cell = panel.inherited if isinstance(panel, CitedPanel) else None
    root = cell.root if cell else pinned
    references = cell.references if cell else ()
    sequence = (
        (s.sample, ordinal)
        for start in (1, 10)
        for s in batch.selections
        for ordinal in range(start, start + 9)
    )
    for pos, (sample, ordinal) in enumerate(sequence, 1):
        op = uuid5(ticket.ticket, f"blind-v1/{pos}")
        req: Request | None = None
        if pos <= len(references):
            proof = references[pos - 1]
        elif (sample, ordinal) in final.skipped:
            proof = digest(["panel-no-call-v1", pinned, str(sample), ordinal, root])
        else:
            ask = verified[cursor] if cursor < len(verified) else final.next_vote
            if not ask or (ask.sample, ask.ordinal, ask.previous) != (
                sample,
                ordinal,
                root,
            ):
                raise ValueError("Wrong anonymous review position.")
            _, envelope = _checked_envelope(
                panel, ask, op, charges()[22 + ordinal], policy
            )
            req = Request(nonce=ask.nonce, envelope=envelope)
            proof = ask.key
        proposed = Proposal(op, sample, pos, ordinal + 23, proof, req)
        step = compare(journal, proposed, policy)
        if isinstance(step, Action):
            return step
        if req:
            if cursor >= len(history):
                raise ValueError("Missing receipt.")
            root = digest([root, history[cursor].model_dump(mode="json")])
            cursor += 1
    if cursor != len(history) or root != final.root:
        raise ValueError("Inconsistent blind results.")
    counted = len(history) + len(final.skipped) + len(references)
    if final.next_vote or counted != len(journal.steps):
        raise ValueError("Incomplete review.")
    result = Reviewed(history, final)
    report = _finish(panel, result)
    if len(marks) == 1:
        if ticket.stopped is not None:
            raise ValueError("Unsealed panel.")
        return Checkpoint("review", journal.head, final.root, report)
    if (
        len(marks) != 2
        or marks[1].kind != "review"
        or marks[1].evidence != final.root
        or marks[1].content != report
        or ticket.stopped is None
    ):
        raise ValueError("Changed review closure.")
    return result

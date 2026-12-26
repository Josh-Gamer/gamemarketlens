"""History gate for one complete unit. No supplier calls or ballot export."""

from __future__ import annotations

import json
from dataclasses import replace
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid5

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import encoded
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    INHERITING,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    UNIT,
    OrderedHistory,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    FirstCell,
    Receipt,
)

from .experiment_panel_projection import project_panel
from .experiment_review import _checked_call
from .experiment_snapshot import Frame

if TYPE_CHECKING:
    from .experiment_panel_admission import _Binding
    from .experiment_panel_runtime import PanelGrant


def _entry(
    position: int,
    prior: CitedPanel,
    history: OrderedHistory,
    rows: tuple[Frame, ...],
    policy: ResearchCostPolicy,
) -> tuple[Request, Receipt]:
    paid = history.entries[position - 1]
    ((_, _, _, info, payload),) = (
        row for row in rows if row[:3] == ("cell_request", 0, position)
    )
    ((_, _, _, proof, content),) = (
        row for row in rows if row[:3] == ("cell_response", 0, position)
    )
    if (
        info != proof
        or digest(info) != digest(proof)
        or payload is None
        or content is None
        or sha256(payload).hexdigest() != paid.request
        or sha256(content).hexdigest() != paid.evidence
    ):
        raise ValueError("Different historical cell entry.")
    row = Record.model_validate_json(json.dumps(info, allow_nan=False))
    request = Request.model_validate_json(payload)
    reply = Reply.model_validate_json(content)
    reg = prior.registration
    if (
        row.owner != reg.order.owner
        or row.study != history.study
        or row.approval != reg.order.approval
        or row.sample != reg.budget.samples[0]
        or row.operation != uuid5(history.ticket, f"blind-v1/{position}")
        or row.operation != paid.operation
        or row.slot != 23 + position
        or row.pin != paid.pin
        or row.request != paid.request
        or row.response != paid.response
        or row.consumed != paid.paid
        or row.evidence != paid.evidence
        or row.state != "answered"
        or row.issued is None
        or row.dispatched is None
        or not history.opened <= row.issued <= row.dispatched < history.closed
        or request.model_dump_json().encode() != payload
        or request.nonce is None
        or reply.model_dump_json().encode() != content
        or reply.review_seal is None
        or reply.review_seal != paid.review_seal
    ):
        raise ValueError("Unbound historical review settlement.")
    row.reconcile(policy)
    reply.check(row, request.binding(row.operation, row.slot))
    return request, Receipt(
        nonce=request.nonce,
        request=row.pin,
        context=digest(["private-context-v1", reply.remote.response_id]),
        accounting=row.binding(),
        response=LinkedResponse.model_validate_json(encoded(reply.value)),
        sealed=reply.review_seal,
    )


def verify_cell(
    prior: CitedPanel,
    current: CitedPanel,
    history: OrderedHistory,
    rows: tuple[Frame, ...],
    policy: ResearchCostPolicy,
) -> FirstCell:
    """Resolve and score the old cell only under the original frozen rules."""
    if (
        prior.key != history.binding
        or prior.registration.seal != history.seal
        or prior.batch.rules.study != history.study
        or prior.batch.rules.review_protocol != ORDERED
        or current.batch.rules.review_protocol not in INHERITING
        or prior.reviewers != current.reviewers
        or prior.batch.owner != current.batch.owner
        or prior.opened != history.opened
        or history.closed > current.batch.opens
        or len(rows) != 6
    ):
        raise ValueError("Different cell source.")
    entries = tuple(_entry(i, prior, history, rows, policy) for i in (1, 2, 3))
    votes = tuple(receipt for _, receipt in entries)
    progress, checked = prior.inspect(votes, expected=prior.key, at=prior.opened)
    if (
        len(progress.results) != 1
        or progress.skipped
        or progress.next_vote is None
        or progress.next_vote.ordinal != 4
        or progress.results[0].sample != prior.batch.selections[0].sample
    ):
        raise ValueError("Not one complete adjudicated unit.")
    for (request, _), ask, item in zip(
        entries, checked, history.entries[:3], strict=True
    ):
        rebuilt = _checked_call(prior, ask, item.operation, UNIT, policy)
        if Request(nonce=ask.nonce, envelope=rebuilt.envelope()).model_dump_json() != (
            request.model_dump_json()
        ):
            raise ValueError("Different historical review envelope.")

    key = current.key
    cell = FirstCell(
        binding=key,
        references=(
            history.reference(key, 1),
            history.reference(key, 2),
            history.reference(key, 3),
        ),
        result=replace(
            progress.results[0],
            sample=current.batch.selections[0].sample,
            inherited_plan=prior.cases[0].plan,
        ),
        identities=frozenset(
            identity for v in votes for identity in (v.nonce, v.context, v.accounting)
        ),
    )
    cell.check(key, current.cases[0])
    return cell


def inherit(
    previous: CitedPanel,
    current: CitedPanel,
    grant: PanelGrant,
    stamp: _Binding,
    rows: tuple[Frame, ...],
    policy: ResearchCostPolicy,
) -> CitedPanel:
    # Both projections originate at the same independently reconstructed
    # research freeze. Current rights were checked separately in project_panel.
    history, receipts = stamp.prior_ordered, grant.predecessor
    if history is None:
        if rows or receipts is not None or grant.protocol in INHERITING:
            raise ValueError("Unexpected cell permissions.")
        return current
    ((_, _, _, info, raw),) = (r for r in rows if r[:3] == ("cell_packet", 0, 0))
    if (
        receipts is None
        or len(rows) != 7
        or raw is None
        or sha256(raw).hexdigest() != history.seal
        or set(info) != {"projection"}
        or not isinstance(info["projection"], str)
        or tuple(r.closed for r in receipts) != stamp.closed
    ):
        raise ValueError("Unverified R4 packet or receipt.")
    registration = Registration.model_validate_json(raw)
    if registration.pack() != raw or registration.continuation is None:
        raise ValueError("Different prior registration.")
    prior = project_panel(
        previous,
        registration,
        receipts,
        expected=info["projection"],
        heads=stamp.heads,
        signatures=stamp.signatures,
        withdrawn=stamp.withdrawn,
        opened=history.opened,
        at=history.opened,
        allocation=registration.continuation.allocation,
    )
    records = tuple(r for r in rows if r[0] != "cell_packet")
    return replace(
        current, inherited=verify_cell(prior, current, history, records, policy)
    )

"""Replay two purchased control replies and the original comparison evidence.

Only the authenticated reader of the signed collection can supply the four
rows. Their original request bytes, transport digests and times stay bound
to the stopped ticket. No generator is allowed to emit another request.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import TYPE_CHECKING, cast

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot

from .experiment_collection import Projected
from .experiment_steps import Document, subset

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport
    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        ComparisonPrefix,
        Registration,
    )
    from game_market_intel.research_reports.quality_pair.experiment_fresh import (
        Collection,
    )
    from game_market_intel.research_reports.quality_pair.experiment_sources import Trace


@dataclass(frozen=True, repr=False)
class PaidComparison:
    pin: ComparisonPrefix
    trace: Trace
    replies: tuple[Reply, Reply]
    answers: tuple[Answer, Answer]
    history: Document
    store: Document
    # Available only through an authorized sealed SC155 material read.
    reviews: Document | None = None
    third: Reply | None = None

    def replay(
        self, reg: Registration, data: Collection, *, synthetic: bool
    ) -> JointReportExport:
        """Rebuild both requests, including the original operation metadata."""
        if reg.comparison != self.pin or self.trace.key != self.pin.receipt:
            raise PermissionError("Foreign comparison prefix.")
        flow = data.root(
            expected=data.key, deadline=reg.order.closes, synthetic=synthetic
        )
        try:
            current = next(flow)
            for i, answer in enumerate(self.answers):
                op = self.pin.operations[i]
                wire = Request.research(current.packet, op, i + 1)
                if (
                    current.ordinal != i + 1
                    or sha256(wire.model_dump_json().encode()).hexdigest()
                    != self.pin.inputs[i]
                    or self.replies[i].remote.binding != wire.binding(op, i + 1)
                    or current.packet.fingerprint != answer.request_hash
                    or digest(answer.value) != self.pin.outputs[i]
                ):
                    raise PermissionError("Different paid control request.")
                try:
                    current = flow.send(answer)
                except StopIteration as done:
                    if i != 1:
                        raise PermissionError("Unused control answer.") from None
                    return cast("JointReportExport", done.value)
            raise PermissionError("Missing paid predecessor.")
        finally:
            flow.close()


def restore(
    reg: Registration,
    trace: Trace | None,
    rows: tuple[tuple[int, bytes], ...],
    *,
    third: tuple[int, bytes] | None = None,
) -> PaidComparison:
    pin = reg.comparison
    slots = (HISTORY, HISTORY + 1)
    if (
        pin is None
        or trace is None
        or trace.key != pin.receipt
        or trace.owner != reg.order.owner
        or trace.study == reg.order.rules.study
        or trace.sample != pin.sample
        or tuple(r.call for r in trace.receipts) != contacts(slots)
        or tuple(r.permit for r in trace.receipts) != pin.permits
        or tuple(i for i, _ in rows) != (1, 2, *slots)
        or any(type(v) is not bytes or not v for _, v in rows)
    ):
        raise PermissionError("Missing comparison provenance.")
    replies: list[Reply] = []
    answers: list[Answer] = []
    for i, (_, raw) in enumerate(rows[:2]):
        reply = Reply.model_validate_json(raw)
        remote = reply.remote
        if (
            reply.model_dump_json().encode() != raw
            or reply.failure is not None
            or reply.review_seal is not None
            or not remote.terminal
            or remote.status != "completed"
            or remote.binding.operation_id != pin.operations[i]
            or reply.value is None
            or digest(reply.value) != pin.outputs[i]
            or any(other.remote.response_id == remote.response_id for other in replies)
        ):
            raise PermissionError("Different terminal answer.")
        replies.append(reply)
        answers.append(
            Answer(remote.binding.request_sha256, remote.response_id, reply.value)
        )
    docs: list[Document] = []
    cursor = pin.completed
    for i, (slot, raw) in enumerate(rows[2:]):
        if not 0 < len(raw) <= 4194304 or sha256(raw).hexdigest() != pin.checksums[i]:
            raise PermissionError("Different retained projection.")
        doc = Document.model_validate_json(raw)
        require_utc(doc.captured)
        row = trace.receipts[i]
        if (
            doc.pack() != raw
            or (doc.slot, doc.ticket, doc.sample, doc.prior, doc.binding)
            != (slot, pin.ticket, pin.sample, pin.head, row.scope)
            or not row.confirmed
            or not row.received
            or row.observed is None
            or not cursor <= row.issued <= row.observed <= doc.captured
            or doc.captured >= reg.order.opens
        ):
            raise PermissionError("Unbound comparison projection.")
        subset(trace, slot).compare(
            (row.call,),
            expected=doc.receipts,
            bindings=(doc.binding,),
            seen=set(),
            start=cursor,
            end=doc.captured,
        )
        docs.append(doc)
        cursor = doc.captured
    if not isinstance(docs[0].data, HistorySnapshot) or not isinstance(
        docs[1].data, Projected
    ):
        raise PermissionError("Wrong inherited projection type.")
    saved = reg.third
    draft = None
    if (saved is None) != (third is None):
        raise PermissionError("Different paid comparison scope.")
    if saved is not None and third is not None:
        slot, raw = third
        if (
            type(slot) is not int
            or slot != 3
            or type(raw) is not bytes
            or not 0 < len(raw) <= 4194304
            or sha256(raw).hexdigest() != saved.response
        ):
            raise PermissionError("Missing sealed comparison draft.")
        draft = Reply.model_validate_json(raw)
        if (
            draft.model_dump_json().encode() != raw
            or draft.remote.binding.operation_id != saved.operation
            or draft.remote.response_id in {r.remote.response_id for r in replies}
        ):
            raise PermissionError("Different comparison draft.")
    return PaidComparison(
        pin,
        trace,
        (replies[0], replies[1]),
        (answers[0], answers[1]),
        docs[0],
        docs[1],
        third=draft,
    )

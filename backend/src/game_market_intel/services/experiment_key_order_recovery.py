"""Independent, in-memory verification of an already settled SC145 reply.

No fetching, submission, writes or authority acquisition. The caller checks
custody and revocation, supplies the signed predecessor books and attested
inventory, and separately commits and reads back an accepted product.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair import experiment_delivery as run
from game_market_intel.research_reports.quality_pair.claim_review import Review
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_candidate import (
    candidate,
)
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    KEY_ORDER,
    PROTOCOL,
    FieldPacket,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
)
from game_market_intel.research_reports.quality_pair.experiment_key_order import (
    Recovery,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
    compare,
    control_answer,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    SLOTS,
    Run,
)
from game_market_intel.research_reports.quality_pair.experiment_review_prefix import (
    Pins,
    Prefix,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)

from .experiment_observation import recheck
from .experiment_review_books import ReviewBooks
from .paired_report_study import answer_text


def _content(data: Row) -> str:
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _lossless(source: Row, projected: Row) -> int:
    """Reconstruct the exact original key order, including all nested values."""
    items = []
    changes = 0
    for before, after in zip(source["decisions"], projected["decisions"], strict=True):
        keys = tuple(before["fields"])
        changes += keys != tuple(after["fields"])
        if after["fields"].keys() != before["fields"].keys():
            raise ValueError("Different grade membership.")
        items.append({**after, "fields": {k: after["fields"][k] for k in keys}})
    if not changes or _content({"decisions": items}) != _content(source):
        raise ValueError("Irreversible review transformation.")
    return changes


def _prefix(
    books: ReviewBooks,
    prior: Journal,
    matched: run.Matched,
    policy: ResearchCostPolicy,
) -> Prefix:
    """Reproduce the four inherited operations without reading the failed original."""
    entry = prior.checkpoints[3]
    old = Inputs.model_validate_json(entry.content)
    Inputs.restore(entry.content, entry.checksum, old.spec)
    fresh = matched.inputs
    spec = fresh.spec.model_copy(
        update={"study": old.spec.study, "sample": old.spec.sample}
    )
    if (
        fresh.model_copy(update={"spec": spec, "lineage": old.lineage}) != old
        or old.spec.study == fresh.spec.study
        or old.spec.sample == fresh.spec.sample
    ):
        raise ValueError("Different signed inputs.")
    stream = Stream(old)
    grant = run.candidate_grant(
        prior.ticket, entry, matched.receipt.owner, old.spec.root
    )
    replay = Run(spec=old.spec, grant=grant, history=())
    for slot in SLOTS[:4]:
        op, task, proposal = run._propose(replay, stream, slot, None)
        step = compare(prior, proposal, policy)
        if isinstance(step, Action):
            raise ValueError("Incomplete prior observation.")
        result = run._accept(stream, op, run._decode(task, step))
        receipt = run._settled(step, op, result)
        replay = Run(spec=old.spec, grant=grant, history=(*replay.history, receipt))
    first, _, _, fourth = replay.history
    a, b = stream.records
    if (
        not first.observation_sha256
        or not fourth.observation_sha256
        or not first.output_sha256
        or not fourth.output_sha256
    ):
        raise ValueError("Missing inherited decision.")
    return Prefix(
        Pins(
            ledger=books.transfer().ledger,
            controls=matched.receipt.control_receipts,
            observations=(first.observation_sha256, fourth.observation_sha256),
            outputs=(first.output_sha256, fourth.output_sha256),
            review=candidate(stream).packet.fingerprint,
        ),
        (a.body, b.body),
    )


@dataclass(frozen=True, repr=False)
class CheckedProduct:
    proof: Recovery
    document: bytes
    changes: int


@dataclass(frozen=True, repr=False)
class PaidReview:
    journal: Journal
    proposal: Proposal
    stream: Stream
    seal: str

    @classmethod
    def prepare(
        cls,
        journal: Journal,
        registration: Registration,
        books: ReviewBooks,
        prior: Journal,
        policy: ResearchCostPolicy,
    ) -> PaidReview:
        """Rebuild the exact paid request before authorizing any remote read."""
        link = registration.continuation
        books.audit(policy)
        registration.pack()
        if (
            not link
            or link.review != books.transfer()
            or link.recovery
            or books.registration.order.owner != registration.order.owner
            or books.registration.trial != registration.trial
            or journal.ticket.ticket != link.ticket
            or journal.ticket.stopped is None
            or journal.ticket.lane != 1
            or journal.review_protocol != PROTOCOL
            or journal.prefix != link.execution_positions
            or journal.position != 12
            or len(journal.checkpoints) != 4
        ):
            raise ValueError("Different inherited checkpoint.")
        entry = journal.checkpoints[3]
        entry.check()
        inputs = Inputs.model_validate_json(entry.content)
        Inputs.restore(entry.content, entry.checksum, inputs.spec)
        if (
            inputs.spec.study != registration.order.rules.study
            or inputs.spec.sample != registration.targets[0].sample
            or entry.prior != journal.checkpoints[2].head
        ):
            raise ValueError("Wrong settled sample or inventory.")
        inventory = journal.checkpoints[2]
        rubric = Rubric.model_validate_json(inventory.content)
        if (
            prior.ticket != books.ticket
            or len(prior.checkpoints) != 4
            or tuple(s.ledger for s in prior.steps) != books.records[:-1]
            or prior.position != 11
            or not rubric.excluded_inventory
            or inventory.recorded < rubric.prior.at
        ):
            raise ValueError("Unbound predecessor through position eleven.")
        controls = tuple(control_answer(s) for s in prior.steps[:4])
        matched = rubric.pair(
            registration.order.owner,
            rubric.excluded_inventory,
            controls,
            inputs,
            registration.order.rules,
            inventory.recorded,
        )
        prefix = _prefix(books, prior, matched, policy)
        stream = Stream(inputs)
        grant = matched.grant(journal, entry)
        replay = Run(spec=inputs.spec, grant=grant, history=())
        for slot in SLOTS[:4]:
            op, _, _ = run._propose(replay, stream, slot, PROTOCOL)
            body = {1: prefix.bodies[0], 4: prefix.bodies[1]}.get(slot.ordinal)
            receipt = prefix.project(journal, op, run._accept(stream, op, body))
            replay = Run(
                spec=inputs.spec, grant=grant, history=(*replay.history, receipt)
            )
        _, _, proposal = run._propose(replay, stream, SLOTS[4], PROTOCOL)
        step = journal.steps[0]
        if (
            not step.reply
            or not step.reply.failure
            or step.reply.failure.code != "fields"
            or step.reply.value is not None
            or step.reply.remote.status != "completed"
            or step.ledger.state != "invalid"
            or compare(journal, proposal, policy)
            != Action("failed", journal.head, proposal)
        ):
            raise ValueError("Unmatched failed request.")
        return cls(journal, proposal, stream, registration.seal)

    def verify(
        self,
        raw: Row,
        policy: ResearchCostPolicy,
        *,
        original_build: str,
        review_build: str,
        until: datetime,
        current: Callable[[], tuple[str, datetime]],
    ) -> CheckedProduct:
        inspection = recheck(
            self.journal,
            self.proposal,
            raw,
            policy,
            original_build=original_build,
            review_build=review_build,
            until=until,
            current=current,
        )
        task = candidate(self.stream, protocol=PROTOCOL)
        packet = task.packet
        replacement = candidate(self.stream, protocol=KEY_ORDER)
        if (
            inspection.result != "rejected"
            or inspection.current != inspection.original
            or not inspection.original
            or inspection.original.code != "fields"
            or not isinstance(packet, FieldPacket)
            or task.request.slot != SLOTS[4]
            or raw.get("instructions") != packet.wire["instructions"]
            or replacement.packet.wire["input"] != packet.wire["input"]
            or replacement.packet.wire["text"] != packet.wire["text"]
        ):
            raise ValueError("Changed review contract or rejection.")
        data = answer_text(raw)
        ordered = packet.project_key_order(
            data, echoed_schema=raw["text"]["format"]["schema"]
        )
        changes = _lossless(data, ordered)
        body = task.decode(ordered)
        if (
            body != replacement.decode(data)
            or Review.model_validate_json(body).model_dump_json() != body
            or len(body.encode()) > 1048576
        ):
            raise ValueError("Different normalized verdict.")
        result = self.stream.accept(
            Observation(ordinal=5, pin=task.request.pin, body=body)
        )
        step = self.journal.steps[0]
        row = step.ledger
        key, now = current()
        if (
            self.stream.failed
            or not row.response
            or not row.request
            or not step.reply
            or result.decision not in ("usable", "returned", "disputed")
            or key != inspection.key
            or now >= until
        ):
            raise ValueError("Unconfirmed recovered review.")
        proof = Recovery(
            ticket=self.journal.ticket.ticket,
            seal=self.seal,
            head=self.journal.head,
            operation=row.operation,
            response=row.response,
            consumed=inspection.spent,
            request=row.request,
            protocol=KEY_ORDER,
            product=sha256(body.encode()).hexdigest(),
            output=result.output_sha256,
            decision=result.decision,
            observation=step.reply.remote.response_sha256,
        )
        return CheckedProduct(proof, body.encode(), changes)

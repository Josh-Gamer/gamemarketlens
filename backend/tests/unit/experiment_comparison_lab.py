"""SC152/153 synthetic handoff. No provider calls or production sessions."""

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from unittest.mock import patch
from uuid import UUID

from experiment_observer_driver import Driver, _Isolated
from sqlalchemy import Connection, Engine, text

from game_market_intel.research_reports.joint_contract import JointScope, Stream
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services.experiment_comparison_prefix import (
    PaidComparison,
    restore,
)
from game_market_intel.services.experiment_continuation import Use
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_native_reader import Reader
from game_market_intel.sources.itad_projection import ItadSnapshot
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.experiment_comparison_answers import verify_answers
from tools.experiment_comparison_inventory import inspect_comparisons
from tools.experiment_comparison_review import comparison_authority, verify_prefix
from tools.experiment_observer_inventory import Projection

_GROUPS = (HISTORY, HISTORY + 1)


def _isolated(c: Connection, d: Driver) -> None:
    factory = d.bridge.factory
    if (
        type(factory) is not _Isolated
        or not d.bridge.policy.synthetic
        or not d.case.plan.history.synthetic
        or not c.in_transaction()
        or not c.execute(
            text("""
            SELECT current_database()=:db AND inet_server_addr()=inet '127.0.0.1'
              AND current_setting('transaction_read_only')='on'
              AND current_setting('transaction_isolation')='repeatable read'
              AND current_setting('TimeZone') IN ('UTC','Etc/UTC')
            """),
            dict(db=factory.dbname),
        ).scalar_one()
    ):
        raise PermissionError("Expected a read-only isolated snapshot.")


def _records(c: Connection, trace: Trace) -> tuple[Record, ...]:
    args = dict(owner=trace.owner, study=trace.study, approval=trace.approval)
    records = tuple(
        Record.model_validate_json(json.dumps(row, allow_nan=False))
        for row in c.execute(text(PROJECTION), args).scalars()
    )
    if len(records) != 2 or any(r.sample != trace.sample for r in records):
        raise PermissionError("Unexpected physical comparison ledger.")
    return records


def _rows(
    c: Connection, ticket: UUID, sample: UUID, head: str
) -> tuple[Projection, Projection]:
    rows = tuple(
        Projection(*row)
        for row in c.execute(
            text("""
            SELECT sample,slot,binding,ticket,prior,worker,generation,recorded,
                   checksum,content FROM gmi.evaluation_projections
            WHERE ticket=:ticket OR sample=:sample ORDER BY slot
            """),
            dict(ticket=ticket, sample=sample),
        )
    )
    if tuple(r.slot for r in rows) != _GROUPS or any(
        r.ticket != ticket
        or r.sample != sample
        or r.prior != head
        or sha256(r.content).digest() != r.checksum
        for r in rows
    ):
        raise PermissionError("Missing original comparison pair.")
    return rows[0], rows[1]


def _uses(
    records: tuple[Record, ...], sums: tuple[str, str], opens: datetime, until: datetime
) -> tuple[Use, ...]:
    keys = (records[0].binding(), records[1].binding(), *sums)
    return tuple(
        Use(
            kind="settled" if slot < HISTORY else "strategy",
            position=slot,
            original=key,
            permission=digest(["synthetic-use", key, slot, opens.isoformat()]),
            purposes=(
                "both-arms-blind-adjudication-restricted-display-export-retention-v1"
            ),
            valid_from=opens,
            right_end=until,
            retention_end=until,
            withdrawn=False,
        )
        for slot, key in zip((1, 2, *_GROUPS), keys, strict=True)
    )


def _inspection(
    seal: str, head: str, ledger: str, trace: Trace, sums: tuple[str, str]
) -> str:
    return digest(["synthetic-inspection", seal, head, ledger, trace.key, *sums])


@dataclass(frozen=True, repr=False)
class Interrupted:
    ticket: Ticket
    trace: Trace
    head: str

    def inspect(
        self, c: Connection, d: Driver, *, opens: datetime, until: datetime
    ) -> ComparisonPrefix:
        """Only after withdrawal. Use the actual closed journal and original trace."""
        from experiment_observer_run import _proposal, _root

        _isolated(c, d)
        case = d.case
        p, t = case.packet, self.ticket
        prior = p.continuation
        retry = prior.lookup_retry if prior else None
        stopped = c.execute(
            text("""
            SELECT t.stopped FROM gmi.evaluation_tickets t
            JOIN gmi.evaluation_plans p USING(study)
            WHERE t.ticket=:ticket AND t.binding=:bound AND t.lane=2
              AND p.seal=:seal AND p.withdrawn=t.stopped AND t.stopped<=:opens
              AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals q
                  WHERE q.ticket=t.ticket AND q.kind='strategy')
            """),
            dict(ticket=t.ticket, bound=t.binding, seal=p.seal, opens=opens),
        ).scalar_one()
        root = _proposal(c, t.ticket, t.binding)
        if (
            retry is None
            or p.comparison is not None
            or root.approved is None
            or t != case.second(t.opens)
            or self.trace.sample != case.plan.sample
            or self.trace.study != p.order.rules.study
            or self.trace.owner != p.order.owner
            or self.trace.approval != p.order.approval
        ):
            raise PermissionError("No matching predecessor.")
        t = t.model_copy(update={"stopped": stopped})
        records = _records(c, self.trace)
        entries = tuple(
            Entry.model_validate(dict(row._mapping))
            for row in c.execute(
                text("""
                SELECT ticket,seq,kind,position,prior,evidence,checksum,head,recorded,
                       worker,generation,content FROM gmi.evaluation_entries
                WHERE ticket=:ticket ORDER BY seq
                """),
                dict(ticket=t.ticket),
            )
        )
        journal = Journal.read(
            p.order,
            t,
            entries,
            records,
            expected=p.scope,
            head=self.head,
            policy=d.bridge.policy,
            registration=p,
        )
        lane = _root(c, d, t, self.trace, root)
        paid = verify_answers(lane, journal, d.bridge.policy)
        quote = lane.data.resolve(
            expected=lane.data.key, deadline=p.order.closes, synthetic=True
        )[-1].prices
        if not isinstance(quote, ItadSnapshot) or not isinstance(
            quote.binding, NativePriceBinding
        ):
            raise PermissionError("No native price binding.")
        rows = _rows(c, t.ticket, self.trace.sample, paid.head)
        review = inspect_comparisons(
            packet=p,
            ticket=t,
            head=paid.head,
            sources=case.sources,
            trace=self.trace,
            projections=rows,
            plan=case.plan,
            generated=lane.data.generated,
            scope=paid.collection,
            approved=root.approved,
            quote=quote.binding,
            previous=lane.previous,
            earlier=lane.earlier,
        )
        if not review.verified or review.reason != "verified_unsigned":
            raise PermissionError("Unverified comparison: " + review.reason)
        sums = (rows[0].checksum.hex(), rows[1].checksum.hex())
        check = _inspection(p.seal, paid.head, paid.ledger, self.trace, sums)
        authority = comparison_authority(
            prior_seal=p.seal,
            head=paid.head,
            inspection=check,
            opens=opens,
            until=until,
            uses=_uses(records, sums, opens, until),
        )
        return ComparisonPrefix(
            version="comparison-prefix-v1",
            prior_seal=p.seal,
            ticket=t.ticket,
            sample=self.trace.sample,
            authority=authority,
            history=retry.history,
            operations=(records[0].operation, records[1].operation),
            permits=(self.trace.receipts[0].permit, self.trace.receipts[1].permit),
            checksums=sums,
            head=paid.head,
            ledger=paid.ledger,
            collection=paid.collection,
            inputs=paid.inputs,
            outputs=paid.outputs,
            receipt=self.trace.key,
            check=check,
            completed=paid.completed,
            consumed=paid.consumed,
            until=until,
        )


def confirmed_prefix(
    c: Connection, d: Driver, run: Run, checked: datetime
) -> PaidComparison:
    _isolated(c, d)
    p, trace = d.case.packet, d.case.plan.comparison_trace
    pin = p.comparison
    if pin is None or trace is None:
        raise PermissionError("Missing original study binding.")
    answers = tuple(
        (pos, raw)
        for pos, raw in c.execute(
            text("""
            SELECT position,content FROM gmi.evaluation_entries
            WHERE ticket=:ticket AND kind='response' AND position IN (1,2)
              AND checksum=encode(sha256(content),'hex') ORDER BY position
            """),
            dict(ticket=pin.ticket),
        )
    )
    rows = _rows(c, pin.ticket, pin.sample, pin.head)
    prefix = restore(p, trace, answers + tuple((r.slot, r.content) for r in rows))
    records = _records(c, trace)
    verify_prefix(
        packet=p,
        authority=d.case.authority,
        ticket=run.worker.ticket,
        journal=run.sources.journal,
        prefix=prefix,
        checked=checked,
        inspection=_inspection(
            pin.prior_seal, pin.head, pin.ledger, trace, pin.checksums
        ),
        uses=_uses(records, pin.checksums, p.order.opens, p.order.closes),
        records=records,
    )
    return prefix


class _BeforeReviews(Exception):
    pass


def interrupt(d: Driver, run: Run, owner: Engine) -> Interrupted:
    """Stop the SC152 worker before it schedules any review call."""
    from experiment_observer_run import _start

    b, p, j = d.bridge, d.case.packet, run.sources.journal
    t = run.worker.ticket
    if (
        type(b.factory) is not _Isolated
        or not b.policy.synthetic
        or not run.resources.synthetic
        or not d.case.plan.history.synthetic
        or not p.citation
        or p.comparison is not None
        or j.ticket != t
        or j.references
        or len(j.steps) != 2
        or len(j.checkpoints) != 1
        or d.wires
    ):
        raise PermissionError("Expected two isolated SC152 answers.")
    original = Reader._read

    async def before_reviews(
        reader: Reader, scope: JointScope, stream: Stream, first: int, end: float
    ) -> JointCollected:
        if reader.worker.ticket != t or not reader.synthetic:
            raise PermissionError("Unexpected comparison worker.")
        if first == HISTORY + 2 and stream == "steam_reviews":
            raise _BeforeReviews
        return await original(reader, scope, stream, first, end)

    with patch.object(Reader, "_read", before_reviews):
        try:
            asyncio.run(run.step())
        except _BeforeReviews:
            pass
        else:
            raise PermissionError("Comparison crossed its interruption point.")
    trace = b.source_trace(t, None)
    with owner.connect() as c:
        _start(c, b.factory.dbname, read=True)
        _isolated(c, d)
        _rows(c, t.ticket, trace.sample, j.head)
        if (
            d.wires != ["itad", "steam_store"]
            or tuple(x.call for x in trace.receipts) != contacts(_GROUPS)
            or _records(c, trace) != tuple(s.ledger for s in j.steps)
            or c.execute(
                text("""
                SELECT EXISTS(SELECT FROM gmi.source_turns WHERE operation_id=:t
                                 AND state IN ('waiting','running'))
                  OR EXISTS(SELECT FROM gmi.evaluation_source_proposals
                                 WHERE ticket=:t AND kind='strategy')
                """),
                dict(t=t.ticket),
            ).scalar_one()
        ):
            raise PermissionError("Wrong interrupted comparison state.")
    return Interrupted(t, trace, j.head)

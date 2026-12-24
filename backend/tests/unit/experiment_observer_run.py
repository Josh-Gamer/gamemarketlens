"""Exercise SC152 and SC153 on the disposable, pre-populated PostgreSQL fixture only.

The caller supplies a synthetic Driver, application authorization context and
separate Owner and Operator engines. The persisted test stops after the two
source marks and two intervening local answers. No model transport is used.
"""

import asyncio
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import AbstractContextManager, ExitStack, contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from hashlib import sha256
from threading import Barrier
from time import monotonic
from uuid import UUID, uuid4

from experiment_comparison_lab import (
    Interrupted,
    _inspection,
    _records,
    _uses,
    confirmed_prefix,
    interrupt,
)
from experiment_observer_driver import Driver, _Isolated
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
    MAX_SOURCE_LEASE_SECONDS,
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    LOOKUP,
    ROOT,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.research_reports.root_publication_sources import (
    PublicationSource,
)
from game_market_intel.services import experiment_projection_citation as cited
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_native import retained_history
from game_market_intel.services.experiment_native_capacity import before_strategy
from game_market_intel.services.experiment_native_reader import Material
from game_market_intel.services.experiment_native_replay import FreshLane
from game_market_intel.services.experiment_native_strategy import reconstruct
from game_market_intel.services.experiment_source_review import Proposal, Witness
from game_market_intel.services.experiment_steps import Document, subset, verify_at
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.storage.postgresql.citation_handoff import EFFECTIVE
from tools.experiment_comparison_review import verify_prefix
from tools.experiment_observer_inventory import Projection, _Original
from tools.experiment_reference_claim import _identity
from tools.experiment_reference_operator import inspect_receipt
from tools.experiment_review_window import FreshReader, PollReader, source_review
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds
from tools.experiment_source_replay import RetainedReplay, ScopedReplay
from tools.experiment_source_review import (
    Review,
    cited_inventory,
    endorse,
    inspect,
    notify_readback,
)
from tools.experiment_source_timing import SourceInvitation, SourceObserver
from tools.verification.comparison_restart import (
    Boundary,
    Handoff,
    acceptance,
    observe_pending,
    prepare,
)

type Context = Callable[[], AbstractContextManager[object]]
type Decision = tuple[Review, int, str, datetime]
type Preflight = Callable[[SourceProbe], SourceObserver]
type Inspect = Callable[[Connection, SourceProbe, UUID, datetime], Decision]
type Final = Callable[[Connection, SourceProbe, Review, int, str, datetime], None]
type Readback = Callable[[Connection, SourceProbe, Review], None]


@dataclass(frozen=True)
class Result:
    ticket: Ticket = field(repr=False)
    contacts: tuple[int, int]
    generations: tuple[int, int]
    placement_items: int


def _clock(c: Connection) -> datetime:
    stamp: datetime = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    return stamp


def _start(c: Connection, dbname: str, *, read: bool) -> None:
    if c.in_transaction():
        raise PermissionError("Expected a fresh connection.")
    c.exec_driver_sql(
        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
        if read
        else "SET TRANSACTION ISOLATION LEVEL READ COMMITTED, READ WRITE"
    )
    c.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
    if (
        c.execute(
            text(
                "SELECT current_database()=:db AND inet_server_addr()=inet '127.0.0.1'"
            ),
            {"db": dbname},
        ).scalar_one()
        is not True
    ):
        raise PermissionError("Wrong isolated observation endpoint.")


def _actor(operator: Engine, dbname: str) -> str:
    with operator.connect() as c:
        _start(c, dbname, read=False)
        actor: str = c.exec_driver_sql(
            """SELECT encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
            WHERE pg_has_role(session_user,'gmi_operator_runtime','USAGE')
            AND NOT has_table_privilege(session_user,'gmi.evaluation_drafts','SELECT')
            """
        ).scalar_one()
        _identity(c, reader=False, actor=actor)
        return actor


def _proposal(
    c: Connection, ticket: UUID, head: str, *, recovery: bool = False
) -> Witness:
    source = EFFECTIVE if recovery else "gmi.evaluation_source_proposals"
    row = c.execute(
        text(f"""
        SELECT z.prior,z.checked,z.scope,z.receipt,z.review,z.proof,
               z.inventory,z.proposed,y.approved
        FROM {source} z
        LEFT JOIN gmi.evaluation_source_endorsements y USING(prior)
        WHERE z.ticket=:ticket AND z.prior=:head
        """),
        dict(ticket=ticket, head=head),
    ).one()
    return Witness.model_validate(dict(row._mapping))


def _trace(c: Connection, probe: SourceProbe) -> Trace:
    packet = probe.packet
    order, sample = packet.order, packet.targets[1].sample
    route = packet.effective_path(2)
    if probe._retained and route:
        raise PermissionError("Unexpected new source path for retained comparison.")
    if not probe.positions:
        route = tuple(i for i in route if i < HISTORY)
    rows = (
        c.execute(
            text("""
        SELECT c.slot,c.permit,c.binding AS scope,c.issued,
               x.observed,x.status,x.received,x.complete,x.cost_nano
        FROM gmi.evaluation_source_calls c
        LEFT JOIN gmi.evaluation_source_results x USING(permit)
        WHERE c.sample=:sample ORDER BY c.slot
        """),
            dict(sample=sample),
        )
        .mappings()
        .all()
    )
    if tuple(row["slot"] for row in rows) != route:
        raise PermissionError("Unexpected current physical receipt set.")
    attempts = []
    calls = () if probe._retained else contacts(route)
    for call, row in zip(calls, rows, strict=True):
        values = dict(row)
        del values["slot"]
        attempts.append(Attempt(call=call, **values))
    return Trace(
        version="paired-source-receipts-v1",
        owner=order.owner,
        study=order.rules.study,
        sample=sample,
        approval=order.approval,
        receipts=tuple(attempts),
    )


def _projections(
    c: Connection, ticket: UUID, sample: UUID, w: Witness
) -> tuple[Projection, ...]:
    rows = c.execute(
        text("""
        SELECT sample,slot,binding,ticket,prior,worker,generation,recorded,
               checksum,content
        FROM gmi.evaluation_projections
        WHERE ticket=:ticket AND sample=:sample AND prior=:head ORDER BY slot
        """),
        dict(ticket=ticket, sample=sample, head=w.prior),
    )
    docs = tuple(Projection(*row) for row in rows)
    manifest = ",".join(f"{r.slot}/{r.checksum.hex()}" for r in docs)
    if sha256(manifest.encode()).hexdigest() != w.inventory or any(
        r.checksum != sha256(r.content).digest() or r.recorded > w.checked for r in docs
    ):
        raise PermissionError("Unconfirmed projection inventory.")
    return docs


def _root(
    c: Connection, d: Driver, t: Ticket, trace: Trace, root: Witness
) -> FreshLane:
    case = d.case
    p, states, plan = case.packet, case.sources, case.plan
    previous, earlier = (case.authority.expected.head,), (case.report,)
    historical = plan.original_trace
    bound = historical or subset(trace, ROOT[0], ROOT[1], LOOKUP[0])
    original = _Original(
        p,
        t,
        root,
        bound,
        plan,
        states,
        previous,
        earlier,
        frozenset(k for s in states.live for k in s.permits),
    )
    if historical is not None:
        # No access to old bodies until the new collection has been endorsed
        # and its mark is present in the independently checked journal.
        if root.approved is None:
            raise PermissionError("No independent reference approval.")
        item = cited.original(
            p,
            t,
            historical,
            states.live[1].permits,
            retained=states.order.lanes[1].retained,
        )
        link = p.continuation
        retry = link.lookup_retry if link else None
        old = retry.observer if retry else None
        if old is None:
            raise PermissionError("Missing historical task.")
        prior = _proposal(c, old.ticket, item.prior)
        if (
            prior.approved is not None
            or prior.inventory != item.inventory
            or prior.checked != item.checked
            or prior.receipt != item.receipt
            or prior.proof != item.proof
        ):
            raise PermissionError("Historical decision changed.")
        rows = _projections(c, old.ticket, old.sample, prior)
        docs = list(cited.documents(p, tuple((r.slot, r.content) for r in rows)))
        for doc in docs:
            cited.require_group(doc, historical, item.cutoff)
    else:
        rows = _projections(c, t.ticket, plan.sample, root)
        docs = [original.document(row) for row in rows]
    data = original.rebuild(docs)
    first, second = states.live
    return FreshLane(
        p,
        previous,
        earlier,
        replace(states, live=(first, replace(second, generated=data.generated))),
        data,
        bound,
        rebound=data.key if historical is not None else None,
    )


def _entries(c: Connection, run: Run) -> None:
    rows = c.execute(
        text("""
        SELECT ticket,seq,kind,position,prior,evidence,checksum,head,recorded,
               worker,generation,content
        FROM gmi.evaluation_entries WHERE ticket=:ticket ORDER BY seq
        """),
        dict(ticket=run.worker.ticket.ticket),
    )
    entries = tuple(Entry.model_validate(dict(row._mapping)) for row in rows)
    if entries != run.snapshot.slices[-1].entries:
        raise PermissionError("Journal changed after independent reconstruction.")
    for entry in entries:
        entry.check()


def _strategy(c: Connection, d: Driver, run: Run, w: Witness, trace: Trace) -> Proposal:
    case, p, t = d.case, d.case.packet, run.worker.ticket
    link = p.continuation
    root = _proposal(
        c,
        t.ticket,
        t.binding,
        recovery=bool(link and link.lookup_retry and link.lookup_retry.citation_retry),
    )
    journal = run.sources.journal
    if (
        root.approved is None
        or journal.checkpoints[0].evidence != root.proof
        or journal.head != w.prior
        or p.continuation is None
    ):
        raise PermissionError("Missing approved collection checkpoint.")
    lane = _root(c, d, t, trace, root)
    if p.comparison is not None:
        lane = replace(lane, prefix=confirmed_prefix(c, d, run, w.checked))
    original = lane.original(journal, d.bridge.policy, [])
    if isinstance(original, Action):
        raise PermissionError("Incomplete answer prefix.")
    materials = case.plan.comparisons(lane, t, root, w.checked)
    plan, state = materials.plan, lane.sources
    (single,) = plan.scopes
    rows = _projections(c, t.ticket, case.plan.sample, w)
    prefix = lane.prefix
    slots = (HISTORY + 2,) if prefix else (HISTORY, HISTORY + 1, HISTORY + 2)
    if tuple(r.slot for r in rows) != slots:
        raise PermissionError("Wrong comparison turns.")
    phase = subset(trace, *slots)
    docs = [prefix.history, prefix.store] if prefix else []
    for row in rows:
        doc = Document.model_validate_json(row.content)
        if (
            doc.slot != row.slot
            or doc.binding != row.binding
            or doc.pack() != row.content
        ):
            raise PermissionError("Different source document.")
        verify_at(p, t, doc, phase, w.checked, w.prior)
        docs.append(doc)
    history, store, reviews = (doc.data for doc in docs)
    if prefix and isinstance(history, HistorySnapshot):
        history = retained_history(history, plan.use, w.checked, p.order.closes, True)
    if (
        not isinstance(history, HistorySnapshot)
        or history.request != plan.history
        or history.use != plan.use
        or not isinstance(store, Projected)
        or not isinstance(reviews, Projected)
        or store.row.source.stream != "steam_store"
        or reviews.row.source.stream != "steam_reviews"
        or reviews.row.received is None
        or reviews.row.excluded is None
    ):
        raise PermissionError("Comparison evidence does not match approved plan.")
    for material in (store, reviews):
        PublicationSource.capture(material.row).require_binding(
            single, p.order.closes, True
        )
    audit = materials.inspect(lane.earlier, trace, w.checked)
    before_strategy(
        state.order,
        state.live,
        audit.reports,
        lane=t.lane,
        approved=p.continuation.allocation,
        ledger=state.ledger,
        at=w.checked,
    )
    target = state.live[1].plan
    result = reconstruct(
        lane.data,
        original,
        plan.scopes,
        history,
        (Material(store.row, reviews.row, docs[-1].captured),),
        audit,
        target,
        p,
        t,
        cited=False,
        synthetic=True,
    )
    strategy = result.strategy
    strategy.verify_acquisitions(result.report, target, registration=p, synthetic=True)
    strategy.validate_original(
        original, expected=strategy.key, deadline=target.closes, synthetic=True
    )
    proof = result.attestation(p.seal, t.ticket, w.prior, lane.data, original)
    return Proposal(
        prior=w.prior,
        checked=strategy.at,
        scope=lane.data.key,
        receipt=result.report.receipt,
        review=digest(["fresh-strategy-v1", strategy.key, proof]),
        proof=proof,
    )


def _review(
    c: Connection,
    d: Driver,
    run: Run,
    probe: SourceProbe,
    request: UUID,
    end: datetime,
    *,
    scope: ScopedReplay | None = None,
    second: bool = False,
) -> Decision:
    _entries(c, run)
    t = probe.ticket
    if probe.phase == "collection" and probe.packet.citation is not None:
        return probe.cited_review(c, request=request, until=end)
    if probe._retained:
        if scope is None:
            raise PermissionError("Missing one-shot comparison scope.")
        root = _proposal(c, t.ticket, t.binding, recovery=True)
        w = _proposal(c, t.ticket, probe.head)
        p = probe.packet
        if root.approved is None or root.inventory != cited_inventory(c, p):
            raise PermissionError("Changed signed target.")
        stop = min(
            end,
            run.worker.lease.until,
            w.checked + timedelta(seconds=p.acquisition_seconds),
        )

        def load() -> RetainedReplay:
            lane = _root(c, d, t, _trace(c, probe), root)
            prefix = confirmed_prefix(c, d, run, w.checked)
            held = lane.sources.order.lanes[1].retained
            if held is None:
                raise PermissionError("Missing prior sealed comparison.")
            raw = c.execute(
                text("""
                SELECT x.content FROM gmi.evaluation_projections x
                JOIN gmi.evaluation_tickets prior ON prior.ticket=x.ticket
                JOIN gmi.evaluation_plans p ON p.study=prior.study
                WHERE p.seal=:seal AND p.owner_id=:owner AND prior.lane=2
                  AND x.sample=:sample AND x.slot=54 AND x.checksum=sha256(x.content)
                """),
                dict(
                    seal=probe.packet.dispatch_retry,
                    owner=probe.packet.order.owner,
                    sample=held.report.trace.sample,
                ),
            ).scalar_one()
            reviews = Document.model_validate_json(raw)
            if reviews.pack() != raw:
                raise PermissionError("Noncanonical prior projection.")
            independent = replace(lane, prefix=replace(prefix, reviews=reviews))
            return RetainedReplay(
                independent, d.case.plan, run.sources.journal, root, d.bridge.policy
            )

        def check(replay: RetainedReplay) -> Decision:
            prefix = replay.lane.prefix
            if replay.root != root or prefix is None:
                raise PermissionError("Different sealed comparison.")
            if second:
                # First pass already verified these in confirmed_prefix.
                pin, trace = prefix.pin, prefix.trace
                records = _records(c, trace)
                sums = c.execute(
                    text("""
                    SELECT encode(checksum,'hex') FROM gmi.evaluation_projections
                    WHERE ticket=:ticket AND sample=:sample AND prior=:head
                    ORDER BY slot
                    """),
                    dict(ticket=pin.ticket, sample=pin.sample, head=pin.head),
                ).scalars()
                if tuple(sums) != pin.checksums:
                    raise PermissionError("Changed original comparison inventory.")
                verify_prefix(
                    packet=p,
                    authority=probe.authority,
                    ticket=t,
                    journal=run.sources.journal,
                    prefix=prefix,
                    checked=w.checked,
                    inspection=_inspection(
                        pin.prior_seal, pin.head, pin.ledger, trace, pin.checksums
                    ),
                    uses=_uses(records, pin.checksums, p.order.opens, p.order.closes),
                    records=records,
                )
            return probe.retained_review(c, request=request, until=stop, rebuild=replay)

        return scope.use(
            probe,
            request=request,
            until=stop,
            load=None if second else load,
            check=check,
        )
    reading = probe._read(c)
    if reading is None:
        raise PermissionError("No committed source proposal.")
    point, generation, worker = reading
    pending = point.point
    if pending.first is None:
        raise PermissionError("Missing original dispatch.")
    limit = timedelta(seconds=probe.packet.acquisition_seconds)
    stop = min(end, pending.lease, pending.first + limit)
    pending.require(
        draft=False,
        deadline=stop,
        lookup_lease=probe.lookup_lease,
        acquisition_seconds=probe.packet.acquisition_seconds,
    )
    w = _proposal(c, t.ticket, probe.head)
    trace = _trace(c, probe)
    if probe.phase == "strategy":
        expected = _strategy(c, d, run, w, trace)
    else:
        lane = _root(c, d, t, trace, w)
        expected = d.case.plan.proposal(lane, t, w.checked)
    if expected.values() != w.values() or w.approved is not None:
        raise PermissionError("Reconstruction differs from submitted witness.")
    vote = Review(
        probe.authority,
        t,
        probe.phase,
        request,
        expected,
        w.inventory,
        pending.first,
        pending.observed,
        stop,
    )
    return vote, generation, worker, pending.lease


def _lease(c: Connection, w: Worker, since: datetime, seconds: int) -> None:
    row = c.execute(
        text("""
        SELECT worker,fence,until_at,token_hash,clock_timestamp()
        FROM gmi.evaluation_leases WHERE ticket=:ticket
        """),
        dict(ticket=w.ticket.ticket),
    ).one()
    ttl = timedelta(seconds=seconds)
    ceiling = ttl
    if (
        seconds == LOOKUP_LEASE_SECONDS
        and w.ticket.lane == 2
        and w.lease.head != w.ticket.binding
        and isinstance(w.bridge.registration.seal_retry, str)
    ):
        ceiling = timedelta(seconds=MAX_SOURCE_LEASE_SECONDS)
    if (
        tuple(row[:4])
        != (
            w.agent,
            w.lease.fence,
            w.lease.until,
            sha256(w.lease.permit.bytes).digest(),
        )
        or not since <= row[4] < w.lease.until
        or not min(w.ticket.deadline, since + ttl) <= w.lease.until <= row[4] + ceiling
    ):
        raise PermissionError("Unexpected lease generation or duration.")


def _race(d: Driver, context: Context, t: Ticket, prior: Worker | None) -> Run:
    # Two independently authenticated workers. An SQL timeout is not a refusal.
    barrier = Barrier(2, timeout=10)

    def compete() -> Run | None:
        with context():
            barrier.wait()
            try:
                return d.start(t, held=prior)
            except DBAPIError as exc:
                if getattr(exc.orig, "sqlstate", None) != "P0001":
                    raise
                return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        contenders = [pool.submit(compete) for _ in range(2)]
        winners = [x for task in contenders if (x := task.result()) is not None]
    if len(winners) != 1:
        raise PermissionError("Expected exactly one accepted worker.")
    run = winners[0]
    w = run.worker
    if w.lease.fence != (prior.lease.fence + 1 if prior else 1):
        raise PermissionError("Unexpected competing worker generation.")
    try:
        replace(w, lease=w.lease.model_copy(update={"permit": uuid4()})).renew(
            w.lease.head
        )
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) != "P0001":
            raise
    else:
        raise PermissionError("Invalid worker permit accepted.")
    return run


class _Unconfirmed(Exception):
    """The lost result was independently detected and takeover refused."""


@dataclass(frozen=True, repr=False)
class _Controller:
    d: Driver
    dbname: str
    owner: Engine
    operator: Engine
    actor: str
    context: Context
    preflight: Preflight | None
    review: Inspect | None
    final: Final | None
    readback: Readback | None
    handoff: Handoff | None = None

    def _eligible(self, c: Connection) -> None:
        _identity(c, reader=True, actor=self.actor)

    def _begin(self, c: Connection) -> None:
        _start(c, self.dbname, read=True)
        self._eligible(c)

    def _link(self, c: Connection, probe: SourceProbe) -> None:
        if not inspect_receipt(c, probe.authority, actor=self.actor):
            raise PermissionError("No independent reference decision.")

    def _approve(
        self, c: Connection, probe: SourceProbe, run: Run, until: datetime
    ) -> None:
        packet, w = probe.packet, run.worker
        request = uuid4()
        self._link(c, probe)
        notify = probe._retained and isinstance(packet.seal_retry, str)
        # The Owner has a separate reader and a live lease to verify. A
        # short worker snapshot is refreshed independently after notification.
        stop = min(
            until,
            w.lease.until if notify else run.sources.until,
            probe.authority.expected.expires,
        )
        if probe._retained:
            marked = False

            def mark() -> None:
                nonlocal marked
                if marked:
                    raise PermissionError("Second Owner material read.")
                marked = True

            with ScopedReplay(marker=mark, clock=lambda: _clock(c)) as scope:
                original = _review(c, self.d, run, probe, request, stop, scope=scope)
                with self.owner.connect() as fresh:
                    self._begin(fresh)
                    self._link(fresh, probe)
                    probe.match(fresh, *original)
                    again = _review(
                        fresh,
                        self.d,
                        run,
                        probe,
                        request,
                        stop,
                        scope=scope,
                        second=True,
                    )
                    if (
                        not marked
                        or again[1:] != original[1:]
                        or again[0].expected != original[0].expected
                        or again[0].projections != original[0].projections
                        or again[0].first != original[0].first
                        or again[0].until != original[0].until
                    ):
                        raise PermissionError("Changed comparison between checks.")
        else:
            original = _review(c, self.d, run, probe, request, stop)

        if self.review:
            other = self.review(c, probe, request, stop)
            if (
                other[1:] != original[1:]
                or other[0].expected != original[0].expected
                or other[0].request != request
                or other[0].until > stop
            ):
                raise PermissionError("Controller and Owner disagree.")
            original = other
        vote, generation, worker, lease = original
        if (
            generation != w.lease.fence
            or worker != sha256(w.agent.bytes).hexdigest()
            or lease != w.lease.until
        ):
            raise PermissionError("Worker and observer differ.")
        probe.match(c, *original)
        if inspect(c, packet, vote, self.actor):
            raise PermissionError("Source already approved.")
        self.d.bridge.current()
        with self.operator.connect() as op:
            _start(op, self.dbname, read=False)
            _identity(op, reader=False, actor=self.actor)
            endorse(op, packet, vote, observed=vote.observed, audit_until=vote.until)
            # The Operator has the ticket lock. Independently reconfirm the
            # still-unsigned predecessor on a different read-only snapshot.
            with self.owner.connect() as last:
                self._begin(last)
                self._link(last, probe)
                probe.match(last, *original)
                if inspect(last, packet, vote, self.actor):
                    raise PermissionError("Changed approval before commit.")
                if self.final:
                    self.final(last, probe, *original)
                if _clock(last) + timedelta(seconds=7) >= vote.until:
                    raise TimeoutError("Insufficient time for commit and readback.")
                op.commit()
                with self.owner.connect() as audit:
                    self._begin(audit)
                    self._link(audit, probe)
                    if not inspect(audit, packet, vote, self.actor):
                        raise PermissionError("No committed source approval.")
                    if self.readback:
                        self.readback(audit, probe, vote)
                    verified = _clock(audit)
                    if verified >= vote.until:
                        raise TimeoutError("Late source readback.")
        if notify:
            # Owner can see the endorsement, but the service must still see
            # the original pending proposal until the notification commits.
            pending = run.pending_seal
            if (
                pending is None
                or pending.approved is not None
                or Witness.read(w, probe.authority.expected, "strategy", probe.head)
                != pending
            ):
                raise PermissionError("Premature approval visibility.")
            self.d.bridge.current()
            with self.operator.connect() as signal:
                _start(signal, self.dbname, read=False)
                _identity(signal, reader=False, actor=self.actor)
                notify_readback(
                    signal, packet, vote, verified=verified, actor=self.actor
                )
                self.d.bridge.current()
                if _clock(signal) + timedelta(seconds=7) >= vote.until:
                    raise TimeoutError("Late source notification.")
                signal.commit()

    def _launch(self, probe: SourceProbe, ready: Run | None) -> Run:
        with self.context():
            run = ready or _race(self.d, self.context, probe.ticket, None)
            if ready is None and self.d.probe(run, "collection") != probe:
                raise PermissionError("Different collection invitation.")
            with self.owner.connect() as audit:
                self._begin(audit)
                if ready is None:
                    _lease(audit, run.worker, probe.baseline, LOOKUP_LEASE_SECONDS)
            comparison = (
                probe.packet.comparison is not None
                and probe.positions == 2
                and probe.packet.dispatch_retry is None
            )
            if self.handoff:
                if not comparison or ready is not self.handoff.original:
                    raise PermissionError("Wrong recovery invitation.")
                recovered = self.handoff.launch()
                if recovered is None:
                    raise _Unconfirmed
                return recovered
            if comparison:
                acceptance(run)
            if asyncio.run(run.step(collect_only=comparison)) != "wait":
                raise PermissionError("Expected an unsigned proposal.")
            return run

    def phase(self, probe: SourceProbe, ready: Run | None) -> Run:
        d, t = self.d, probe.ticket
        task: Future[Run] | None = None

        def current() -> None:
            if task and task.done():
                task.result()
            elif self.handoff is not None:
                self.handoff.observer_current()
                return
            elif task is not None and d.bridge.permit is not None:
                observe_pending(d.bridge)
                return
            d.bridge.current()

        def signal(invite: SourceInvitation) -> None:
            nonlocal task
            if task is not None:
                raise PermissionError("Repeated trigger.")
            if custom:
                custom.signal(invite)
            if not invite.claimed:
                invite.claim(probe.scope)
            if self.handoff:
                self.handoff.observe(invite, probe)
            task = pool.submit(self._launch, probe, ready)

        until: datetime | None = None

        @contextmanager
        def fresh() -> Iterator[FreshReader]:
            nonlocal until
            began = monotonic()
            with self.owner.connect() as c:
                self._begin(c)
                until = _clock(c) + timedelta(seconds=99 - (monotonic() - began))
                yield (c, until, began) if observer.strategy else (c, until)

        def relay() -> PollReader:
            began = monotonic()
            c = opened.enter_context(self.owner.connect())
            self._begin(c)
            until = _clock(c) + timedelta(seconds=99 - (monotonic() - began))
            return PollReader(c, began, until, lambda: self._begin(c))

        with ThreadPoolExecutor(max_workers=1) as pool, ExitStack() as opened:
            start = monotonic()
            reader = opened.enter_context(self.owner.connect())
            self._begin(reader)
            connected = monotonic()
            self._link(reader, probe)
            receipt = monotonic() - connected
            link = probe.packet.continuation
            recovery = bool(
                link and link.lookup_retry and link.lookup_retry.citation_retry
            )
            if (
                reader.exec_driver_sql(
                    "SELECT gmi.security_contract_version()"
                ).scalar_one()
                != d.contract
            ):
                raise PermissionError("Wrong rehearsal contract.")
            tick = monotonic()
            now = _clock(reader)
            lag = max(0.001, monotonic() - tick)
            custom = self.preflight(probe) if self.preflight else None
            strategy = probe.phase == "strategy" and probe.packet.dispatch_retry is None
            observer = (
                replace(custom, signal=signal)
                if custom
                else SourceObserver(
                    start,
                    lag,
                    probe.scope,
                    signal,
                    lookup_retry=True,
                    lookup_lease=True,
                    cold=connected - start if recovery else None,
                    receipt_seconds=receipt if recovery else None,
                    cited_only=recovery and not strategy,
                    strategy=strategy,
                    reviews_only=strategy and probe.packet.comparison is not None,
                    seal_ack_seconds=8.0
                    if probe._retained and isinstance(probe.packet.seal_retry, str)
                    else None,
                )
            )
            probe.preflight(observer, catalog=d.contract)
            try:
                probe.preflight(
                    replace(observer, reviews_only=not observer.reviews_only),
                    catalog=d.contract,
                )
            except PermissionError:
                pass
            else:
                raise PermissionError("Incorrect remaining source budget admitted.")
            try:
                probe.preflight(
                    replace(observer, lookup_lease=False), catalog=d.contract
                )
            except PermissionError:
                pass
            else:
                raise PermissionError("Mismatched lease policy admitted.")
            with source_review(
                reader,
                observer=observer,
                deadline=min(t.deadline, probe.authority.expected.expires),
                authorized_until=now + timedelta(seconds=99 - (monotonic() - start)),
                current=current,
                resume=lambda: self._begin(reader),
                eligible=self._eligible,
                clock=_clock,
                observe=probe.observe,
                fresh=fresh,
                relay=relay,
                lease_check=probe,
            ) as c:
                if task is None or until is None:
                    raise PermissionError("No independent handoff.")
                run = task.result(timeout=10)
                _lease(c, run.worker, probe.baseline, observer.worker_seconds)
                self._approve(c, probe, run, until)
        comparison = strategy and probe.packet.comparison is not None
        if self.handoff and self.handoff.boundary == "restart":
            return self.handoff.seal(run)
        if probe._retained and isinstance(probe.packet.seal_retry, str):
            return _finish_retained(d, run)
        pause = probe.phase == "collection" and probe.packet.dispatch_retry is not None
        status = asyncio.run(run.step(require_witness=comparison))
        if status != ("wait" if pause else "recorded"):
            raise PermissionError("No independently confirmed source mark.")
        return run


def _finish_retained(d: Driver, run: Run) -> Run:
    """Use the deployed seal and lease transition, with fixture-only admission."""
    from unittest.mock import Mock

    from experiment_observer_driver import _Audit, _refuse

    from game_market_intel.services.experiment_confirmation import Confirmations
    from game_market_intel.services.experiment_reference_gate import resumable
    from game_market_intel.services.experiment_seal_handoff import finish
    from game_market_intel.services.experiment_statement import independent
    from game_market_intel.services.experiment_successor import (
        Position,
        Prior,
        Successor,
        claim_worker,
    )
    from game_market_intel.services.experiment_supervisor import Client
    from game_market_intel.services.joint_game_evidence import JointCollectorResources

    pending, w = run.pending_seal, run.worker
    previous = d.bridge.reference_gate
    if (
        pending is None
        or pending.approved is not None
        or w.bridge is not d.bridge
        or type(w.bridge.factory) is not _Isolated
        or not w.bridge.policy.synthetic
        or previous is None
        or type(previous.auditor) is not _Audit
        or run.client is not _refuse
        or not run.resources.synthetic
        or run.resources.transport_factory is None
        or run.resources.igdb_credentials is not None
        or d.wires
    ):
        raise PermissionError("Expected pending isolated comparison.")
    base = previous.auditor.base
    gate = replace(previous)
    if (
        base.reference_gate is not None
        or replace(base, reference_gate=gate) != d.bridge
    ):
        raise PermissionError("Wrong synthetic admission bridge.")

    # Successor.position and claim exclude synthetic rosters and transports.
    # Keep those guards intact. Supply only the isolated lane and its prefix,
    # with both sets of books read independently from the actual test database.
    def position() -> Position:
        base.current()
        snapshot = base.snapshot()
        statement = independent(base, snapshot)
        Confirmations(base).active(base.registration.seal, w.ticket)
        evidence = gate.auditor.read()
        journal = gate._books(snapshot, statement, evidence, base.clock())
        trace = base.source_trace(w.ticket, None)
        prior = Mock(spec=Prior, head=gate.expected.head, report=d.case.report)
        return Position(snapshot, prior, journal, trace, gate)

    def claim(
        state: Position,
        held: Worker | None,
        resources: JointCollectorResources,
        client: Client,
    ) -> Run:
        j, trace = state.journal, state.trace
        if (
            j is None
            or trace is None
            or state.gate is not gate
            or not resumable(state.snapshot, j, trace)
            or resources is not run.resources
            or client is not run.client
            or held is None
            or held.bridge is not base
            or replace(held, bridge=d.bridge) != w
        ):
            raise PermissionError("Missing original live worker on the base bridge.")
        worker = claim_worker(base, gate, j, held, trace)
        b = worker.bridge
        Confirmations(b).active(b.registration.seal, j.ticket)
        after = b.snapshot()
        statement = independent(b, after)
        evidence = gate.auditor.read()
        if (
            b.reference_gate is not gate
            or b != d.bridge
            or worker.lease.fence != w.lease.fence + 1
            or worker.agent == w.agent
            or worker.lease.permit == w.lease.permit
            or after != state.snapshot
            or gate._books(after, statement, evidence, b.clock()) != j
            or b.source_trace(j.ticket, None) != trace
            or evidence.sources != d.case.sources
        ):
            raise PermissionError("Changed comparison or invalid lease rotation.")
        sources = replace(
            run.sources,
            evidence=evidence,
            journal=j,
            previous=(state.prior.head,),
            earlier=(state.prior.report,),
            until=min(
                evidence.current.prior.until,
                worker.lease.until,
                j.ticket.deadline,
                gate.expected.expires,
            ),
        )
        return Run(sources, worker, after, run.executor, resources, client)

    lane = Mock(
        spec=Successor,
        study=Mock(bridge=base),
        plan=d.case.plan,
        position=position,
        claim=claim,
    )
    remembered: list[Worker] = []
    fresh = finish(lane, run, pending, remember=remembered.append)
    if remembered != [w, fresh.worker] or fresh.worker.bridge != d.bridge or d.wires:
        raise PermissionError("Unconfirmed isolated worker handoff.")
    # Driver.start requires its own equivalent bridge for the next draft turn.
    return replace(fresh, worker=replace(fresh.worker, bridge=d.bridge))


def exercise(
    d: Driver,
    permission: UUID,
    *,
    owner: Engine,
    operator: Engine,
    context: Context,
    preflight: Preflight | None = None,
    review: Inspect | None = None,
    final: Final | None = None,
    readback: Readback | None = None,
    interrupt_after_store: bool = False,
    restart: Engine | None = None,
    extra_engines: tuple[Engine, ...] = (),
    crash_at: Boundary = "saved",
) -> Result | Interrupted | None:
    """Start after the first closed lane. Call once per synthetic study.

    Each worker thread enters context() separately. Optional callbacks add
    controller checks before launch, at independent reconstruction, under
    the Operator lock and on the post-commit read. No write is retried.
    SC152 can stop before reviews for a later SC153 registration. Only the
    negative unknown-result fixture returns None, after proven refusal.
    """
    b = d.bridge
    paid = d.case.packet.comparison
    if interrupt_after_store and (paid or not d.case.packet.citation):
        raise ValueError("Expected SC152 interruption.")
    if restart is not None and paid is None:
        raise ValueError("Only SC153 can restart here.")
    if restart is None and (extra_engines or crash_at != "saved"):
        raise ValueError("Missing restart fixture.")
    if (
        type(b.factory) is not _Isolated
        or not b.policy.synthetic
        or not d.case.plan.history.synthetic
        or d.wires
        or not permission.int
    ):
        raise PermissionError("Expected unused isolated synthetic driver.")
    db = b.factory.dbname
    controller = _Controller(
        d,
        db,
        owner,
        operator,
        _actor(operator, db),
        context,
        preflight,
        review,
        final,
        readback,
    )
    with context():
        t = d.case.second(b.clock())
        if b.apply("enter", t.ticket, t.binding, permission, t.opens) != t.deadline:
            raise PermissionError("No matching fresh deadline.")
        first = controller.phase(d.collection_probe(t), None)
        initial = len(d.wires)
        if initial != (0 if d.case.packet.citation else 8):
            raise PermissionError("Wrong initial source count.")
        middle = d.start(t, held=first.worker)
        if paid:
            journal = middle.sources.journal
            if journal.steps or journal.references != paid.operations:
                raise PermissionError("Missing retained answers.")
            baseline = d.probe(middle, "strategy")
        else:
            journal = d.middle(middle)
            baseline = None
        earlier = b.clock()
        prepared = _race(d, context, t, middle.worker)
        if prepared.sources.journal != journal:
            raise PermissionError("Changed intermediate answers.")
        with owner.connect() as c:
            controller._begin(c)
            _lease(c, prepared.worker, earlier, LOOKUP_LEASE_SECONDS)
        if interrupt_after_store:
            return interrupt(d, prepared, owner)
        probe = baseline or d.probe(prepared, "strategy")
        expected = 0 if d.case.packet.dispatch_retry else 4 if paid else 6
        if restart is None:
            second = controller.phase(probe, prepared)
            contacts_used = len(d.wires) - initial
        else:
            with prepare(
                prepared,
                owner=owner,
                runtime=restart,
                context=context,
                start=lambda bridge, ticket, held, cursor: replace(
                    d, bridge=bridge
                ).start(ticket, held, resume=cursor),
                wires=d.wires,
                extra_engines=(operator, *extra_engines),
                crash_at=crash_at,
            ) as handoff:
                if crash_at in ("accepted", "renewed"):
                    handoff.expire_pending()
                try:
                    second = replace(controller, handoff=handoff).phase(probe, prepared)
                except _Unconfirmed:
                    if crash_at != "unknown":
                        raise
                    return None
                if crash_at == "unknown":
                    raise PermissionError("Unconfirmed result was replayed.")
                handoff.verify_seal()
                contacts_used = handoff.contacts
        dispatched = len(d.wires)
        if contacts_used != expected:
            raise PermissionError("Wrong comparison source count.")
        before = b.clock()
        sealed = d.start(t, held=second.worker)
        draft = fence_lease_seconds(probe=None, lane=2, count=3, catalog=d.contract)
        with owner.connect() as c:
            controller._begin(c)
            _lease(c, sealed.worker, before, draft)
            _entries(c, sealed)
        receipt = d.placement(sealed)
        if receipt.schedule is None or len(d.wires) != dispatched:
            raise PermissionError("Missing placement or repeated provider call.")
        return Result(
            t,
            (initial, contacts_used),
            (first.worker.lease.fence, second.worker.lease.fence),
            len(receipt.schedule.items),
        )

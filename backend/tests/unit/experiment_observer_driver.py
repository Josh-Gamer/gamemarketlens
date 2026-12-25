"""Exercise actual source leases, proposals and seals on isolated PostgreSQL.

Only the two intervening model replies are local fixture rows. The driver has
no endpoint, model client, observer approval or production connection factory.
"""

import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import Never
from uuid import UUID, uuid4

import httpx
from experiment_observer_worker import Scenario
from sqlalchemy import text
from test_experiment_acquisition import Sources as Synthetic
from test_experiment_native import drive, synthesis
from test_experiment_progress import POLICY, Storage
from test_experiment_sealed_carry import sealed_ready
from test_itad_history import event

from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.quality_pair.claim_graph import Link, Relation
from game_market_intel.research_reports.quality_pair.core import Answer, encoded
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_fresh import common_key
from game_market_intel.research_reports.quality_pair.experiment_input import Prepared
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Kind,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import Need
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.services import experiment_observation
from game_market_intel.services.experiment_bridge import (
    Bridge,
    Factory,
    Transaction,
    Worker,
)
from game_market_intel.services.experiment_carry import Suffix
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_continuation import Current
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_fresh_sources import Sources
from game_market_intel.services.experiment_linked_worker import confirmed
from game_market_intel.services.experiment_native import REQUIRED
from game_market_intel.services.experiment_reference_gate import (
    REFERENCE_TTL,
    Evidence,
    Gate,
    resumable,
)
from game_market_intel.services.experiment_reference_reader import position
from game_market_intel.services.experiment_source_review import Phase
from game_market_intel.services.experiment_statement import independent
from game_market_intel.services.experiment_successor import next_worker
from game_market_intel.services.experiment_transmission import Confirmation
from game_market_intel.services.experiment_witness import Receipt
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql import (
    citation_recovery_catalog,
    comparison_resume_catalog,
    dispatch_recovery_catalog,
    observer_retry_catalog,  # SC152
    operator_recovery_catalog,
    registered_recovery_catalog,
    seal_recovery_catalog,
)
from game_market_intel.storage.postgresql.evaluation_store import (
    EvaluationStore,
    Method,
)
from tools.experiment_draft_review import Placement
from tools.experiment_source_probe import SourceProbe
from tools.verification.experiment_journal_audit import fixture
from tools.verification.steam_store_fixtures import StoreFixture


def _refuse() -> Never:
    raise PermissionError("No model transport in the source rehearsal.")


@dataclass(frozen=True, repr=False)
class _Isolated:
    factory: Factory
    dbname: str

    def __post_init__(self) -> None:
        if not re.fullmatch("gmi_g16w_[0-9a-f]{12}", self.dbname):
            raise PermissionError("Not a synthetic rehearsal database.")

    @contextmanager
    def __call__(self, owner: UUID) -> Iterator[Transaction]:
        with self.factory(owner) as tx:
            store = tx.evaluation
            if type(store) is not EvaluationStore:
                raise PermissionError("Unexpected evaluation adapter.")
            verified = store._session.execute(
                text(
                    "SELECT current_database()=:db AND "
                    "inet_server_addr()=inet '127.0.0.1' AND "
                    "current_setting('gml.isolated_observer',true)='sc152-synthetic'"
                ),
                {"db": self.dbname},
            ).scalar_one()
            if verified is not True:
                raise PermissionError("Isolated database binding required.")
            yield tx


@dataclass(frozen=True, repr=False)
class _Audit:
    case: Scenario
    base: Bridge
    current: Current

    def read(self) -> Evidence:
        b, case = self.base, self.case
        pin = case.authority.expected
        now = b.clock()
        snap = b.snapshot()
        statement = independent(b, snap)
        first, second = snap.slices
        if (
            not b.policy.synthetic
            or first.head != pin.head
            or first.ticket.stopped != case.report.checked
            or second.ticket != case.second(second.ticket.opens)
        ):
            raise PermissionError("Different closed lane or new target.")
        Confirmations(b).active(pin.seal, second.ticket)
        case.authority.check(case.packet)
        op, sample, slot = position(case.packet, second)
        prior = replace(
            self.current.prior,
            now=now,
            until=min(now + REFERENCE_TTL, pin.expires, second.ticket.deadline),
        )
        current = replace(
            self.current,
            prior=prior,
            suffix=Suffix(
                case.packet,
                second.records,
                statement.receipts,
                statement.ordinary,
                statement.day,
            ),
            ticket=pin.ticket,
            approved=pin.rights,
            deadline=pin.expires,
            operation=op,
            sample=sample,
            slot=slot,
        )
        return Evidence(case.study[0], case.citation, current, case.sources, pin)


def _resources(
    case: Scenario, comparison: bool, wires: list[Stream], at: datetime
) -> JointCollectorResources:
    source = Synthetic()
    data = source.data
    target = case.packet.targets[1]
    peer = case.plan.screening.entries[0]
    title, app = (peer.name, peer.steam) if comparison else (target.title, target.steam)
    data.store = StoreFixture(title, app + 1, app)
    data.itad.title, data.itad.app_id = target.title, target.steam
    data.itad.lookup["game"]["title"] = target.title
    data.itad.info.update(title=target.title, appid=target.steam)

    def mock(stream: Stream) -> httpx.MockTransport:
        if case.packet.citation is not None and not comparison:
            raise PermissionError("No provider contact for a cited collection.")
        if stream not in REQUIRED:
            raise PermissionError("Unexpected synthetic provider.")
        local = source.transport(stream)

        async def send(request: httpx.Request) -> httpx.Response:
            wires.append(stream)
            if request.url.path == "/games/history/v2":
                item = case.packet.citation
                cutoff = item.cutoff if item is not None else at
                dated = (cutoff - timedelta(days=3)).isoformat()
                return httpx.Response(200, json=[event(dated)])
            return await local.handle_async_request(request)

        return httpx.MockTransport(send)

    return replace(
        source.resources(),
        configured_streams=REQUIRED,
        igdb_credentials=None,
        transport_factory=mock,
    )


@dataclass(frozen=True, repr=False)
class Driver:
    case: Scenario
    bridge: Bridge
    wires: list[Stream]
    _invited: dict[UUID, SourceProbe] = field(default_factory=dict, init=False)

    @property
    def contract(self) -> str:
        link = self.case.packet.continuation
        if self.case.packet.seal_retry is not None:
            return seal_recovery_catalog.CONTRACT
        if self.case.packet.operator_retry is not None:
            return operator_recovery_catalog.CONTRACT
        if self.case.packet.registered_retry is not None:
            return registered_recovery_catalog.CONTRACT
        if self.case.packet.dispatch_retry is not None:
            return dispatch_recovery_catalog.CONTRACT
        if link and link.lookup_retry and link.lookup_retry.citation_retry:
            return citation_recovery_catalog.CONTRACT
        if self.case.packet.comparison:
            return comparison_resume_catalog.CONTRACT
        return observer_retry_catalog.CONTRACT

    def collection_probe(self, ticket: Ticket) -> SourceProbe:
        """A cited collection has no supplier turn to renew the initial lease."""
        if ticket != self.case.second(ticket.opens):
            raise PermissionError("Wrong invitation ticket.")
        probe = SourceProbe(
            self.case.packet,
            self.case.authority,
            ticket,
            "collection",
            ticket.binding,
            0,
            None,
            self.bridge.clock(),
            lookup_lease=True,
            catalog=self.contract,
        )
        self._invited[ticket.ticket] = probe
        return probe

    def start(
        self, ticket: Ticket, held: Worker | None = None, *, resume: str | None = None
    ) -> Run:
        b, case = self.bridge, self.case
        gate = b.reference_gate
        if (
            gate is None
            or not b.policy.synthetic
            or ticket != case.second(ticket.opens)
            or (resume is not None and (held is not None or not case.packet.comparison))
            or held is not None
            and (held.bridge is not b or held.ticket != ticket)
        ):
            raise PermissionError("Different synthetic source worker.")
        Confirmations(b).active(case.packet.seal, ticket)
        before = b.snapshot()
        ledger = independent(b, before)
        evidence = gate.auditor.read()
        journal = gate._books(before, ledger, evidence, b.clock())
        trace = b.source_trace(ticket, None)
        if not resumable(before, journal, trace) or len(journal.steps) not in (0, 2):
            raise PermissionError("No complete source checkpoint.")
        if not journal.checkpoints and ticket.ticket not in self._invited:
            self.collection_probe(ticket)
        worker = (
            next_worker(held, journal, gate.expected)
            if held
            else b.claim(ticket, journal.head, resume=resume)
        )
        Confirmations(b).active(case.packet.seal, worker.ticket)
        after = b.snapshot()
        statement = independent(b, after)
        evidence = gate.auditor.read()
        if (
            before != after
            or gate._books(after, statement, evidence, b.clock()) != journal
            or b.source_trace(ticket, None) != trace
            or evidence.sources != case.sources
        ):
            raise PermissionError("Rehearsal changed during claim.")
        sources = Sources(
            case.plan,
            evidence,
            journal,
            (case.authority.expected.head,),
            (case.report,),
            min(
                evidence.current.prior.until,
                worker.lease.until,
                ticket.deadline,
                gate.expected.expires,
            ),
        )
        return Run(
            sources,
            worker,
            after,
            InlineResearchReportExecutor(),
            _resources(
                case,
                bool(journal.checkpoints and journal.position >= 2),
                self.wires,
                b.clock(),
            ),
            _refuse,
        )

    def probe(self, run: Run, phase: Phase) -> SourceProbe:
        """Before step(), bind the worker whose next renewal opens this turn."""
        run.check()
        j, w = run.sources.journal, run.worker
        strategy = phase == "strategy"
        if (
            w.bridge is not self.bridge
            or len(j.checkpoints) != int(strategy)
            or j.references != w.ticket.references(self.case.packet)
            or len(j.steps) != (2 - len(j.references) if strategy else 0)
        ):
            raise PermissionError("Unexpected phase or observation baseline.")
        if not strategy:
            invitation = self._invited.get(w.ticket.ticket)
            if (
                invitation is None
                or invitation.ticket != w.ticket
                or invitation.head != j.head
                or invitation.phase != phase
            ):
                raise PermissionError("Missing pre-claim invitation.")
            return invitation
        held = self.case.sources.order.lanes[1].retained
        return SourceProbe(
            self.case.packet,
            self.case.authority,
            w.ticket,
            phase,
            j.head,
            w.lease.fence,
            sha256(w.agent.bytes).hexdigest(),
            self.bridge.clock(),
            lookup_lease=True,
            catalog=self.contract,
            retained_scope=held.collection if held else None,
            retained_receipt=held.report.receipt if held else None,
        )

    def middle(self, run: Run) -> Journal:
        """Insert the two local model fixtures through authenticated test SQL."""
        run.check()
        j, w = run.sources.journal, run.worker
        if (
            w.bridge is not self.bridge
            or not w.bridge.policy.synthetic
            or not run.resources.synthetic
            or run.client is not _refuse
            or len(j.checkpoints) != 1
            or j.steps
            or j.references
            or self.case.packet.comparison
            or confirmed(w, j.head) != j
        ):
            raise PermissionError("Expected only a sealed synthetic collection.")
        lane, witness = run.sources.target(w)
        if isinstance(witness, Entry):
            raise PermissionError("A paid draft cannot seed synthetic replies.")
        flow = lane.data.root(
            expected=lane.data.key,
            deadline=self.case.packet.order.closes,
            synthetic=True,
        )
        _, answers = drive(flow, range(1, 3))
        for answer in answers:
            step = lane.decide(j, POLICY, root=witness.proof)
            if not isinstance(step, Action) or step.kind != "prepare":
                raise PermissionError("Expected an untouched synthetic position.")
            j = _seed(w, step, answer)
        # Re-evaluate both recorded answers with the actual frozen collection.
        if isinstance(lane.original(j, POLICY, []), Action):
            raise PermissionError("Missing original model response.")
        return j

    def placement(self, run: Run) -> Receipt:
        """Reopen both committed marks; simulate position three only in memory."""
        run.check()
        w, s = run.worker, run.sources
        t, j, packet = w.ticket, s.journal, self.case.packet
        if (
            w.bridge is not self.bridge
            or not w.bridge.policy.synthetic
            or not run.resources.synthetic
            or run.client is not _refuse
            or len(j.checkpoints) != 2
            or j.position != 2
            or j.references != t.references(packet)
            or confirmed(w, j.head) != j
        ):
            raise PermissionError("Two recorded synthetic source phases required.")
        lane, root = s.target(w)
        if isinstance(root, Entry):
            raise PermissionError("A paid draft already has a third answer.")
        result = s.strategy(w, lane, root)
        saved = j.checkpoints[1]
        custody, source = result.strategy, result.report.trace
        if packet.dispatch_retry:
            retained = self.case.sources.order.lanes[1].retained
            if (
                retained is None
                or retained.report.trace != source
                or self.wires
                or w.native_receipts().receipts
                or packet.effective_path(2)
            ):
                raise ValueError("Unexpected comparison dispatch or binding.")
        elif len(source.receipts) != len(packet.effective_path(2)):
            raise ValueError("Wrong number of physical contacts.")

        def decide(book: Journal) -> Action | Need:
            action = lane.decide(
                book,
                POLICY,
                root=root.proof,
                result=result,
                strategy=saved.evidence,
            )
            if not isinstance(action, (Action, Need)):
                raise ValueError("Unexpected rehearsal stage.")
            return action

        step = decide(j)
        if (
            not isinstance(step, Action)
            or step.kind != "prepare"
            or step.proposal.slot != 3
            or step.proposal.request is None
        ):
            raise ValueError("Missing draft position.")

        class Draft(Storage):
            """Only new synthetic requests use the actual next worker generation."""

            def append(self, kind: Kind, pos: int, data: bytes, pin: str) -> None:
                if pos != 3 or kind not in ("request", "dispatch", "response"):
                    raise ValueError("Unexpected synthetic draft entry.")
                super().append(kind, pos, data, pin)
                if self.now >= min(s.until, w.lease.until, t.deadline):
                    raise PermissionError("Simulated draft outlived its lease.")
                entry = self.entries[-1]
                if kind != "response":
                    stamp = (
                        f"paired-entry-v1/{entry.ticket}/{entry.seq}/{entry.prior}/"
                        f"{kind}/{pos}/{pin}/{entry.checksum}/{w.agent}/{w.lease.fence}"
                    )
                    self.tip = sha256(stamp.encode("ascii")).hexdigest()
                    entry = entry.model_copy(
                        update=dict(
                            head=self.tip, worker=w.agent, generation=w.lease.fence
                        )
                    )
                    self.entries[-1] = entry
                entry.check()

        store = Draft(packet.order, 2, t.binding, registration=packet)
        view = run.snapshot.slices[-1]
        store.entries = list(view.entries)
        store.rows = list(view.records)
        store.ticket, store.tip = t, view.head
        store.spent = sum(row.consumed or 0 for row in view.records)
        store.now = self.bridge.clock()
        if store.recover() != j:
            raise ValueError("Wrong isolated journal.")
        request = step.proposal.request.envelope
        store.record(
            step,
            f"resp_simulated_{step.proposal.operation.hex}",
            synthesis(json.loads(request["input"]), subjects=2),
        )
        simulated = store.recover()
        if (
            tuple(store.entries[:-3]) != view.entries
            or tuple(store.rows[:-1]) != view.records
            or simulated.steps[:-1] != j.steps
            or simulated.checkpoints != j.checkpoints
            or any(
                (e.worker, e.generation) != (w.agent, w.lease.fence)
                for e in store.entries[-3:-1]
            )
        ):
            raise ValueError("Changed PG prefix or stale draft worker.")
        need = decide(simulated)
        if (
            not isinstance(need, Need)
            or need.kind != "inventory"
            or not isinstance(need.source, Prepared)
        ):
            raise ValueError("Missing placement review.")
        roles: dict[str, Relation] = {
            "observation": "observation",
            "quotation": "testimony",
            "analysis_judgement": "experience_contrast",
        }
        draft = need.source
        links = tuple(
            Link(
                unit_id=u["unit_id"], relation=roles[u["classification"]], depends_on=()
            )
            for u in draft.packet["units"]
        )
        evidence = tuple(
            EvidenceUse(
                key=f.evidence,
                record=f.record_sha256,
                license_sha256=packet.order.selections[1].evidence_rights,
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=packet.order.closes + timedelta(hours=1),
                revoked=False,
            )
            for f in draft.compile(links).facts
        )
        vote = Placement(
            self.case.authority,
            t,
            need.head,
            source.key,
            lane.data.key,
            custody.key,
            common_key(draft, links),
            links,
            evidence,
        )
        receipt = vote.evaluate(
            packet,
            simulated,
            need,
            sources=source.key,
            at=store.now,
            subject=lane.data,
            comparison=custody,
            origin=None,
            paid=lane.prefix.answers if lane.prefix else None,
            policy=POLICY,
        )
        run.check()
        if (
            not receipt.schedule
            or receipt.schedule.sources != source.key
            or confirmed(w, j.head) != j
            or s.physical(w) != source
        ):
            raise ValueError("Unconfirmed projection or changed source ledger.")
        return receipt


def driver(
    scenario: Scenario,
    *,
    dbname: str,
    factory: Factory,
    authorize: Callable[[], None],
    permit: Callable[[], None],
    release: Callable[[], str],
    clock: Callable[[], datetime],
) -> Driver:
    if not POLICY.synthetic or not scenario.plan.history.synthetic:
        raise PermissionError("Synthetic workflow only.")
    _, current = sealed_ready(scenario.study)
    b = Bridge(
        _Isolated(factory, dbname),
        scenario.packet,
        scenario.approval,
        POLICY,
        release,
        authorize,
        clock,
        permit=permit,
    )
    audit = _Audit(scenario, b, current)
    pin = scenario.authority.expected
    gate = Gate(audit, pin, scenario.authority.approval)
    return Driver(scenario, replace(b, reference_gate=gate), [])


def _seed(worker: Worker, step: Action, answer: Answer) -> Journal:
    """Use separate transactions for the isolated database fixture transitions."""
    b, p = worker.bridge, step.proposal
    req = p.request
    if (
        type(b.factory) is not _Isolated
        or b.policy is not POLICY
        or not POLICY.synthetic
        or req is None
        or step.kind != "prepare"
        or p.position not in (1, 2)
        or p.slot != p.position
        or worker.ticket.lane != 2
        or req.binding(p.operation, p.slot).request_sha256 != answer.request_hash
    ):
        raise PermissionError("Only two bound synthetic fixture positions.")
    p.check(POLICY)

    def transition(method: Method, *args: object) -> object:
        Confirmations(b).active(b.registration.seal, worker.ticket)
        with b.factory(b.approval.scope.owner) as tx:
            value = tx.evaluation.apply(b.approval.scope, method, args)
            tx.commit()
        return value

    # No synthetic request ever enters the production model dispatch gate.
    head = transition(
        "prepare",
        *worker.args(step.head),
        p.operation,
        p.sample,
        p.position,
        p.slot,
        p.proof,
        p.checksum,
        p.content,
    )
    if not isinstance(head, str):
        raise ValueError("No synthetic reservation.")
    reserved = compare(confirmed(worker, head), p, POLICY)
    if not isinstance(reserved, Action) or reserved.kind != "reserved":
        raise ValueError("Expected one committed reservation.")
    ident = uuid4()
    sent = transition("contact", *worker.args(head), p.operation, 0, ident)
    if not isinstance(sent, str):
        raise ValueError("No synthetic contact.")
    receipt = transition("confirm", *worker.args(sent), p.operation, 0, ident)
    stamp = Confirmation.model_validate_json(json.dumps(receipt, allow_nan=False))
    journal = confirmed(worker, sent)
    action = compare(journal, p, POLICY)
    if not isinstance(action, Action) or action.kind != "unknown":
        raise ValueError("Different fixture contact.")
    stamp.verify(journal, action, 0, ident)
    raw = {
        **fixture(p.slot)[1].bill,
        "id": f"resp_simulated_{p.operation.hex}",
        "status": "completed",
        "metadata": req.envelope["metadata"],
        "store": True,
        "background": True,
        "tools": [],
        "tool_choice": "none",
        "output": [
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=encoded(answer.value))],
            )
        ],
    }
    observation = experiment_observation.inspect(journal, action, raw, POLICY)
    if observation.state != "answered" or observation.actual != 15000:
        raise ValueError("Unexpected synthetic result or posting.")
    worker.seen(action, ident, observation.remote)
    invoice, body = observation.settlement(confirmed(worker, sent))
    tip = worker.complete(action, ident, invoice, body)
    final = confirmed(worker, tip)
    if final.steps[-1].ledger.state != "answered":
        raise ValueError("Unconfirmed synthetic response.")
    return final

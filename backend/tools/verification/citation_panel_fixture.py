"""Shared synthetic R4 five-call ledger for the R5 single-cell transfer.

Exercise the actual request builder, answer verifier, seals and tariff. No
PostgreSQL fixture startup, real provider or material recovery is needed.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid5

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import MODEL, encoded
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Balances,
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
    ORDERED,
    project,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    COMBINED_FEE,
    ORDERED_FEES,
    PRIOR_FEE,
    R2_LIMIT,
    UNIT,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_observation, experiment_panel
from game_market_intel.services.experiment_panel_projection import Lane
from tools.verification.frozen_history_probe import Rows, _digest
from tools.verification.independent_panel_probe import _SPENT
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)

if TYPE_CHECKING:
    from test_experiment_panel_projection import Projection
    from test_experiment_progress import Storage


# Synthetic uncached + cached + written input, 7000 output tokens each.
# These are constructed examples, not the historical supplier token counts.
_USAGE = ((91139, 0, 1), (81909, 8, 0), (91240, 8, 1), (82457, 3, 0), (74042, 3, 0))
_PRIOR = PRIOR_FEE + COMBINED_FEE


def _unsupported(doc: Row, choices: Row) -> None:
    """A real target locator in the wrong evidence set passes the R4 grammar."""
    target = doc["language"]
    for side in ("left", "right"):
        if not doc[side]:
            continue
        version = next(x for x in doc[side] if x["language"] == target)
        for unit, item in zip(doc["rubric"], choices[side], strict=True):
            for section in version["sections"]:
                for p in section["paragraphs"]:
                    if set(unit["supporting"]).isdisjoint(p["supporting"]):
                        item["support"] = "complete"
                        item[LOCALE[target]] = p["id"] + ";"
                        return
    raise AssertionError("Synthetic R4 case lacks a contrary location.")


def _raw(store: Storage, panel: CitedPanel, action: Action) -> Row:
    if TYPE_CHECKING:
        from test_experiment_panel_compact import _short
        from test_experiment_panel_relations import linked_answer
    else:
        from tests.unit.test_experiment_panel_compact import _short
        from tests.unit.test_experiment_panel_relations import linked_answer

    proposal = action.proposal
    req = proposal.request
    assert req and req.nonce
    pos = proposal.position
    prior, nonce = experiment_panel._recover(store.recover(), panel)
    assert nonce == req.nonce
    ask = panel.advance(
        prior, expected=panel.key, at=panel.opened, nonce=nonce
    ).next_vote
    assert ask and ask.key == proposal.proof and ask.ordinal == pos
    assert ask.packet.assignment.display.language == ("en" if pos <= 3 else "zh-CN")
    body = ask.packet.body
    wire = req.envelope
    assert wire["input"] == project(body)
    assert wire["text"]["format"]["name"] == "OrderedResponse"
    answer = linked_answer(body, disagree=pos == 2)
    choices = _short(ask.packet, answer)
    for side in ("left", "right"):
        for item in choices[side]:
            for field in LOCALE.values():
                item[field] = "".join(key + ";" for key in item[field])
    if pos == 5:
        _unsupported(json.loads(wire["input"]), choices)
    incoming, cached, written = _USAGE[pos - 1]
    return dict(
        id="resp_" + proposal.operation.hex,
        status="completed",
        model=MODEL,
        service_tier="default",
        metadata=wire["metadata"],
        store=False,
        background=False,
        tools=[],
        tool_choice="none",
        usage=dict(
            input_tokens=incoming,
            output_tokens=7000,
            total_tokens=incoming + 7000,
            input_tokens_details=dict(cached_tokens=cached, cache_write_tokens=written),
            output_tokens_details=dict(reasoning_tokens=0),
        ),
        output=[
            dict(
                type="message",
                status="completed",
                content=[dict(type="output_text", text=encoded(choices))],
            )
        ],
    )


def ordered_rows(
    panel: CitedPanel,
    ticket: UUID,
    *,
    history: str,
    day_spent: int = _PRIOR,
    spent: int = _SPENT + _PRIOR,
    held: int = UNIT,
    day_held: int = 0,
) -> Rows:
    """Only a synthetic original roster, never a live reader or model client."""
    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        return _rows(panel, ticket, history, day_spent, spent, held, day_held)


def _rows(
    panel: CitedPanel,
    ticket: UUID,
    history: str,
    day_spent: int,
    spent: int,
    held: int,
    day_held: int,
) -> Rows:
    if TYPE_CHECKING:
        from test_experiment_progress import POLICY
    else:
        from tests.unit.test_experiment_progress import POLICY, Storage

    assert __debug__ and panel.synthetic and POLICY.synthetic
    reg, order = panel.registration, panel.batch
    assert order.rules.review_protocol == ORDERED and reg.order == order
    store = Storage(order, 0, panel.key, registration=reg)
    store.ticket = store.ticket.model_copy(
        update=dict(ticket=ticket, opens=panel.opened)
    )
    store.agent = uuid5(ticket, "worker")
    store.now = panel.opened
    day = store.now.date()
    session = uuid5(ticket, "session")
    credential = sha256(ticket.bytes + b"synthetic-queue").digest()
    start = experiment_panel.advance(panel, store.recover(), POLICY)
    assert isinstance(start, Checkpoint)
    store.mark(start)
    accepted = store.now
    rows: Rows = {}

    def add(name: str, **values: object) -> None:
        rows.setdefault("evaluation_" + name, []).append(values)

    def balances(reserved: int = 0) -> Balances:
        shared = (held + reserved, spent, 0, int(bool(reserved)))
        return shared, shared, (day_held + reserved, day_spent, 0)

    cap = sum(balances()[2]) + reg.budget.total
    daily = reg.budget.daily
    checks: list[Check] = []

    def check(
        reason: Literal["admit", "reserve", "dispatch", "confirm"],
        operation: UUID | None = None,
    ) -> None:
        checks.append(
            Check(
                ticket=ticket,
                operation=operation,
                reason=reason,
                checked=store.now,
                policy_id="synthetic",
                ordinary=cap,
                day_receipt=daily.receipt if daily else None,
                effective=daily.nano if daily else cap,
                owner_limit=None,
                site_limit=None,
                exposure=UNIT if operation else R2_LIMIT,
                balances=balances(UNIT if operation else 0),
            )
        )

    check("admit")
    for pos, fee in enumerate(ORDERED_FEES, 1):
        action = experiment_panel.advance(panel, store.recover(), POLICY)
        assert isinstance(action, Action) and action.kind == "prepare"
        p = action.proposal
        op = p.operation
        assert p.position == pos and p.slot == 23 + pos and p.checksum is not None
        assert op == uuid5(ticket, f"blind-v1/{pos}")
        store.append("request", pos, p.content, p.proof)
        issued = store.now
        reserve = Posting(
            reason="reserve",
            account_day=day,
            held_change=UNIT,
            spent_change=0,
            prior=balances(),
            balances=balances(UNIT),
        )
        check("reserve", op)
        store.append("dispatch", pos, op.bytes + bytes.fromhex(p.checksum), p.proof)
        sent = store.now
        check("dispatch", op)
        check("confirm", op)
        row = Record(
            study=order.rules.study,
            owner=order.owner,
            approval=order.approval,
            sample=p.sample,
            operation=op,
            slot=p.slot,
            pin=p.proof,
            request=p.checksum,
            issued=issued,
            dispatched=sent,
            response=None,
            state=None,
            consumed=None,
            evidence=None,
            bill=None,
            postings=(reserve,),
        )
        store.rows.append(row)
        journal = store.recover()
        pending = compare(journal, p, POLICY)
        assert isinstance(pending, Action) and pending.kind == "unknown"
        observation = experiment_observation.inspect(
            journal, pending, _raw(store, panel, action), POLICY, panel=panel
        )
        assert observation.actual == fee and observation.document
        if pos < 5:
            assert observation.state == "answered" and observation.document.review_seal
        else:
            assert observation.state == "invalid" and observation.document.failure
            assert observation.document.failure.code == "panel_citation"
        rid = observation.remote.response_id
        bound = row.model_copy(update=dict(response=_digest(rid)))
        store.rows[-1] = bound
        invoice, content = observation.settlement(store.recover())
        proof = invoice["evidence"]
        add(
            "contacts",
            operation=op,
            contact=uuid5(op, "contact"),
            ordinal=0,
            issued=sent,
            checked=sent,
            received=sent + timedelta(milliseconds=10),
            worker=store.agent,
            generation=1,
            head=store.tip,
            status="completed",
            fingerprint=observation.remote.response_sha256,
        )
        store.append("response", pos, content, proof)
        spent += fee
        day_spent += fee
        settled = Posting(
            reason="settle",
            account_day=day,
            held_change=-UNIT,
            spent_change=fee,
            prior=reserve.balances,
            balances=balances(),
        )
        terminal = dict(
            state=observation.state,
            consumed=fee,
            evidence=proof,
            bill=invoice["bill"],
        )
        store.rows[-1] = bound.model_copy(
            update=dict(**terminal, postings=(reserve, settled))
        )
        assert store.rows[-1].reconcile(POLICY) == (0, fee)
        add(
            "positions",
            ticket=ticket,
            operation=op,
            position=pos,
            slot=p.slot,
            sample=p.sample,
            request=p.checksum,
            pin=p.proof,
        )
        add(
            "holds",
            operation=op,
            reserved_session=session,
            issued=issued,
            dispatched=sent,
            account_day=day,
            response_id=rid,
        )
        add("results", operation=op, recorded=store.now, **terminal)
        for posting in (reserve, settled):
            add("postings", operation=op, **posting.model_dump())

    stopped = store.now + timedelta(milliseconds=20)
    assert stopped.date() == day and stopped < store.ticket.deadline
    store.ticket = store.ticket.model_copy(update={"stopped": stopped})
    journal = store.recover()
    assert journal.steps[-1].state == "failed" and len(store.entries) == 16
    votes, _ = experiment_panel._recover(journal, panel)
    assert len(votes) == 4
    progress = panel.advance(votes[:3], expected=panel.key, at=panel.opened)
    assert len(progress.results) == 1 and progress.results[0].language == "en"
    assert progress.next_vote and progress.next_vote.ordinal == 4
    reconcile(
        order,
        reg.budget,
        store.ticket,
        tuple(store.rows),
        tuple(checks),
        seal=reg.budget.key,
        day_receipt=daily.receipt if daily else None,
        registration=reg,
    )
    for guard in checks:
        add("risk_checks", **guard.model_dump())
    for entry in store.entries:
        entry.check()
        add("entries", **entry.model_dump())
    add("tickets", study=order.rules.study, **store.ticket.model_dump())
    add("decisions", study=order.rules.study, lane=-2, decided=stopped)
    end = store.ticket.deadline
    add(
        "panel_starts",
        ticket=ticket,
        binding=panel.key,
        protocol_hash=ORDERED,
        history_pin=history,
        checkpoint=store.entries[0].head,
        worker=store.agent,
        generation=1,
        session_pin=sha256(session.bytes + credential + V3.encode()).digest(),
        session_deadline=end,
        idle_deadline=end,
        accepted=accepted,
        auth_until=end,
    )
    rows["model_queue"] = [
        dict(
            kind="experiment",
            operation_id=ticket,
            owner_user_id=order.owner,
            session_id=session,
            session_policy=V3,
            credential_digest=credential,
            state="cancelled",
            deadline=end,
            finished_at=stopped,
        )
    ]
    return rows


def _original(owner: UUID, trial: UUID) -> CitedPanel:
    import pytest

    if TYPE_CHECKING:
        import test_experiment_target
        import test_joint_game_evidence
        from test_experiment_cited_panel import roster
    else:
        from tests.unit import test_experiment_target, test_joint_game_evidence
        from tests.unit.test_experiment_cited_panel import roster

    with installed_offline_cli_guards(), pytest.MonkeyPatch.context() as mp:
        attest_offline_cli_guards()
        mp.setattr(test_joint_game_evidence, "OWNER", owner)
        mp.setattr(test_experiment_target, "OWNER", owner)
        panel = roster(mp)
    assert panel.synthetic and panel.batch.owner == owner
    reg = panel.registration.model_copy(update={"trial": trial})
    return replace(panel, registration=reg)


def _projection(
    original: CitedPanel, study: UUID, opened: datetime, protocol: str
) -> Projection:
    if not TYPE_CHECKING:
        from tests.unit.test_experiment_panel_projection import Projection

    reg = original.registration
    old = reg.order
    assert reg.continuation and protocol in (ORDERED, CITATION)
    end = opened + timedelta(seconds=old.rules.max_seconds)

    def pin(label: str) -> str:
        return _digest(study.hex + ":" + label)

    targets = tuple(
        t.model_copy(update=dict(sample=uuid5(study, str(i))))
        for i, t in enumerate(reg.targets)
    )
    order = old.model_copy(
        update=dict(
            opens=opened,
            closes=end,
            approval=pin("allow"),
            rules=old.rules.model_copy(
                update=dict(study=study, review_protocol=protocol)
            ),
            selections=tuple(
                before.model_copy(
                    update=dict(
                        sample=t.sample, target=t.key, evidence_rights=pin(t.key)
                    )
                )
                for before, t in zip(old.selections, targets, strict=True)
            ),
        )
    )
    packet = reg.model_copy(
        update=dict(
            order=order,
            scope=order.key,
            deployment=("c" if protocol == ORDERED else "d") * 40,
            targets=targets,
            budget=Budget.quoted(order, daily=None),
            continuation=reg.continuation.model_copy(
                update=dict(ticket=uuid5(study, "first-marker"), until=end)
            ),
        )
    )

    def lane(i: int) -> Lane:
        case = original.cases[i]
        expiry = end + timedelta(seconds=1)
        return Lane(
            head=original.heads[i],
            case=case.key,
            signature=_digest(f"signature-{i}"),
            closed=original.opened,
            authority=order.selections[i].evidence_rights,
            retain_until=expiry,
            revoked=False,
            evidence=tuple(
                use.model_copy(
                    update=dict(
                        license_sha256=pin(f"renewed-{i}-{use.key}"),
                        valid_until=expiry,
                    )
                )
                for use in case.custody.evidence
            ),
        )

    a, b = lane(0), lane(1)
    return Projection(
        original,
        packet,
        (a, b),
        (a.head, b.head),
        (a.signature, b.signature),
        original.opened + timedelta(seconds=1),
        opened + timedelta(seconds=1),
    )

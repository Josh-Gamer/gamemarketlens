"""Exercise independent contexts, recovery and separate diagnostic materials."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_batch import (
    Batch,
    Selection,
    charges,
    quote_key,
)
from game_market_intel.research_reports.quality_pair.experiment_blind import (
    Packet,
    Response,
)
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
    replay,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    Case,
    Panel,
    Receipt,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Inputs,
    Observation,
    Stream,
)

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_blind import response
    from test_experiment_protocol import NOW
    from test_experiment_stream import independent, offers, respond
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_blind import response
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_stream import independent, offers, respond


def _run(inputs: Inputs, mode: str) -> bytes:
    stream = Stream(inputs)
    while len(stream.steps) < 16:
        ask = stream.request()
        if not ask:
            stream.skip()
            continue
        stream.accept(
            Observation(
                ordinal=ask.slot.ordinal, pin=ask.pin, body=respond(stream, ask, mode)
            )
        )
    assert stream.first
    result = replay(
        inputs.canonical,
        inputs.spec,
        stream.first,
        inputs.baseline,
        inputs.spec.upstream,
        tuple(stream.finals),
        revised=stream.revised,
        adjudication=stream.ruling,
        corrections=tuple(stream.fixes),
    )
    return (
        FixedMaterial(
            canonical=inputs.canonical, baseline=inputs.baseline, result=result
        )
        .model_dump_json()
        .encode()
    )


def panel(mode: str) -> Panel:
    source = offers() if mode != "clean" else independent()
    plan, receipt = freeze(source, uuid4(), NOW)
    data = _run(source, mode)
    slots = charges()
    batch = Batch(
        version="new-control-v1",
        owner=receipt.owner,
        rules=plan.rules,
        approval=digest("test only"),
        quote=quote_key(),
        selections=(
            Selection(
                sample=source.spec.sample,
                scope=receipt.original_scope,
                igdb=1,
                steam=2,
                evidence_rights=digest("fixture"),
                unseen=digest("synthetic"),
            ),
        ),
        opens=NOW,
        closes=plan.deadline,
        research_nano=sum(slots[:-18]),
        review_nano=sum(slots[-18:]),
        total_nano=sum(slots),
    )
    case = Case(
        plan,
        source,
        receipt,
        ("qualifications", "uncertainty"),
        data,
        sha256(data).hexdigest(),
    )
    return Panel(batch, (case,), (digest("one"), digest("two"), digest("judge")), NOW)


def _reply(packet: Packet) -> Response:
    reply = response(packet)
    if "not_applicable" not in packet.outcomes:
        return reply
    return reply.model_copy(
        update={
            "preference": "tie",
            "left" if packet.outcomes[0] == "not_applicable" else "right": (),
        }
    )


def _vote(p: Panel, ask: Request, reply: Response) -> Receipt:
    return ask.record(
        p.cases[0].plan,
        reply,
        context=digest(["context", ask.key]),
        accounting=digest(["accounting", ask.key]),
        expected=ask.key,
    )


@pytest.mark.parametrize(
    ("mode", "fixed"), [("number", "en"), ("mixed", "zh-CN"), ("clean", None)]
)
def test_rounds(mode: str, fixed: str | None) -> None:
    p = panel(mode)
    case = p.cases[0]
    history: tuple[Receipt, ...] = ()
    for step in range(19):
        progress = p.advance(history, expected=p.key, at=NOW)
        ask = progress.next_vote
        if not ask:
            break
        package = ask.packet
        view = json.loads(package.body)
        display = package.assignment.display
        assert not any(
            x in package.body
            for x in (
                case.checksum,
                ask.nonce,
                display.reviewer,
                "material_sha256",
                "review_withheld",
                "fixture preference",
                "first_visible",
                "not_applicable",
            )
        )
        if display.stage == "raw":
            assert len(progress.results) >= 3 and all(
                r.stage == "first_visible" for r in progress.results[:3]
            )
            assert ("not_applicable" in package.outcomes) == (display.language != fixed)
            raw = "left" if package.assignment.candidate == "right" else "right"
            changed = package.assignment.candidate
            assert len(view[raw]) == 3
            assert len(view[changed]) == (3 if display.language == fixed else 0)
            if mode == "number" and fixed == display.language:
                assert "999 distinct choices" in str(
                    view[raw]
                ) and "999 distinct choices" not in str(view[changed])
            if display.language != fixed:
                with pytest.raises(ValueError):
                    _vote(p, ask, response(package))
        else:
            assert "999 distinct choices" not in package.body
            assert package.outcomes[
                0 if package.assignment.candidate == "left" else 1
            ] == ("partial" if mode == "mixed" else "delivered")
        reply = _reply(package)
        if step == 1:
            reply = reply.model_copy(update={"preference": "tie"})
        vote = _vote(p, ask, reply)
        history += (Receipt.model_validate_json(vote.model_dump_json()),)
    assert (
        progress.next_vote is None and len(history) == 13 and len(progress.skipped) == 5
    )
    assert [r.language for r in progress.results] == ["en", "zh-CN", "zh-TW"] * 2
    assert len({r.response.packet for r in history}) == 13
    for i, result in enumerate(progress.results):
        assert result.pair and (result.pair.ruling is not None) == (i == 0)
        old, new, _ = result.pair.read(case.plan)
        assert old.denominator == 4
        assert new.denominator == (4 if i < 3 or result.language == fixed else 0)
    with pytest.raises(ValueError):
        p.advance((*history, history[0]), expected=p.key, at=NOW)


def _two_samples() -> Panel:
    p = panel("number")
    initial = independent()
    spec = initial.spec.model_copy(update={"study": p.batch.rules.study})
    source = initial.model_copy(
        update={
            "spec": spec,
            "lineage": digest(
                [
                    spec.root,
                    "control-v1",
                    "claim-editions-v1",
                    digest(initial.strategy.model_dump(mode="json"))
                    if initial.strategy
                    else None,
                ]
            ),
        }
    )
    plan, receipt = freeze(source, p.batch.owner, NOW)
    receipt = receipt.model_copy(update={"original_scope": digest("second scope")})
    plan = plan.model_copy(update={"custody": receipt.key})
    data = _run(source, "clean")
    extra = Case(
        plan, source, receipt, p.cases[0].criteria, data, sha256(data).hexdigest()
    )
    sample = Selection(
        sample=spec.sample,
        scope=receipt.original_scope,
        igdb=3,
        steam=4,
        evidence_rights=digest("fixture"),
        unseen=digest("second"),
    )
    batch = p.batch.model_copy(
        update={
            "selections": (*p.batch.selections, sample),
            "research_nano": 2 * p.batch.research_nano,
            "review_nano": 2 * p.batch.review_nano,
            "total_nano": 2 * p.batch.total_nano,
        }
    )
    return replace(p, batch=batch, cases=(*p.cases, extra))


def test_entire_roster_seals_first_delivery_before_diagnostic_review() -> None:
    p = _two_samples()
    history: tuple[Receipt, ...] = ()
    for i in range(13):
        pending = p.advance(history, expected=p.key, at=NOW)
        ask = pending.next_vote
        assert ask
        if i == 12:
            assert (
                ask.ordinal == 10
                and ask.packet.assignment.display.stage == "raw"
                and len(pending.results) == 6
            )
            break
        case = p.cases[i // 6]
        assert ask.sample == case.inputs.spec.sample
        assert ask.packet.assignment.display.stage == "first_visible"
        assert ask.packet.assignment.display.reviewer == p.reviewers[i % 2]
        if i == 6:
            with pytest.raises(ValueError):
                ask.record(
                    p.cases[0].plan,
                    _reply(ask.packet),
                    context=digest("wrong"),
                    accounting=digest("wrong charge"),
                    expected=ask.key,
                )
            with pytest.raises(ValueError):
                p.advance(history + (history[0],), expected=p.key, at=NOW)
        history += (
            ask.record(
                case.plan,
                _reply(ask.packet),
                context=digest(["model", i]),
                accounting=digest(["bill", i]),
                expected=ask.key,
            ),
        )
    for other in (
        replace(p, cases=p.cases[::-1]),
        replace(p, cases=p.cases[:1]),
        replace(p, reviewers=(p.reviewers[0],) * 3),
    ):
        with pytest.raises(ValueError):
            other.advance((), expected=other.key, at=NOW)


def test_missing_or_reused_ballots_block_progress() -> None:
    p = panel("number")
    case = p.cases[0]
    ask = p.advance((), expected=p.key, at=NOW).next_vote
    assert ask and ask.ordinal == 1
    assert p.advance((), expected=p.key, at=NOW, nonce=ask.nonce).next_vote == ask
    first = _vote(p, ask, _reply(ask.packet))
    pending = p.advance((first,), expected=p.key, at=NOW)
    other = pending.next_vote
    assert other and other.ordinal == 2 and other.packet.body != ask.packet.body
    second = _vote(p, other, _reply(other.packet))
    for invalid in (
        first,
        second.model_copy(update={"accounting": first.accounting}),
        second.model_copy(update={"context": first.context}),
        second.model_copy(update={"nonce": first.nonce}),
        second.model_copy(update={"response": first.response}),
        second.model_copy(update={"sealed": first.sealed}),
    ):
        with pytest.raises(ValueError):
            p.advance((first, invalid), expected=p.key, at=NOW)
    with pytest.raises(ValueError):
        p.advance((second,), expected=p.key, at=NOW)
    with pytest.raises(ValueError):
        p.advance((first,), expected=p.key, at=NOW, nonce=first.nonce)
    with pytest.raises(ValueError):
        p.advance((first,), expected=p.key, at=NOW + timedelta(hours=3))
    for corrupt in (
        replace(case, material=case.material + b" "),
        replace(case, criteria=case.criteria[::-1]),
        replace(case, inputs=independent()),
    ):
        with pytest.raises(ValueError):
            replace(p, cases=(corrupt,)).advance((first,), expected=p.key, at=NOW)
    with pytest.raises(ValueError):
        other.record(
            case.plan,
            _reply(other.packet),
            context=digest("x"),
            accounting=digest("y"),
            expected=ask.key,
        )

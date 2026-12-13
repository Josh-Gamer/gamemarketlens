"""Real control workflow and runtime candidate on identical synthetic pins."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_experiment_reading import SavedPair
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_protocol import (
    SLOTS,
    Closure,
    Receipt,
    Run,
    skip_input,
)
from game_market_intel.research_reports.quality_pair.experiment_stream import (
    Observation,
    Stream,
)

if TYPE_CHECKING:
    from test_experiment_protocol import NOW, start
    from test_experiment_stream import independent, respond
else:
    from tests.unit.test_experiment_protocol import NOW, start
    from tests.unit.test_experiment_stream import independent, respond


def fixture(mode: str = "clean") -> SavedPair:
    inputs = independent()
    spec = inputs.spec
    template, lease = start(spec.sample)
    grant = template.grant.model_copy(update={"spec_sha256": spec.root})
    run = Run(spec=spec, grant=grant, history=())
    stream = Stream(inputs)
    for slot in SLOTS:
        req = stream.request()
        assert (req is not None) == run.required()
        stamp = NOW + timedelta(seconds=slot.ordinal)
        pin = req.pin if req else skip_input(run.head, slot)
        op = run.next_operation(lease, stamp, pin)
        if req:
            observed = Observation(
                ordinal=slot.ordinal, pin=pin, body=respond(stream, req, mode)
            )
            result = stream.accept(observed)
            proof = digest(observed.model_dump(mode="json"))
        else:
            stream.skip()
            result = None
            proof = None
        row = Receipt(
            operation=op,
            worker=lease.worker,
            fence=lease.fence,
            at=stamp,
            day=stamp.date(),
            state="settled",
            held=0,
            actual=1234 if req else 0,
            observation_sha256=proof,
            output_sha256=result.output_sha256 if result else digest([pin, "no-call"]),
            decision=result.decision if result else "skipped",
        )
        run = Run(spec=spec, grant=grant, history=(*run.history, row))
    result_pair = stream.seal(run).result
    closed = grant.model_copy(update={"closed": NOW + timedelta(minutes=1)})
    run = Run(spec=spec, grant=closed, history=run.history)
    visible = result_pair.delivery.first_visible
    assert visible
    closure = Closure(
        status="completed" if visible.state == "complete" else "partial",
        head=run.head,
        readings=result_pair.editions,
    )
    return SavedPair(inputs.canonical, inputs.baseline, result_pair, run, closure)


def test_two_arm_readback() -> None:
    first = fixture()
    revised = fixture("shared")
    assert first.run.spec.upstream == revised.run.spec.upstream
    assert first.run.spec.baseline == revised.run.spec.baseline
    assert first.result.audit and not first.result.audit.revised
    assert revised.result.audit and revised.result.audit.revised
    assert first.result.editions[:3] == revised.result.editions[:3]
    assert first.result.editions[3:] != revised.result.editions[3:]
    for pair in (first, revised):
        assert len(pair.closure.readings) == 6
        for row in pair.closure.readings:
            cmd = ReadingCommand(view="reading", arm=row.arm, language=row.language)
            reader = pair.reading(pair.run.grant.owner, cmd)
            assert digest(reader.model_dump(mode="json")) == row.digest
            assert reader.evidence
            with pytest.raises(ValueError):
                replace(pair, baseline=pair.baseline[::-1]).reading(
                    pair.run.grant.owner, cmd
                )

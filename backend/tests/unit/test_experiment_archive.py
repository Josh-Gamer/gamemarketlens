"""Seven simulated retrievals. No client, credential or network."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import CostStage, ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.core import MODEL, Packet, encoded
from game_market_intel.research_reports.quality_pair.experiment_freeze import Custody
from game_market_intel.research_reports.quality_pair.material import material
from game_market_intel.research_reports.quality_pair.workflow import process
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.experiment_archive import (
    Archive,
    History,
    Settled,
    verify_archive,
)

if TYPE_CHECKING:
    from test_experiment_assessment import freeze
    from test_experiment_input import replies
    from test_experiment_protocol import NOW
    from test_experiment_stream import control, independent
else:
    from tests.unit.test_experiment_assessment import freeze
    from tests.unit.test_experiment_input import replies
    from tests.unit.test_experiment_protocol import NOW
    from tests.unit.test_experiment_stream import control, independent


type Sample = tuple[Archive, Custody, tuple[Packet, ...], tuple[Row, ...]]


def archived(*, malformed: bool = False) -> Sample:
    _, custody = freeze(independent(), uuid4(), NOW)
    fixed = material()
    flow = process(fixed.seed, fixed.captured, fixed.now, fixed.protocol)
    ask = next(flow)
    rows = []
    bodies = []
    packets = []
    pins = []
    sources = ("research", "research", "strategy", "strategy", "en", "zh-CN", "zh-TW")
    ids = {name: uuid4() for name in sources}
    stages: tuple[CostStage, ...] = (
        "extraction",
        "synthesis",
        "extraction",
        "synthesis",
        "translation",
        "translation",
        "translation",
    )
    for i, a in enumerate((*replies(), *control())):
        packets.append(ask.packet)
        stage = stages[i]
        source = sources[i]
        params = calibrated_cost_policy().model_dump()
        params.update(request_bytes=4194304)
        params[stage + "_output"] = ask.packet.wire["max_output_tokens"]
        policy = ResearchCostPolicy.model_validate(params)
        binding = ModelRequestBinding(
            operation_id=ids[source],
            stage=stage,
            model=MODEL,
            request_sha256=a.request_hash,
        )
        text = encoded(a.value)
        if malformed and i == 6:
            text = '{"private-marker":1,"private-marker":2}'
        body: Row = dict(
            model=MODEL,
            service_tier="default",
            status="completed",
            id=a.response_id,
            metadata=dict(
                gml_operation_id=str(binding.operation_id),
                gml_request_sha256=a.request_hash,
                gml_stage=stage,
            ),
            usage=dict(
                input_tokens=100,
                output_tokens=10,
                total_tokens=110,
                input_tokens_details=dict(cache_write_tokens=0, cached_tokens=0),
                output_tokens_details=dict(reasoning_tokens=0),
            ),
            output=[
                dict(
                    type="message",
                    status="completed",
                    content=[dict(type="output_text", text=text)],
                )
            ],
        )
        remote = bound_observation(binding, body)
        assert remote and policy.usage_cost(stage, body) == 15000
        bodies.append(body)
        rows.append(
            Settled.model_validate(
                dict(source=source, remote=remote, policy=policy, nano=15000)
            )
        )
        pins.append(
            digest([i + 1, a.request_hash, a.response_id, fingerprint(a.value)])
        )
        ask = flow.send(a)
    flow.close()
    assert tuple(pins[:3]) == custody.upstream
    custody = custody.model_copy(update={"control_receipts": tuple(pins[3:])})
    archive = Archive(
        owner=custody.owner,
        original=custody.original,
        report_id=custody.report_id,
        commit=custody.control_commit,
        configuration=custody.control_config,
        rows=tuple(rows),
    )
    return archive, custody, tuple(packets), tuple(bodies)


def test_exact_upstream_and_control_receipts() -> None:
    a, c, asks, replies = archived()

    def verify(
        rows: Archive = a,
        custody: Custody = c,
        packets: tuple[Packet, ...] = asks,
        bodies: tuple[Row, ...] = replies,
    ) -> History:
        return verify_archive(
            rows,
            custody,
            packets,
            bodies,
            expected_archive=a.key,
            expected_custody=c.key,
        )

    assert verify() == History(45000, 60000)
    assert "resp_" not in repr(a)
    for i in range(7):
        changed = dict(replies[i], extra="unrecorded")
        with pytest.raises(ValueError, match="not verified"):
            verify(bodies=(*replies[:i], changed, *replies[i + 1 :]))
    with pytest.raises(ValueError):
        verify(packets=asks[::-1])
    with pytest.raises(ValueError):
        verify(bodies=replies[:6])
    with pytest.raises(ValueError):
        verify(custody=c.model_copy(update={"owner": uuid4()}))
    with pytest.raises(ValueError):
        verify(rows=a.model_copy(update={"commit": "e" * 40}))


def test_two_valid_pins_still_need_the_same_run_and_settlements() -> None:
    a, c, asks, replies = archived()
    changed = a.rows[0].model_copy(update={"nano": 0})
    duplicate = a.rows[4].model_copy(update={"source": "zh-CN"})
    for patch in (
        {"owner": uuid4()},
        {"commit": "e" * 40},
        {"configuration": digest("different")},
        {"rows": (changed, *a.rows[1:])},
        {"rows": (*a.rows[:5], duplicate, a.rows[6])},
        {"rows": (*a.rows[:5], a.rows[6], a.rows[5])},
    ):
        other = a.model_copy(update=patch)
        with pytest.raises(ValueError):
            verify_archive(
                other,
                c,
                asks,
                replies,
                expected_archive=other.key,
                expected_custody=c.key,
            )
    for field in ("upstream", "control_receipts"):
        other_c = c.model_copy(update={field: tuple(reversed(getattr(c, field)))})
        with pytest.raises(ValueError):
            verify_archive(
                a,
                other_c,
                asks,
                replies,
                expected_archive=a.key,
                expected_custody=other_c.key,
            )


def test_malformed_original_is_not_disclosed_or_credited() -> None:
    a, c, asks, replies = archived(malformed=True)
    with pytest.raises(ValueError, match="not verified") as failed:
        verify_archive(
            a, c, asks, replies, expected_archive=a.key, expected_custody=c.key
        )
    assert "private-marker" not in str(failed.value)
    assert failed.value.__context__ is None

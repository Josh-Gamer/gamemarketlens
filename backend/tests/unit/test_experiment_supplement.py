"""Use offline product collectors. No comparison synthesis, external API or key."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.research_reports.quality_pair.experiment_fresh import (
    Collection,
    shared,
)
from game_market_intel.services import experiment_native as native
from game_market_intel.services import experiment_supplement as direct
from game_market_intel.services.experiment_capabilities import Plan
from game_market_intel.services.experiment_native_capacity import Report

if TYPE_CHECKING:
    import test_joint_game_evidence as base
    from test_experiment_native import drive
    from test_experiment_native_capacity import proposal, report
    from test_joint_neutral_identity import JointFixtures
    from test_native_collection import collect, price_and_grants, scenario
else:
    from tests.unit import test_joint_game_evidence as base
    from tests.unit.test_experiment_native import drive
    from tests.unit.test_experiment_native_capacity import proposal, report
    from tests.unit.test_joint_neutral_identity import JointFixtures
    from tests.unit.test_native_collection import collect, price_and_grants, scenario


@pytest.fixture
def material() -> tuple[Collection, Report, Plan]:
    return acquire()


@pytest.mark.parametrize("broken", (True, False))
def test_every_language_pair_must_parse_even_after_five_successful_responses(
    monkeypatch: pytest.MonkeyPatch, broken: bool
) -> None:
    original = JointFixtures.transport
    hits = []

    def transport(self: JointFixtures, stream: Stream) -> httpx.MockTransport:
        prior = original(self, stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            received = await prior.handle_async_request(request)
            assert received.status_code == 200
            if stream == "steam_reviews":
                query = json.loads(request.url.params["input_json"])
                if query["languages"] == ["english"] and query["review_type"] == 2:
                    hits.append("english_negative")
                    return httpx.Response(200, json={"reviews": None if broken else []})
            return received

        return httpx.MockTransport(wire)

    monkeypatch.setattr(JointFixtures, "transport", transport)
    if broken:
        with pytest.raises(PermissionError, match="Incomplete review accounting"):
            acquire()
    else:
        ref, reading, plan = acquire()
        direct.verify(ref, reading, plan, group=1, at=reading.checked, synthetic=True)
        assert not any(
            f.language == "english" and f.polarity == "negative" for f in ref.eligible
        )
    assert hits == ["english_negative"]


def acquire() -> tuple[Collection, Report, Plan]:
    plan = scenario()
    order, _ = proposal()
    first = order.lanes[0].model_copy(update={"plan": plan.key})
    order = order.model_copy(update={"lanes": (first, order.lanes[1])})
    reading = report(order, plan, 0)
    (app,) = reading.selected(plan, reading.checked)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(base, "NOW", reading.checked)
        data = collect(
            plan,
            archive=app,
            source_only=True,
            ref_title=reading.directory.entries[0].name,
        )
    assert isinstance(data, Collection)
    before, after = data.resolve(
        expected=data.key, deadline=plan.closes, synthetic=True
    )
    supplementary = direct.capture(
        reading,
        plan,
        group=1,
        descriptor=data.descriptor,
        run=data.run,
        manifest=base.MANIFEST,
        store_grant=base.GRANT,
        reviews_grant=base.GRANT,
        store=before,
        reviews=after,
        generated=reading.checked,
        at=reading.checked,
        synthetic=True,
    )
    assert all(s.official_site_record is None for s in supplementary.sources)
    return supplementary, reading, plan


def test_reference_is_an_actual_steam_collection_without_extra_generation(
    material: tuple[Collection, Report, Plan],
) -> None:
    reference, reading, plan = material
    direct.verify(reference, reading, plan, group=1, at=reading.checked, synthetic=True)
    assert [
        (o.stream, o.observed_response_count) for o in reference.outcomes if o.requested
    ] == [("steam_store", 1), ("steam_reviews", 4)]
    data = collect(plan)
    assert isinstance(data, Collection)
    prices, grants = price_and_grants(data)
    original, root = drive(
        data.root(expected=data.key, deadline=plan.closes, synthetic=True), range(1, 3)
    )
    bundle = native.comparison_bundle(
        original,
        native.selections((reference,)),
        prices,
        grants,
        at=reading.checked,
        deadline=plan.closes,
        cited=True,
    )
    proof = native.ComparisonCustody(
        version="paired-strategy-v1",
        collection=data.key,
        proof=reading.receipt,
        at=reading.checked,
        captured=bundle,
        grants=grants,
        reports=(reference,),
    )
    restored = native.ComparisonCustody.model_validate_json(proof.model_dump_json())
    assert proof == restored
    restored.verify_acquisitions(reading, plan, synthetic=True)
    with pytest.raises(JointStop):
        restored.verify_acquisitions(reading, plan)
    assert bundle.base.scope.subjects[1].original_sha256 == reference.key
    assert {
        r.original_fact_id for r in bundle.base.evidence if r.subject_id == "subject-1"
    } == {k for s in reference.sources for k in s.fact_order}
    (_, common), _ = drive(
        shared(
            data,
            restored,
            (root[0], root[1]),
            expected_collection=data.key,
            expected_strategy=proof.key,
            deadline=plan.closes,
            synthetic=True,
        ),
        range(3, 4),
        subjects=2,
    )
    assert tuple(root) == common[:2]


@pytest.mark.parametrize("slot", range(1, 6))
def test_no_stale_receipt_for_any_stratum(
    material: tuple[Collection, Report, Plan], slot: int
) -> None:
    reference, reading, plan = material
    for change in (
        {"permit": uuid4()},
        {"received": None},
        {"issued": reading.checked - timedelta(minutes=1)},
        {"scope": "e" * 64},
        {"observed": None},
        {"cost_nano": 1},
        {"status": 429},
    ):
        rows = list(reading.trace.receipts)
        rows[slot] = rows[slot].model_copy(update=change)
        trace = reading.trace.model_copy(update={"receipts": tuple(rows)})
        with pytest.raises((ValueError, PermissionError)):
            direct.verify(
                reference,
                replace(reading, trace=trace, receipt=trace.key),
                plan,
                group=1,
                at=reading.checked,
                synthetic=True,
            )


def test_original_target_is_never_a_substitute_for_an_authorized_reference(
    material: tuple[Collection, Report, Plan],
) -> None:
    reference, reading, plan = material
    for change in (
        {"run": plan.run},
        {"owner": UUID(int=101)},
        {"sample": uuid4()},
        {"study": uuid4()},
        {"evidence": "0" * 64},
        {"generated": reading.checked - timedelta(seconds=2)},
    ):
        with pytest.raises((ValueError, PermissionError)):
            direct.verify(
                reference.model_copy(update=change),
                reading,
                plan,
                group=1,
                at=reading.checked,
                synthetic=True,
            )
    for group in (0, 2):
        with pytest.raises(PermissionError):
            direct.verify(
                reference,
                reading,
                plan,
                group=group,
                at=reading.checked,
                synthetic=True,
            )

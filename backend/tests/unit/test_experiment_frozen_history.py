"""Synthetic SC159 wire, SC160 control and SC161 active history authority."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
import test_experiment_frozen_prefix as prefix
from test_experiment_native import drive
from test_experiment_progress import Storage
from test_experiment_supplement import acquire
from test_experiment_third_review import Review
from test_native_collection import collect, price_and_grants

from game_market_intel.research_reports.competition_bundle import history_evidence
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair.claim_graph import Link, Relation
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_match import (
    match_frozen,
    original_inputs,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_input import (
    Prepared,
    strategy_request,
)
from game_market_intel.research_reports.quality_pair.experiment_inventory import (
    questions,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Rubric,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services import experiment_native as native
from game_market_intel.services.experiment_fresh_plan import HistoryRights

pair = prefix.pair
candidates = prefix.candidates
case = prefix.case
probe = prefix.probe
review = prefix.review
frozen = prefix.frozen
TICK = timedelta(seconds=1)


@dataclass(frozen=True)
class History:
    data: fresh.Collection
    old: native.ComparisonCustody
    live: native.ComparisonCustody
    pin: FrozenTransfer
    common: tuple[Answer, Answer, Answer]
    deadline: datetime

    def replay(self, custody: fresh.StrategyCustody, deadline: datetime) -> Prepared:
        one, two, three = self.common
        flow = fresh.shared(
            self.data,
            custody,
            (one, two),
            expected_collection=self.data.key,
            expected_strategy=custody.key,
            deadline=deadline,
            synthetic=True,
        )
        prepared, answers = fresh._resume(flow, 3, (three,))
        assert answers == self.common
        return prepared


@pytest.fixture(scope="module")
def history(frozen: FrozenTransfer) -> History:
    # The same native synthetic path as the settled third-request regression.
    reference, reading, plan = acquire()
    data = collect(plan)
    assert isinstance(data, fresh.Collection)
    prices, grants = price_and_grants(data)
    checked = reading.checked
    paid_end = plan.closes + TICK
    old_end = paid_end + timedelta(minutes=2)
    deadline = old_end + timedelta(minutes=2)
    original, roots = drive(
        data.root(expected=data.key, deadline=plan.closes, synthetic=True), range(1, 3)
    )

    def capture(end: datetime, until: datetime) -> native.ComparisonCustody:
        use = prices.use.model_copy(update={"expires_at": end})
        snapshot = native.retained_history(prices, use, checked, until, True)
        bundle = native.comparison_bundle(
            original,
            native.selections((reference,)),
            snapshot,
            grants,
            at=checked,
            deadline=until,
            cited=False,
        )
        return native.ComparisonCustody(
            version="paired-strategy-v1",
            collection=data.key,
            proof=reading.receipt,
            at=checked,
            captured=bundle,
            grants=grants,
            reports=(reference,),
            target_kind="fresh",
            paid_history_expiry=None if end == paid_end else paid_end,
        )

    paid = capture(paid_end, plan.closes)
    (_, common), _ = drive(
        fresh.shared(
            data,
            paid,
            (roots[0], roots[1]),
            expected_collection=data.key,
            expected_strategy=paid.key,
            deadline=plan.closes,
            synthetic=True,
        ),
        range(3, 4),
        subjects=2,
    )
    old = capture(old_end, old_end - TICK)
    live = capture(prices.use.expires_at, deadline)
    pin = FrozenTransfer.model_validate(
        dict(
            frozen.model_dump(),
            study=data.study,
            sample=data.sample,
            collection=data.key,
            strategy=old.key,
            history_expiry=old_end,
            completed=old_end - 3 * TICK,
            withdrawn=old_end - 2 * TICK,
        )
    )
    return History(data, old, live, pin, common, deadline)


def test_live_grant_preserves_both_historical_inputs(history: History) -> None:
    h = history
    expected = h.replay(h.old, h.pin.history_expiry - TICK)
    live = h.live.captured
    view = h.live.frozen_input(h.pin)
    assert view.captured == expected.bundle != live
    assert view.request().fingerprint == h.common[2].request_hash
    assert view.request() != strategy_request(expected.bundle, expected.now)
    assert history_evidence(live.histories[0]) != history_evidence(
        expected.bundle.histories[0]
    )
    assert h.replay(view, h.deadline) == expected
    assert h.live.captured == live
    assert live.histories[0].snapshot.use.expires_at > h.deadline
    with pytest.raises(ValueError, match="price history rights"):
        h.replay(h.old.frozen_input(h.pin), h.deadline)


def test_historical_view_cannot_expand_or_replace_authority(history: History) -> None:
    h = history
    price = h.live.captured.histories[0].snapshot
    grant = price.use
    assert h.live.paid_history_expiry
    for bad in (h.live.paid_history_expiry - TICK, grant.expires_at + TICK):
        with pytest.raises(ValueError, match="historical"):
            h.live.frozen_input(h.pin.model_copy(update={"history_expiry": bad}))
    old = h.old.captured.histories[0].snapshot
    rights = HistoryRights.model_validate(
        grant.model_dump(exclude={"version", "request_sha256"})
    )
    now = h.pin.history_expiry + TICK
    use = rights.resolve(old.request, now, h.deadline)
    assert native.retained_history(old, use, now, h.deadline, True) == price
    denied: tuple[dict[str, object], ...] = (
        {"request_sha256": digest("different price subject")},
        {"expires_at": h.deadline},
        {"retention_until": h.deadline},
        {"model_metrics": False},
        {"display": False},
        {"export": False},
        {"synthetic": False},
    )
    for change in denied:
        with pytest.raises(ValueError, match="history"):
            native.retained_history(
                old, use.model_copy(update=change), now, h.deadline, True
            )
    with pytest.raises(PermissionError, match="Changed history"):
        native.retained_history(
            old,
            use.model_copy(update={"authorization_reference": "another grant"}),
            now,
            h.deadline,
            True,
        )


def test_control_projection_and_readback(review: Review, history: History) -> None:
    h = history
    material = h.replay(h.old, h.pin.history_expiry - TICK)
    roles: dict[str, Relation] = {
        "observation": "observation",
        "quotation": "testimony",
        "analysis_judgement": "experience_contrast",
    }
    links = tuple(
        Link(unit_id=u["unit_id"], relation=roles[u["classification"]], depends_on=())
        for u in material.packet["units"]
    )
    graph = material.compile(links)
    units, criteria = questions(graph, material)
    prior = fresh.BeforeArms(
        version="before-arms-v1",
        batch=digest("first comparison order"),
        collection=h.pin.collection,
        strategy=h.pin.strategy,
        common=fresh.common_key(material, links),
        at=h.pin.completed - TICK,
        deadline=h.pin.history_expiry - TICK,
        evidence=tuple(
            EvidenceUse(
                key=f.evidence,
                record=f.record_sha256,
                license_sha256=digest(["approved", f.evidence]),
                control=frozenset({"review", "display", "export", "retain"}),
                candidate=frozenset({"review", "display", "export", "retain"}),
                valid_until=h.deadline + TICK,
                revoked=False,
            )
            for f in graph.facts
        ),
        inventory=units,
    )
    original, answers = drive(
        fresh.control(
            h.data,
            h.old,
            links,
            h.common,
            expected_collection=h.data.key,
            expected_strategy=h.old.key,
            deadline=prior.deadline,
            prior=prior,
            expected_prior=prior.key,
            expected_batch=prior.batch,
            at=h.pin.completed,
            synthetic=True,
        ),
        range(4, 8),
        subjects=2,
    )
    controls = tuple(
        digest([i, a.request_hash, a.response_id, fingerprint(a.value)])
        for i, a in enumerate(answers, 4)
    )
    raw = original.model_dump_json().encode()
    pin = FrozenTransfer.model_validate(
        dict(h.pin.model_dump(), checksum=sha256(raw).hexdigest(), controls=controls)
    )
    # Align the synthetic journal's clocks with the native fixture. The
    # separate registration/ledger tests own admission and settlement.
    template = review[0]
    link, third = template.continuation, template.third
    assert link and link.lookup_retry and third
    order = template.order.model_copy(
        update=dict(
            owner=h.data.owner, opens=pin.history_expiry + TICK, closes=h.deadline
        )
    ).validate_caps()
    paid = third.model_copy(
        update=dict(checked=h.old.at, approved=h.old.at, completed=h.old.at + TICK)
    )
    retry = link.lookup_retry.model_copy(update={"third": paid})
    reg = template.model_copy(
        update=dict(
            frozen=pin,
            order=order,
            scope=order.key,
            continuation=link.model_copy(update={"lookup_retry": retry}),
        )
    )
    store = Storage(order, 2, digest("new comparison"), registration=reg)
    store.append("collection", 0, paid.root.encode(), paid.root)
    store.append("strategy", 2, paid.strategy_proof.encode(), paid.strategy_proof)
    rubric = Rubric(
        prior=prior.model_copy(
            update=dict(batch=order.key, at=store.now, deadline=order.closes)
        ),
        links=links,
        criteria=criteria,
        inherited=digest(material.pins),
        excluded_inventory=digest(material.excluded),
    )
    store.append("inventory", 3, rubric.pack(), rubric.key)
    journal = store.recover()
    prepared = h.replay(h.live.frozen_input(pin), order.closes)
    matched = match_frozen(reg, journal, rubric, original, prepared=prepared)
    assert matched.inputs.spec.study == order.rules.study != pin.study
    assert matched.inputs.spec.sample == reg.targets[1].sample != pin.sample
    assert matched.inputs.baseline == original.baseline
    assert matched.receipt.control_receipts == controls
    assert matched.inputs.strategy == original.strategy
    rejected: tuple[tuple[dict[str, object], str], ...] = (
        ({"history_expiry": pin.history_expiry + TICK}, "price authority"),
        ({"strategy": h.live.key}, "strategy or approval"),
        ({"controls": controls[::-1]}, "historical control receipts"),
        ({"sample": uuid4()}, "historical input"),
    )
    for change, reason in rejected:
        bad = reg.model_copy(update={"frozen": pin.model_copy(update=change)})
        with pytest.raises(ValueError, match=reason):
            match_frozen(bad, journal, rubric, original, prepared=prepared)
    checkpoint = matched.checkpoint(journal.head)
    store.append("inputs", 7, checkpoint.payload, checkpoint.proof)
    ready = store.recover()
    assert original_inputs(reg, ready).model_dump_json().encode() == raw
    assert ready.position == 7 and not ready.steps and not store.spent
    wrong = reg.targets[1].model_copy(update={"sample": uuid4()})
    changed = reg.model_copy(update={"targets": (reg.targets[0], wrong)})
    with pytest.raises(ValueError, match="projected comparison"):
        original_inputs(changed, ready)

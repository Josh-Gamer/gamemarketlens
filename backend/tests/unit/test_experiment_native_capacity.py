"""Data-only source allocation, directory review and zero-price wire receipts."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_recovery import (
    Contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services.experiment_capabilities import Plan

if TYPE_CHECKING:
    from test_experiment_capabilities import START, declare
    from test_experiment_directory import NOW, sample
    from test_native_collection import collect, scenario
else:
    from tests.unit.test_experiment_capabilities import START, declare
    from tests.unit.test_experiment_directory import NOW, sample
    from tests.unit.test_native_collection import collect, scenario

PRIOR = frozenset(UUID(int=n) for n in range(1, 39))
LEDGER = digest("closed predecessors with unresolved authorization charged")
type States = tuple[cap.Snapshot, ...]


def contacts(groups: int, business: int, verification: int) -> Contacts:
    return Contacts(
        groups=groups,
        business=business,
        verification=verification,
        total=groups * 3 + business + verification,
    )


def proposal(*, mapped: bool = False) -> tuple[cap.Allocation, States]:
    first = sample()[0]
    other = declare(
        "steam-originals-v1",
        title="Archive Harbor",
        steam=24680,
        sample=UUID(int=300),
        run=UUID(int=301),
    ).model_copy(update={"batch": first.batch})
    states = (
        cap.Snapshot(
            first,
            contacts(7, 20, 3),
            digest("verified prefix"),
            None,
            PRIOR,
            START - timedelta(days=1),
        ),
        cap.Snapshot(
            other,
            contacts(0, 0, 3),
            None,
            digest("native ID") if mapped else None,
            frozenset(),
            START,
        ),
    )
    lanes = tuple(
        cap.Lane(
            plan=s.plan.key,
            prior=s.prior,
            completed=s.completed,
            mapping=s.mapping,
            references=1,
            inventory_key=cap.inventory(s.permits),
            issued=len(s.permits),
            original_cutoff=s.generated if s.completed else None,
            normal_ceiling=n,
        )
        for s, n in zip(states, (26, 14), strict=True)
    )
    return (
        cap.Allocation(
            version="native-source-allocation-v1",
            batch=first.batch,
            previous=contacts(20, 59, 6),
            ledger=LEDGER,
            prior_permits=cap.inventory(PRIOR),
            rationale=digest("fewer live dependencies and two bounded interruptions"),
            lanes=lanes,
            normal=cap.Requests(store=3, reviews=12, itad=5),
            reserve=cap.Requests(store=5, reviews=20, itad=7),
            maximum=contacts(7, 72, 6),
        ),
        states,
    )


def report(order: cap.Allocation, plan: Plan, i: int) -> cap.Report:
    _, template, index, facts = sample()
    lane = order.lanes[i]
    cutoff = template.cutoff if lane.completed else START
    rules = template.model_copy(update={"plan": plan.key, "cutoff": cutoff})
    selected = facts.assessments[i].model_copy(update={"as_of": cutoff})
    directory = index.model_copy(
        update={"rules": rules.key, "entries": (index.entries[-1 - i],)}
    )
    review = facts.model_copy(
        update={
            "directory": directory.key,
            "assessments": (selected,),
            "cutoff": cutoff,
        }
    )
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=plan.owner,
        study=plan.study,
        sample=plan.target.sample,
        approval=plan.approval,
        receipts=tuple(
            Attempt(
                call=c,
                permit=UUID(int=1000 * (1 + i) + n),
                scope=cap.binding(
                    order,
                    lane,
                    selected.steam if c.group else plan.target.steam,
                    c,
                    review.key if c.group else None,
                    cutoff=cutoff if c.stage == "history" else None,
                ),
                issued=NOW if c.group or c.stage == "history" else START,
                observed=NOW if c.group or c.stage == "history" else START,
                status=200,
                received=c.maximum,
                complete=True,
                cost_nano=0,
            )
            for n, c in enumerate(lane.calls())
        ),
    )
    return cap.Report(
        rules,
        directory,
        review,
        rules.key,
        rules.key,
        review.key,
        NOW,
        trace,
        trace.key,
    )


def close(
    order: cap.Allocation, live: States, reports: tuple[cap.Report, ...]
) -> cap.Requests:
    return cap.reconcile(
        order,
        live,
        reports,
        approved=order.key,
        ledger=LEDGER,
        at=NOW + timedelta(hours=24),
    )


@pytest.mark.parametrize("mapped", (False, True))
def test_completed_origin_and_native_identifiers_do_not_erase_history(
    mapped: bool,
) -> None:
    order, live = proposal(mapped=mapped)
    quoted = cap.budget(order, live, approved=order.key, ledger=LEDGER)
    assert quoted == contacts(7, 72 - int(mapped), 6)
    first, second = order.lanes
    assert [c.stage for c in first.calls() if not c.group] == ["history"]
    assert [c.stage for c in second.calls() if c.provider == "itad"] == (
        ([] if mapped else ["lookup"]) + ["info", "prices", "history"]
    )
    assert all(c.provider != "igdb" for lane in order.lanes for c in lane.calls())
    reports = tuple(report(order, s.plan, i) for i, s in enumerate(live))
    actual = cap.Requests(store=3, reviews=12, itad=5 - int(mapped))
    assert close(order, live, reports) == actual
    restored = cap.Allocation.model_validate_json(order.model_dump_json())
    assert close(restored, live, reports) == actual
    for lane, result in zip(order.lanes, reports, strict=True):
        groups = (1, 1, 4) if lane.completed else (1, 4, 2 if mapped else 3, 1, 1, 4)
        rows = result.trace.receipts
        offset = 0
        for width in groups:
            members = rows[offset : offset + width]
            assert len({r.scope for r in members}) == 1
            assert len({r.permit for r in members}) == width
            offset += width
        assert len({r.scope for r in rows}) == len(groups)
        assert offset == len(rows)


def test_screening_cannot_silently_shorten_a_sealed_route() -> None:
    order, live = proposal()
    first, second = order.lanes
    expanded = first.model_copy(update={"references": 2, "normal_ceiling": 31})
    order = order.model_copy(
        update={
            "lanes": (expanded, second),
            "normal": cap.Requests(store=4, reviews=16, itad=5),
            "maximum": contacts(7, 77, 6),
        }
    )
    one = report(order, live[0].plan, 0)
    trace = one.trace.model_copy(update={"receipts": one.trace.receipts[:-5]})
    shortened = replace(one, trace=trace, receipt=trace.key)
    with pytest.raises(PermissionError, match="Wrong subject"):
        close(order, live, (shortened, report(order, live[1].plan, 1)))


@pytest.mark.parametrize(
    "field,value",
    (
        ("previous", contacts(6, 20, 6)),
        ("maximum", contacts(7, 71, 6)),
        ("maximum", contacts(7, 72, 5)),
        ("maximum", contacts(6, 80, 6)),
        ("normal", cap.Requests(store=2, reviews=13, itad=5)),
        ("normal", cap.Requests(store=4, reviews=11, itad=5)),
        ("normal", cap.Requests(store=4, reviews=12, itad=4)),
        ("reserve", cap.Requests(store=0, reviews=20, itad=7)),
        ("reserve", cap.Requests(store=5, reviews=3, itad=7)),
        ("reserve", cap.Requests(store=5, reviews=20, itad=0)),
    ),
)
def test_totals_cannot_mask_shortfalls(field: str, value: object) -> None:
    order, live = proposal()
    changed = order.model_copy(update={field: value})
    with pytest.raises(ValueError):
        cap.budget(changed, live, approved=changed.key, ledger=LEDGER)


def test_readback_must_use_real_prior_permit_keys() -> None:
    from_wire = cast(frozenset[UUID], frozenset(str(item) for item in PRIOR))
    with pytest.raises(ValueError):
        cap.inventory(from_wire)


@pytest.mark.parametrize(
    "prior,count",
    (
        (contacts(0, 7, 3), 7),
        (contacts(7, 7, 3), 25),
        (contacts(3, 11, 3), 16),
        (contacts(3, 11, 3), 18),
    ),
)
def test_prior_covers_paid_root(prior: Contacts, count: int) -> None:
    order, live = proposal()
    permits = frozenset(UUID(int=n + 1) for n in range(count))
    pin = cap.inventory(permits)
    lane = order.lanes[0].model_copy(
        update={"prior": prior, "inventory_key": pin, "issued": count}
    )
    bad = order.model_copy(
        update={
            "lanes": (lane, order.lanes[1]),
            "prior_permits": pin,
            "maximum": contacts(prior.groups, 72, 6),
        }
    )
    first = replace(live[0], prior=prior, permits=permits)
    with pytest.raises(ValueError, match="Missing completed root"):
        cap.budget(bad, (first, live[1]), approved=bad.key, ledger=LEDGER)


def test_each_lane_pins_its_own_prior_usage() -> None:
    order, (first, second) = proposal()
    more = frozenset({UUID(int=311)})
    second = replace(second, permits=more, prior=contacts(0, 1, 3))
    updated = order.lanes[1].model_copy(
        update={
            "prior": second.prior,
            "inventory_key": cap.inventory(more),
            "issued": 1,
            "normal_ceiling": 15,
        }
    )
    combined = order.model_copy(
        update={
            "lanes": (order.lanes[0], updated),
            "prior_permits": cap.inventory(PRIOR | more),
            "maximum": contacts(7, 73, 6),
        }
    )
    assert cap.budget(
        combined, (first, second), approved=combined.key, ledger=LEDGER
    ) == contacts(7, 73, 6)
    swapped = frozenset({UUID(int=1)})
    with pytest.raises(ValueError, match="historical permit"):
        cap.budget(
            combined,
            (
                replace(first, permits=(PRIOR - swapped) | more),
                replace(second, permits=swapped),
            ),
            approved=combined.key,
            ledger=LEDGER,
        )


def test_history_inventory_cannot_disappear() -> None:
    order, live = proposal()
    bad = order.model_copy(update={"prior_permits": cap.inventory(frozenset())})
    with pytest.raises((PermissionError, ValueError)):
        cap.budget(bad, live, approved=bad.key, ledger=LEDGER)


def test_reapproval_cannot_move_a_historical_price_request() -> None:
    order, live = proposal()
    first, second = (report(order, s.plan, i) for i, s in enumerate(live))
    cutoff = first.rules.cutoff - timedelta(days=1)
    rules = first.rules.model_copy(update={"cutoff": cutoff})
    index = first.directory.model_copy(update={"rules": rules.key})
    fact = first.review.assessments[0].model_copy(update={"as_of": cutoff})
    review = first.review.model_copy(
        update={"directory": index.key, "cutoff": cutoff, "assessments": (fact,)}
    )
    # Keep the old history permit. Even the new reference scopes agree.
    old, *references = first.trace.receipts
    renewed = tuple(
        r.model_copy(
            update={
                "scope": cap.binding(
                    order, order.lanes[0], fact.steam, r.call, review.key
                )
            }
        )
        for r in references
    )
    trace = first.trace.model_copy(update={"receipts": (old, *renewed)})
    moved = replace(
        first,
        rules=rules,
        approved_method=rules.key,
        current_method=rules.key,
        directory=index,
        review=review,
        reviewed=review.key,
        trace=trace,
        receipt=trace.key,
    )
    with pytest.raises(PermissionError):
        close(order, live, (moved, second))
    with pytest.raises(ValueError, match="Missing completed root"):
        close(order, (replace(live[0], generated=cutoff), live[1]), (moved, second))
    assert old.scope != cap.binding(
        order, order.lanes[0], live[0].plan.target.steam, old.call, None, cutoff=cutoff
    )


def test_frozen_mapping_matches_the_existing_isolated_collectors() -> None:
    plan = scenario()
    data = collect(plan)
    assert isinstance(data, Collection)
    observed = {
        source.stream: source.observed_response_count
        for source in data.outcomes
        if source.requested
    }
    order, _ = proposal(mapped=True)
    lane = order.lanes[1].model_copy(update={"plan": plan.key})
    roots = tuple(c for c in lane.calls() if not c.group and c.stage != "history")
    assert cap.amounts(roots) == cap.Requests(
        store=observed["steam_store"],
        reviews=observed["steam_reviews"],
        itad=observed["itad"],
    )
    assert observed == {"steam_store": 1, "steam_reviews": 4, "itad": 2}


@pytest.mark.parametrize("fault", ("run", "owner", "batch", "term"))
def test_matching_pins_cannot_override_scope_or_terms(fault: str) -> None:
    order, (first, second) = proposal()
    plan = second.plan
    if fault == "owner":
        plan = declare(
            "steam-originals-v1",
            owner=UUID(int=129),
            steam=plan.target.steam,
            sample=plan.target.sample,
            run=plan.run,
        ).model_copy(update={"batch": first.plan.batch})
    elif fault == "term":
        source, *tail = plan.sources
        expired = source.model_copy(update={"expires": NOW})
        plan = plan.model_copy(update={"sources": (expired, *tail)})
    else:
        value = first.plan.run if fault == "run" else digest("other batch")
        plan = plan.model_copy(update={fault: value})
    plan.check(plan.key)
    last = order.lanes[1].model_copy(update={"plan": plan.key})
    changed = order.model_copy(update={"lanes": (order.lanes[0], last)})
    live = first, replace(second, plan=plan)
    reports = tuple(report(changed, s.plan, i) for i, s in enumerate(live))
    with pytest.raises((PermissionError, ValueError)):
        close(changed, live, reports)


def test_handover_keeps_prior_usage_bound_to_the_original() -> None:
    order, live = proposal()
    a, b = live
    for states in (
        (a,),
        (b, a),
        (replace(a, prior=contacts(0, 0, 0)), b),
        (replace(a, completed=None), b),
        (a, replace(b, mapping=digest("unreviewed"))),
        (a, replace(b, plan=declare("joint-profile-v1"))),
    ):
        with pytest.raises((ValueError, PermissionError)):
            cap.budget(order, states, approved=order.key, ledger=LEDGER)
    first, second = order.lanes
    old = first.model_copy(update={"normal_ceiling": 24})
    before = order.model_copy(update={"lanes": (old, second)})
    with pytest.raises(ValueError):
        cap.budget(before, live, approved=before.key, ledger=LEDGER)
    with pytest.raises(PermissionError):
        cap.budget(order, live, approved=before.key, ledger=LEDGER)
    with pytest.raises(PermissionError):
        cap.budget(order, live, approved=order.key, ledger=digest("replaced"))


@pytest.mark.parametrize(
    "fault",
    (
        "prior",
        "other",
        "duplicate",
        "unknown",
        "charged",
        "incomplete",
        "error",
        "excess",
        "rebound",
        "early",
        "late_root",
        "missing",
        "revoked",
    ),
)
def test_closed_inventory_cannot_claim_a_failed_or_replayed_send(fault: str) -> None:
    order, live = proposal()
    first, second = (report(order, s.plan, i) for i, s in enumerate(live))
    rows = second.trace.receipts
    row = rows[-1]
    changes: dict[str, dict[str, object]] = {
        "prior": {"permit": UUID(int=1)},
        "other": {"permit": first.trace.receipts[0].permit},
        "duplicate": {"permit": rows[0].permit},
        "unknown": {"observed": None},
        "charged": {"cost_nano": 1},
        "incomplete": {"complete": False},
        "error": {"status": 429},
        "excess": {"received": row.call.maximum + 1},
        "rebound": {"scope": first.trace.receipts[-1].scope},
        "early": {"issued": START},
    }
    if fault == "late_root":
        late = rows[0].model_copy(update={"observed": NOW})
        trace = second.trace.model_copy(update={"receipts": (late, *rows[1:])})
        second = replace(second, trace=trace, receipt=trace.key)
    elif fault == "revoked":
        second = replace(second, current_method=digest("withdrawn"))
    else:
        replacement = (
            () if fault == "missing" else (row.model_copy(update=changes[fault]),)
        )
        trace = second.trace.model_copy(update={"receipts": rows[:-1] + replacement})
        second = replace(second, trace=trace, receipt=trace.key)
    with pytest.raises((PermissionError, ValueError)):
        close(order, live, (first, second))

"""Construct and independently reopen a pre-arm inventory from the common draft."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_inventory as inv
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Rubric,
)
from game_market_intel.services.experiment_comparison import compare
from game_market_intel.services.experiment_evidence import Material, Review

if TYPE_CHECKING:
    from test_experiment_comparison import Comparisons, upstream
    from test_experiment_custody import ready
    from test_experiment_inventory import draft
else:
    from tests.unit.test_experiment_comparison import Comparisons, upstream
    from tests.unit.test_experiment_custody import ready
    from tests.unit.test_experiment_inventory import draft


def test_authorization_covers_every_observed_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, guard, provider, issued = ready(monkeypatch)
    scope = guard.scope
    root = asyncio.run(run.root(scope.lookup, ()))
    run.head = digest("joint synthesis")
    run.worker = replace(
        run.worker, lease=run.worker.lease.model_copy(update={"head": run.head})
    )
    adapter = Comparisons(provider)
    run.resources = replace(run.resources, transport_factory=adapter.transport)
    need = Need("strategy", run.head, upstream(root)[2])
    strategy = asyncio.run(compare(run, need, root, (), guard))
    end = run.worker.bridge.registration.order.closes
    data, links = draft(root, need, strategy, end)
    head = digest("after shared draft")
    material = Material(root, strategy, data, head)
    decision = material.review(links)
    reviewed = Review.model_validate_json(decision.model_dump_json())
    approved = material.approve(
        scope, reviewed, expected=decision.key, at=provider.at, deadline=end
    )
    assert len(approved.evidence) == 29 and len(links) == 34
    assert len({e.license_sha256 for e in approved.evidence}) == 29
    assert all(
        e.valid_until == scope.permissions.license.valid_until
        for e in approved.evidence
    )
    checkpoint = inv.inventory(
        Need("inventory", head, data),
        root,
        strategy,
        approved,
        expected=approved.key,
        batch=scope.lookup.order,
        at=provider.at,
        deadline=end,
    )
    rubric = Rubric.model_validate_json(checkpoint.payload)
    assert rubric.pack() == checkpoint.payload and rubric.key == checkpoint.proof
    assert len(rubric.prior.inventory) == 39
    assert inv.denominator(rubric.prior.inventory) == approved.denominator
    with pytest.raises(ValueError, match="placement"):
        material.review(links[1:])
    for field in ("policy", "batch", "sample", "head", "upstream"):
        other = reviewed.model_copy(update={field: digest("substitution")})
        with pytest.raises(ValueError, match="Different reviewed"):
            material.approve(
                scope, other, expected=other.key, at=provider.at, deadline=end
            )
    with pytest.raises(ValueError, match="Different reviewed"):
        material.approve(
            scope, reviewed, expected=digest("fake"), at=provider.at, deadline=end
        )
    changed = replace(
        material, data=replace(data, excluded=(*data.excluded, "another exclusion"))
    )
    with pytest.raises(ValueError, match="Different reviewed"):
        changed.approve(
            scope, reviewed, expected=decision.key, at=provider.at, deadline=end
        )
    with pytest.raises(ValueError, match="Inconsistent upstream"):
        material.approve(
            scope, reviewed, expected=decision.key, at=scope.lookup.closes, deadline=end
        )
    altered = replace(
        scope,
        permissions=replace(scope.permissions, grants=scope.permissions.grants[1:]),
    )
    with pytest.raises(ValueError, match="Inconsistent upstream"):
        material.approve(
            altered, reviewed, expected=decision.key, at=provider.at, deadline=end
        )
    assert len(issued) == 41

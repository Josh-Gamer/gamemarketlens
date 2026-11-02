"""Commercial phase inventories remain owned, immutable and zero-call capable."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import pytest

from game_market_intel.product_job_commands import canonical_json
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
)
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import JointScope

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case
    from test_automatic_gamalytic_target import inputs
    from test_joint_game_evidence import scope
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_joint_game_evidence import scope

type Kind = Literal["target", "comparisons"]


def phase(kind: Kind) -> GamalyticPhaseBinding:
    if kind == "target":
        source = inputs()
        return GamalyticPhaseBinding.bind(source.execution, source.bind())
    comparisons = case()
    return GamalyticPhaseBinding.bind(comparisons.source.execution, comparisons.bind())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_owned_phase_roundtrip_does_not_store_computed_calls(kind: Kind) -> None:
    value = phase(kind)
    assert value.calls
    encoded = canonical_json(value.model_dump(mode="json"))
    reopened = GamalyticPhaseBinding.model_validate_json(encoded)
    assert reopened == value
    assert reopened.sha256 == value.sha256
    assert [c.sha256 for c in reopened.calls] == [c.sha256 for c in value.calls]
    assert "calls" not in json.loads(encoded)
    assert set(json.loads(encoded)) == {
        "version",
        "owner_user_id",
        "attempt_id",
        "request_sha256",
        "execution_sha256",
        "policy_sha256",
        "preview",
    }


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("owner_user_id", UUID(int=9)),
        ("attempt_id", UUID(int=900)),
        ("request_sha256", "0" * 64),
        ("execution_sha256", "0" * 64),
        ("policy_sha256", "0" * 64),
        ("owner_user_id", UUID(int=0)),
        ("attempt_id", UUID(int=0)),
    ],
)
def test_phase_cannot_rebind_parent(kind: Kind, field: str, value: object) -> None:
    changed = phase(kind).model_dump()
    changed[field] = value
    with pytest.raises(ValueError):
        GamalyticPhaseBinding.model_validate(changed)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("owner_user_id", UUID(int=9)),
        ("attempt_id", UUID(int=900)),
        ("request_sha256", "0" * 64),
        ("parent_execution_sha256", "0" * 64),
        ("policy_sha256", "0" * 64),
        ("operation_id", UUID(int=991)),
    ],
)
def test_phase_rejects_a_different_call(kind: Kind, field: str, value: object) -> None:
    changed = phase(kind).model_dump()
    preview = changed["preview"]
    call = (
        preview["collection"]
        if kind == "target"
        else next(s["collection"] for s in preview["subjects"] if s["collection"])
    )
    call[field] = value
    with pytest.raises(ValueError):
        GamalyticPhaseBinding.model_validate(changed)


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_extra_field_is_never_retained(kind: Kind) -> None:
    changed = phase(kind).model_dump()
    changed["private_input"] = "synthetic must not survive"
    with pytest.raises(ValueError):
        GamalyticPhaseBinding.model_validate(changed)
    assert "private_input" not in phase(kind).model_dump_json()


def test_zero_call_target_keeps_identity_omission() -> None:
    selected = scope(("igdb",))
    selected = JointScope.model_validate(
        {
            **selected.model_dump(),
            "bindings": tuple(
                b for b in selected.bindings if b.stream != "steam_store"
            ),
        }
    )
    source = inputs(selected)
    result = GamalyticPhaseBinding.bind(source.execution, source.bind())
    assert result.calls == ()
    assert isinstance(result.preview, AutomaticGamalyticTarget)
    assert result.preview.omission == "missing_steam_identity"
    assert result.preview.phase.phase == "commercial_target"


def test_failed_discovery_is_a_saved_zero_call_phase() -> None:
    source = case()
    empty = AutomaticGamalyticComparisons.model_validate(
        {**source.bind().model_dump(), "subjects": (), "discovery_unavailable": True}
    )
    result = GamalyticPhaseBinding.bind(source.source.execution, empty)
    assert result.calls == ()
    reopened = GamalyticPhaseBinding.model_validate_json(result.model_dump_json())
    assert reopened == result
    assert reopened.preview.phase.phase == "commercial_comparisons"


@pytest.mark.parametrize(
    "path,value",
    [
        (("supplier_allowance_sha256",), "0" * 64),
        (("permission", "authorization_reference"), "different-purpose"),
    ],
)
def test_bind_checks_plan_source_permission(
    path: tuple[str, ...], value: object
) -> None:
    source = inputs()
    original = source.bind()
    changed: dict[str, Any] = original.model_dump()
    assert changed["collection"]
    current = changed["collection"]
    for key in path[:-1]:
        current = current[key]
    current[path[-1]] = value
    with pytest.raises(ValueError, match="source allowance"):
        GamalyticPhaseBinding.bind(
            source.execution, type(original).model_validate(changed)
        )


def test_comparison_limit_does_not_borrow_news_or_another_plan() -> None:
    source = case(3)
    altered = case(4).bind()
    with pytest.raises(ValueError, match="plan"):
        GamalyticPhaseBinding.bind(source.source.execution, altered)

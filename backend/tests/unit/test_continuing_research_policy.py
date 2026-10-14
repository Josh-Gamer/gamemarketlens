"""Continuing policy is distinct from finite requests and historical grants."""

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    bind_discovered_candidates,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_research_planning import context, discovery, policy, target
    from test_research_cost_policy import synthetic_policy
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import (
        context,
        discovery,
        policy,
        target,
    )
    from tests.unit.test_research_cost_policy import synthetic_policy
    from tests.unit.test_strategy_core import NOW


def continuing(**changes: Any) -> UniformResearchPolicy:
    data = policy().model_dump()
    data.update(version="uniform-research-policy-v3", expires_at=None)
    for grant in data["source_grants"]:
        grant.update(version="strategic-source-permission-v2", expires_at=None)
    for key in ("profile_permission", "history_permission"):
        data[key].update(expires_at=None, retention_until=None)
    data.update(changes)
    return UniformResearchPolicy.model_validate(data)


def compile_at(
    value: UniformResearchPolicy, now: datetime, owner: int = 1, game: int = 0
) -> AutomaticResearchPlan:
    selected = JointReportExport.model_validate_json(originals(now)[game])
    return compile_research_plan(
        value,
        context(owner),
        selected.descriptor.scope.research_object,
        synthetic_policy(),
        translation_cost=None,
        authorization=BusinessSessionAuthorization(
            UUID(int=owner),
            UUID(int=700 + owner),
            b"s" * 32,
            now + timedelta(hours=4),
        ),
        now=now,
    )


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (3, 0), (4, 1)])
def test_continuing_policy_derives_finite_owner_game_requests(
    owner: int, game: int
) -> None:
    value = continuing()
    raw = value.model_dump_json()
    for now in (NOW, NOW + timedelta(days=3650)):
        plan = compile_at(value, now, owner, game)
        assert plan.model_plan.expires_at == plan.deadline_at
        assert plan.deadline_at == now + timedelta(seconds=2400)
        assert all(
            g.expires_at == plan.deadline_at for g in plan.model_plan.source_grants
        )
        assert plan.owner_user_id == UUID(int=owner)
        assert plan.budget.profiles == 4 and plan.budget.histories == 1
        assert plan.reserved_usd_nano == compile_at(policy(), NOW).reserved_usd_nano
        assert AutomaticResearchPlan.model_validate_json(plan.model_dump_json()) == plan
        plan.require_bound(context(owner), value, now)
        with pytest.raises(ValueError, match="no longer current"):
            plan.require_bound(context(owner), value, plan.deadline_at)
        with pytest.raises(ValueError, match="no longer current"):
            plan.require_bound(context(owner + 10), value, now)
    assert value.model_dump_json() == raw
    assert value.expires_at is None


def test_collection_uses_original_request_deadline_and_retains_snapshot() -> None:
    value = continuing()
    plan = compile_at(value, NOW)
    binding = target(plan)
    found = discovery(binding)
    candidates = bind_discovered_candidates(
        plan, context(), value, binding, found, now=NOW + timedelta(seconds=20)
    )
    assert candidates.plan
    assert all(p.expires_at == plan.deadline_at for p in candidates.plan.profiles)
    assert all(p.retention_until is None for p in candidates.plan.profiles)
    found.require_retained(NOW + timedelta(days=3650))
    with pytest.raises(ValueError, match="no longer current"):
        bind_discovered_candidates(
            plan, context(), value, binding, found, now=plan.deadline_at
        )
    changed = UniformResearchPolicy.model_validate(
        {**value.model_dump(), "revision": value.revision + 1}
    )
    with pytest.raises(ValueError, match="no longer current"):
        plan.require_bound(context(), changed, NOW)
    assert compile_at(value, NOW + timedelta(days=1)).deadline_at > plan.deadline_at


@pytest.mark.parametrize(
    "kind", ["source_grants", "profile_permission", "history_permission"]
)
def test_external_expiry_is_not_renewed(kind: str) -> None:
    data = continuing().model_dump()
    entry = data[kind][0] if kind == "source_grants" else data[kind]
    entry["expires_at"] = NOW + timedelta(hours=1)
    value = UniformResearchPolicy.model_validate(data)
    compile_at(value, NOW)
    with pytest.raises(ValueError):
        compile_at(value, NOW + timedelta(minutes=21))
    with pytest.raises(ValueError):
        compile_at(value, NOW + timedelta(hours=2))
    assert entry["expires_at"] == NOW + timedelta(hours=1)


@pytest.mark.parametrize(
    "change",
    ["old-version", "acceptance", "distant-date", "missing-expiry", "old-grant"],
)
def test_no_implicit_continuation_or_permanent_acceptance(change: str) -> None:
    data = continuing().model_dump()
    if change == "old-version":
        data["version"] = "uniform-research-policy-v1"
    elif change == "acceptance":
        data.update(audience="acceptance", acceptance_owners=(UUID(int=1),))
    elif change == "distant-date":
        data["expires_at"] = NOW + timedelta(days=3650)
    elif change == "missing-expiry":
        del data["expires_at"]
    else:
        data["source_grants"][0]["version"] = "strategic-source-use-v1"
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


def test_old_windows_and_session_bounds_stay_finite() -> None:
    old = policy(audience="acceptance", acceptance_owners=(UUID(int=1),))
    with pytest.raises(ValueError):
        compile_at(old, NOW + timedelta(days=1))
    with pytest.raises(ValueError):
        compile_at(old, NOW, owner=2)
    selected = JointReportExport.model_validate_json(originals(NOW)[0])
    with pytest.raises(SessionAuthorizationRequired):
        compile_research_plan(
            continuing(),
            context(),
            selected.descriptor.scope.research_object,
            synthetic_policy(),
            translation_cost=None,
            authorization=None,
            now=NOW,
        )

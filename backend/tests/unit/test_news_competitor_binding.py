"""Offline C cross-identity query, accounting and automatic subject integration."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Coroutine
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.sources.igdb_news_identity import (
    IgdbNewsIdentityAdapter,
    RetainedNewsIdentity,
)
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_news_binding import READY, derive, initial
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, context, target
    from test_competition_transport import Ledger, Upstream, source
    from test_competition_transport import plan as old_plan
    from test_igdb_competitive_profile import TARGET, profile
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_binding import READY, derive, initial
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_competition_transport import Ledger, Upstream, source
    from tests.unit.test_competition_transport import plan as old_plan
    from tests.unit.test_igdb_competitive_profile import TARGET, profile
    from tests.unit.test_strategy_core import NOW


def expanded_plan(version: int = 4) -> CompetitionPlan:
    data = old_plan().model_dump()
    if version == 7:
        data["model_plan"].update(version="strategic-plan-v3", deadline_seconds=270)
    data.update(
        version=f"strategic-competition-plan-v{version}",
        deadline_seconds=CompetitionBudget(
            len(data["profiles"]),
            len(data["histories"]),
            data["model_plan"]["deadline_seconds"],
        ).strategy_seconds,
    )
    return CompetitionPlan.model_validate(data)


def identity_payload(number: int, app: int | None = None) -> dict[str, Any]:
    return {
        **profile(),
        "id": number,
        "similar_games": [],
        "external_games": [
            {
                "id": number,
                "game": number,
                "uid": str(app or number + 2000),
                "external_game_source": {"name": "Steam"},
            }
        ],
    }


class IdentityUpstream(Upstream):
    def handle(self, request: httpx.Request) -> httpx.Response:
        response = super().handle(request)
        if request.url.path.endswith("/games"):
            query = request.content.decode()
            number = int(query.split(";", 1)[0].split(" = ")[1])
            assert query == IgdbNewsIdentityAdapter().build_query(number)
            return httpx.Response(200, json=[identity_payload(number)])
        return response


@pytest.mark.parametrize("version", [4, 7])
def test_expanded_query_has_distinct_receipts_and_preserves_four_call_cleanup(
    version: int,
) -> None:
    previous = old_plan()
    current = expanded_plan(version)
    assert current.source_calls == previous.source_calls
    assert current.source_response_bytes == previous.source_response_bytes
    assert current.calls[-1] == previous.calls[-1]  # History is independent.
    for old, new in zip(previous.calls[:4], current.calls[:4], strict=True):
        assert new.call_id == old.call_id
        assert new.request_sha256 != old.request_sha256
    assert previous.profile_query(
        TARGET
    ) == IgdbCompetitiveProfileAdapter().build_query(TARGET)
    ledger = Ledger(current)
    upstream = IdentityUpstream(ledger)
    result = asyncio.run(
        source(upstream).acquire_news_identity(
            current,
            current.profiles[0],
            ledger,
            check=lambda: None,
        )
    )
    assert result.disposition(NOW).steam_app_id == TARGET + 2000
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    assert all(
        row.state == "settled"
        for row in ledger.rows.values()
        if row.call.stage != "history"
    )
    assert ledger.rows["history-0"].state == "reserved"
    assert "synthetic-token" not in result.model_dump_json()


@pytest.mark.parametrize("version", [4, 7])
@pytest.mark.parametrize("wrong", ["old-method", "old-plan", "old-journal"])
def test_query_scope_cannot_reuse_old_method_plan_or_receipts(
    wrong: str, version: int
) -> None:
    plan = expanded_plan(version)
    ledger = Ledger(old_plan() if wrong == "old-journal" else plan)
    upstream = IdentityUpstream(ledger)
    service = source(upstream)
    call: Coroutine[Any, Any, object]
    if wrong == "old-method":
        call = service.acquire(plan, plan.profiles[0], ledger, check=lambda: None)
    else:
        chosen = old_plan() if wrong == "old-plan" else plan
        call = service.acquire_news_identity(
            chosen, chosen.profiles[0], ledger, check=lambda: None
        )
    expected = (
        IgdbGameProfileSourceError
        if wrong == "old-journal"
        else ResearchCostUnavailable
    )
    with pytest.raises(expected) as blocked:
        asyncio.run(call)
    if wrong == "old-journal":
        assert isinstance(blocked.value, IgdbGameProfileSourceError)
        assert blocked.value.category == "identity_authentication"
        assert isinstance(blocked.value.__cause__, ResearchCostUncertain)
    assert upstream.stages == []
    assert all(row.state == "reserved" for row in ledger.rows.values())


@pytest.mark.parametrize("version", [4, 7])
@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_new_query_unknown_effects_and_custody_remain_unsettled(
    stage: str, version: int
) -> None:
    plan = expanded_plan(version)
    ledger = Ledger(plan)
    upstream = IdentityUpstream(ledger, failure=stage)
    service = source(upstream)
    with pytest.raises(IgdbGameProfileSourceError):
        asyncio.run(
            service.acquire_news_identity(
                plan, plan.profiles[0], ledger, check=lambda: None
            )
        )
    row = ledger.rows[f"igdb-{TARGET}-{stage}"]
    assert row.state == "dispatched" and row.spent_usd_nano is None
    assert upstream.stages.count(stage) == 1
    if stage != "token":
        assert upstream.stages[-1] == "revoke"
    if stage in {"token", "revoke"}:
        before = list(upstream.stages)
        with pytest.raises(IgdbGameProfileSourceError) as blocked:
            asyncio.run(
                service.acquire_news_identity(
                    plan, plan.profiles[0], Ledger(plan), check=lambda: None
                )
            )
        assert blocked.value.category == "identity_cleanup_uncertain"
        assert upstream.stages == before


@pytest.mark.parametrize("version", [4, 7])
@pytest.mark.parametrize("cancel", [False, True])
def test_new_query_receipt_fault_still_cleans_up_and_does_not_publish(
    cancel: bool, version: int
) -> None:
    plan = expanded_plan(version)
    ledger = Ledger(plan, fail=("games", "returned"), cancel=cancel)
    upstream = IdentityUpstream(ledger)
    with pytest.raises(asyncio.CancelledError if cancel else ResearchCostUncertain):
        asyncio.run(
            source(upstream).acquire_news_identity(
                plan, plan.profiles[0], ledger, check=lambda: None
            )
        )
    assert upstream.stages[-1] == "revoke"
    assert upstream.stages.count("revoke") == 1
    assert ledger.rows[f"igdb-{TARGET}-games"].state == "dispatched"


def prepared(
    *,
    owner: int = 1,
    ongoing: bool = False,
    maximum: int = 4,
    no_target: bool = False,
    version: int = 4,
) -> tuple[Any, bytes, dict[str, Any]]:
    policy = news_policy(ongoing=ongoing).model_dump()
    policy["news"]["maximum_subjects"] = maximum
    execution = compile(
        news_policy(
            ongoing=ongoing,
            news=policy["news"],
            version=f"uniform-research-policy-v{version}",
        ),
        owner=owner,
    )
    raw = originals(NOW, prices=not no_target, steam_identity=not no_target)[0]
    rows, discovery = initial(execution, raw)
    candidate, expanded = append_candidate_receipts(
        execution,
        context(owner),
        execution.policy,
        target(execution, raw),
        rows,
        discovery,
        now=READY,
    )
    assert candidate.plan
    assert candidate.plan.version == f"strategic-competition-plan-v{version}"
    ledger = Ledger(candidate.plan)
    ledger.rows.update({row.call.call_id: row for row in expanded})
    upstream = IdentityUpstream(ledger)
    service = source(upstream)
    snapshots = []
    for use in candidate.plan.profiles[1:]:
        snapshots.append(
            asyncio.run(
                service.acquire_news_identity(
                    candidate.plan, use, ledger, check=lambda: None
                )
            )
        )
    return (
        execution,
        raw,
        {
            "candidate_receipts": tuple(ledger.rows.values()),
            "competitor_identities": tuple(snapshots),
        },
    )


@pytest.mark.parametrize("version", [4, 7])
@pytest.mark.parametrize(
    "owner,ongoing", [(1, False), (2, True), (3, True), (100000, True)]
)
def test_normal_eligible_accounts_plan_competitor_news_without_extra_attempts(
    owner: int, ongoing: bool, version: int
) -> None:
    execution, raw, supplied = prepared(owner=owner, ongoing=ongoing, version=version)
    binding = derive(execution, raw, changes=supplied)
    assert binding.version == "automatic-news-binding-v2"
    assert binding.plan and binding.plan.source_calls == 4
    assert [s.request.steam_app_id for s in binding.plan.sources] == [
        1000,
        2101,
        2102,
        2103,
    ]
    assert [s.request.count for s in binding.plan.sources] == [5, 5, 5, 5]
    assert binding.plan.model_calls == 2 and not binding.omissions
    assert binding.plan.owner_user_id == execution.owner_user_id
    assert binding.plan.attempt_id == execution.attempt_id
    assert binding.candidate_receipts_sha256 and binding.candidate_identities_sha256
    assert (
        AutomaticNewsBinding.model_validate_json(binding.model_dump_json()) == binding
    )
    # Earlier target-only bindings preserve their original shape.
    previous = derive(compile(news_policy(), game=1), originals(NOW)[1])
    assert previous.version == "automatic-news-binding-v1"
    assert "candidate_receipts_sha256" not in previous.model_dump(mode="json")
    assert "candidate_identities_sha256" not in previous.model_dump(mode="json")


def test_explicit_subject_cap_and_absent_target_still_keep_valid_competitors() -> None:
    execution, raw, supplied = prepared(maximum=2)
    binding = derive(execution, raw, changes=supplied)
    assert binding.plan and [s.request.count for s in binding.plan.sources] == [10, 10]
    assert [o.reason for o in binding.omissions] == ["news_subject_limit"] * 2
    execution, raw, supplied = prepared(no_target=True)
    binding = derive(execution, raw, changes=supplied)
    assert binding.plan and [s.request.count for s in binding.plan.sources] == [7, 7, 6]
    assert binding.omissions[0].subject_id == "subject-0"
    assert binding.omissions[0].reason == "missing_steam_identity"


@pytest.mark.parametrize(
    "case",
    [
        "absent",
        "absent-empty",
        "old-query",
        "unresolved",
        "cleanup",
        "changed-target",
        "foreign",
        "duplicate",
        "purpose",
        "future",
    ],
)
@pytest.mark.parametrize("version", [4, 7])
def test_binding_refuses_incomplete_or_foreign_query_provenance(
    case: str, version: int
) -> None:
    execution, raw, supplied = prepared(version=version)
    rows = list(supplied["candidate_receipts"])
    identities = list(supplied["competitor_identities"])
    index = next(
        i for i, row in enumerate(rows) if row.call.call_id == "igdb-101-games"
    )
    if case in {"absent", "absent-empty"}:
        supplied["candidate_receipts"] = None
        if case == "absent-empty":
            identities = []
    elif case == "old-query":
        rows[index] = rows[index].model_copy(
            update={
                "call": rows[index].call.model_copy(update={"request_sha256": "0" * 64})
            }
        )
    elif case == "unresolved":
        rows[index] = CollectionReceipt(call=rows[index].call, state="dispatched")
    elif case == "cleanup":
        index += 1
        rows[index] = CollectionReceipt(call=rows[index].call, state="released")
    elif case == "changed-target":
        rows[0] = CollectionReceipt(call=rows[0].call, state="released")
    elif case == "duplicate":
        identities.append(identities[0])
    elif case == "future":
        previous = identities[0]
        number = previous.content.igdb_id
        identities[0] = RetainedNewsIdentity.retain(
            IgdbNewsIdentityAdapter().project(
                [identity_payload(number)],
                number,
                retrieved_at=READY + timedelta(seconds=1),
            ),
            previous.profile.use,
        )
    else:
        value = identities[0].model_dump(mode="json")
        if case == "foreign":
            value["content"]["igdb_id"] = 999
        elif case == "purpose":
            value["profile"]["use"]["authorization_reference"] = "foreign-purpose"
        # Feed altered owner data to the boundary; parsing and rederivation both reject.
        with pytest.raises(ValueError):
            identities[0] = RetainedNewsIdentity.model_validate_json(json.dumps(value))
            derive(
                execution,
                raw,
                changes={**supplied, "competitor_identities": tuple(identities)},
            )
        return
    if case not in {"absent", "absent-empty"}:
        supplied["candidate_receipts"] = tuple(rows)
    supplied["competitor_identities"] = tuple(identities)
    with pytest.raises(ValueError):
        derive(execution, raw, changes=supplied)


@pytest.mark.parametrize("missing", ["platform", "genre-and-mode"])
def test_exact_identity_without_comparability_is_not_a_news_subject(
    missing: str,
) -> None:
    execution, raw, supplied = prepared()
    identities = list(supplied["competitor_identities"])
    previous = identities[0]
    payload = identity_payload(previous.content.igdb_id, 2102)
    if missing == "platform":
        payload["platforms"] = [{"name": "Original synthetic console"}]
    else:
        payload["genres"] = []
        payload["game_modes"] = []
    identities[0] = RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project(
            [payload], previous.content.igdb_id, retrieved_at=NOW
        ),
        previous.profile.use,
    )
    binding = derive(
        execution, raw, changes={**supplied, "competitor_identities": tuple(identities)}
    )
    assert binding.plan
    # The excluded candidate's otherwise valid duplicate Steam ID does not
    # suppress the independently qualified comparison.
    assert [row.request.subject_id for row in binding.plan.sources] == [
        "subject-0",
        "igdb-102",
        "igdb-103",
    ]
    assert [(row.subject_id, row.reason) for row in binding.omissions] == [
        ("igdb-101", "unqualified_comparison")
    ]
    assert sum(row.request.count for row in binding.plan.sources) == 20


@pytest.mark.parametrize(
    "apps,expected", [((1000, 2102, 2103), 3), ((2101, 2101, 2103), 2)]
)
def test_duplicate_app_ids_do_not_double_collect_or_guess_competitors(
    apps: tuple[int, ...], expected: int
) -> None:
    execution, raw, supplied = prepared()
    snapshots = []
    for previous, app in zip(supplied["competitor_identities"], apps, strict=True):
        number = previous.content.igdb_id
        snapshots.append(
            RetainedNewsIdentity.retain(
                IgdbNewsIdentityAdapter().project(
                    [identity_payload(number, app)], number, retrieved_at=NOW
                ),
                previous.profile.use,
            )
        )
    binding = derive(
        execution, raw, changes={**supplied, "competitor_identities": tuple(snapshots)}
    )
    assert binding.plan and binding.plan.source_calls == expected
    assert all(o.reason == "duplicate_steam_identity" for o in binding.omissions)
    assert sum(s.request.count for s in binding.plan.sources) == 20

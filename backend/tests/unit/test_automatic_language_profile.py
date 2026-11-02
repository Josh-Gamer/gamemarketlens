"""Explicit language selection and saved automatic custody, entirely offline."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.igdb_language_profile import (
    LanguageProfileRequest,
    LanguageProfileUse,
    RetainedLanguageProfile,
)
from game_market_intel.sources.igdb_language_support import project_igdb_languages
from game_market_intel.sources.igdb_multiplayer_modes import project_igdb_multiplayer
from game_market_intel.sources.igdb_news_identity import (
    IgdbNewsIdentityAdapter,
    RetainedNewsIdentity,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload

if TYPE_CHECKING:
    from test_automatic_gamalytic_planning import gamalytic_policy
    from test_automatic_news_binding import READY, initial, saved
    from test_automatic_news_inputs import document
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, context, policy, target
    from test_igdb_language_support import row
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_gamalytic_planning import gamalytic_policy
    from tests.unit.test_automatic_news_binding import READY, initial, saved
    from tests.unit.test_automatic_news_inputs import document
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        policy,
        target,
    )
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_strategy_core import NOW

CONTRACT = "igdb-language-profile-request-v1"


def language_custody(
    identity: RetainedNewsIdentity, *, missing: bool = False, play: bool = False
) -> CompetitionLanguageProfile:
    number = identity.content.igdb_id
    request = LanguageProfileRequest(
        version="igdb-language-profile-request-v2"
        if play
        else "igdb-language-profile-request-v1",
        igdb_id=number,
    )
    coverage = project_igdb_languages(
        {} if missing else {"language_supports": [{**row(), "game": number}]},
        number,
        identity.profile.content.retrieved_at,
    )
    multiplayer = (
        project_igdb_multiplayer(
            {}
            if missing
            else {
                "multiplayer_modes": [
                    {
                        "id": number,
                        "game": number,
                        "platform": 6,
                        "offlinecoop": True,
                        "offlinecoopmax": 2,
                    }
                ]
            },
            number,
            identity.profile.content.retrieved_at,
        )
        if play
        else None
    )
    content = {
        "request_sha256": request.sha256,
        "identity_sha256": identity.sha256,
        "coverage": coverage.model_dump(mode="json"),
    }
    if multiplayer is not None:
        content["multiplayer"] = multiplayer.model_dump(mode="json")
    source = RetainedLanguageProfile(
        version="retained-igdb-language-profile-v2"
        if play
        else "retained-igdb-language-profile-v1",
        request=request,
        identity=identity,
        coverage=coverage,
        use=LanguageProfileUse(
            request_sha256=request.sha256, profile_use=identity.profile.use
        ),
        content_sha256=fingerprint(content),
        multiplayer=multiplayer,
    )
    return CompetitionLanguageProfile.from_retained(source)


def language_document(
    *, owner: int = 1, missing: bool = False, play: bool = False
) -> dict[str, Any]:
    previous = document(owner=owner)
    raw = bytes.fromhex(previous["original"])
    contract = "igdb-language-profile-request-v2" if play else CONTRACT
    execution = compile(gamalytic_policy(language_profile=contract), owner=owner)
    first = target(execution, raw)
    prior, discovery = initial(execution, raw)
    assert discovery is not None
    candidate, _ = append_candidate_receipts(
        execution, context(owner), execution.policy, first, prior, discovery, now=READY
    )
    assert candidate.plan is not None
    old_bundle = CompetitionBundle.model_validate_json(
        bytes.fromhex(previous["bundle"])
    )
    identities = old_bundle.news_identities
    assert identities is not None
    bundle = CompetitionBundle.model_validate(
        {
            **old_bundle.model_dump(),
            "schema_version": "strategy_evidence_v7"
            if play
            else "strategy_evidence_v6",
            "language_profiles": tuple(
                language_custody(identity, missing=missing, play=play)
                for identity in identities
            ),
        }
    )
    old_rows = {
        value["call"]["call_id"]: value
        for value in previous["collection"]["collection_receipts"]
    }
    receipts = tuple(
        CollectionReceipt.model_validate(
            {**old_rows[call.call_id], "call": call.model_dump()}
        )
        for call in candidate.plan.calls
    )
    collection = AutomaticCollectionRun(
        run_id=UUID(previous["run_id"]),
        owner_user_id=execution.owner_user_id,
        report_id=first.original_report_id,
        binding_sha256=candidate.sha256,
        plan=candidate.plan,
        state="collected",
        collection_receipts=receipts,
        created_at=NOW,
        updated_at=READY,
        closed_at=READY,
        deadline_at=NOW + timedelta(seconds=execution.budget.collection_seconds),
        bundle_sha256=bundle.sha256,
        automatic_budget=execution.budget,
    )
    previous.update(
        execution=canonical(execution).hex(),
        attempt=saved(execution, raw).model_dump(mode="json"),
        target=canonical(first).hex(),
        candidate=canonical(candidate).hex(),
        prior_receipts=[value.model_dump(mode="json") for value in prior],
        discovery=canonical(discovery).hex(),
        collection=collection.model_dump(mode="json"),
        bundle=canonical(bundle).hex(),
    )
    return previous


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("game", [0, 1])
def test_language_is_explicit_and_keeps_call_fee_and_request_bounds(
    owner: int, game: int
) -> None:
    previous = compile(gamalytic_policy(), owner=owner, game=game)
    current = compile(
        gamalytic_policy(language_profile=CONTRACT), owner=owner, game=game
    )
    assert current.policy.sha256 != previous.policy.sha256
    assert current.sha256 != previous.sha256
    assert current.selected_object_sha256 == previous.selected_object_sha256
    assert current.owner_user_id == previous.owner_user_id
    assert current.attempt_id == previous.attempt_id
    assert current.request_sha256 == previous.request_sha256
    assert current.policy.maximum_source_calls == previous.policy.maximum_source_calls
    assert current.stages == previous.stages
    assert current.reserved_usd_nano == previous.reserved_usd_nano
    assert current.deadline_at == previous.deadline_at
    # The source budget is unchanged; this does not prove real token adequacy.
    assert current.budget.model_dump(exclude={"plan_sha256"}) == (
        previous.budget.model_dump(exclude={"plan_sha256"})
    )
    assert AutomaticResearchPlan.model_validate_json(current.model_dump_json()) == (
        current
    )
    with pytest.raises(ValueError):
        current.require_bound(context(owner), previous.policy, NOW)
    with pytest.raises(ValueError):
        current.require_bound(context(owner + 1), current.policy, NOW)


def test_automatic_target_and_candidate_preserve_explicit_query_binding() -> None:
    execution = compile(gamalytic_policy(language_profile=CONTRACT))
    first = target(execution)
    prior, discovery = initial(execution, bytes.fromhex(document()["original"]))
    candidate, receipts = append_candidate_receipts(
        execution,
        context(),
        execution.policy,
        first,
        prior,
        discovery,
        now=READY,
    )
    assert first.plan is not None and candidate.plan is not None
    for plan in (first.plan, candidate.plan):
        assert plan.version == "strategic-competition-plan-v8"
        for use in plan.profiles:
            request = LanguageProfileRequest(igdb_id=use.igdb_id)
            assert plan.profile_query(use.igdb_id) == request.query
            assert plan.language_use(use).request_sha256 == request.sha256
    indexed = {receipt.call.call_id: receipt for receipt in receipts}
    assert all(indexed[receipt.call.call_id] == receipt for receipt in prior)


def test_omission_preserves_legacy_policy_plan_and_query_bytes() -> None:
    current = gamalytic_policy()
    original = current.model_dump_json()
    assert "language_profile" not in original
    restored = UniformResearchPolicy.model_validate_json(original)
    assert restored.model_dump_json() == original
    assert restored.sha256 == current.sha256
    binding = target(compile(restored))
    assert binding.plan is not None
    assert binding.plan.version == "strategic-competition-plan-v7"
    number = binding.plan.profiles[0].igdb_id
    assert binding.plan.profile_query(number) == (
        IgdbNewsIdentityAdapter().build_query(number)
    )


@pytest.mark.parametrize("wrong", ["ab", "news", "absent-profile", "unknown-contract"])
def test_language_cannot_expand_an_old_or_absent_profile_grant(wrong: str) -> None:
    data = (
        policy().model_dump()
        if wrong == "ab"
        else news_policy(version="uniform-research-policy-v7").model_dump()
        if wrong == "news"
        else gamalytic_policy(comparisons=0).model_dump()
    )
    data["language_profile"] = CONTRACT if wrong != "unknown-contract" else "future"
    if wrong == "absent-profile":
        data["profile_permission"] = None
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("missing", [False, True])
def test_saved_language_collection_can_continue_news_with_exact_custody(
    owner: int, missing: bool
) -> None:
    value = language_document(owner=owner, missing=missing)
    captured = AutomaticNewsInput.capture(value)
    binding = captured.prepare(context(owner), captured.execution.policy, now=READY)
    assert binding.plan is not None
    assert [source.request.steam_app_id for source in binding.plan.sources] == (
        [1000, 2101, 2102, 2103]
    )
    assert captured.bundle is not None
    assert captured.bundle.language_profiles is not None
    assert len(captured.bundle.language_profiles) == 4
    expected = "unavailable" if missing else "available"
    assert {p.coverage.state for p in captured.bundle.language_profiles} == {expected}
    with pytest.raises(ValueError):
        captured.prepare(context(owner + 1), captured.execution.policy, now=READY)


@pytest.mark.parametrize("wrong", ["legacy-bundle", "hash", "binding"])
def test_saved_language_custody_cannot_silently_downgrade_or_cross_request(
    wrong: str,
) -> None:
    value = language_document()
    if wrong == "legacy-bundle":
        bundle = json.loads(bytes.fromhex(value["bundle"]))
        bundle["schema_version"] = "strategy_evidence_v3"
        del bundle["language_profiles"]
        legacy = CompetitionBundle.model_validate_json(json.dumps(bundle))
        value["bundle"] = canonical(legacy).hex()
        value["collection"]["bundle_sha256"] = legacy.sha256
    elif wrong == "hash":
        value["collection"]["bundle_sha256"] = "f" * 64
    else:
        value["collection"]["binding_sha256"] = "f" * 64
    with pytest.raises(ValueError):
        captured = AutomaticNewsInput.capture(value)
        captured.prepare(context(), captured.execution.policy, now=READY)


def test_saved_reader_routes_language_base_without_treating_it_as_a_root() -> None:
    captured = AutomaticNewsInput.capture(language_document())
    assert captured.bundle is not None
    payload = json.dumps(
        {
            "schema_version": "saved_strategic_research_v3",
            "artifact": {
                "analysis_id": "strategy-" + UUID(int=123).hex,
                "bundle": captured.bundle.model_dump(mode="json"),
            },
        }
    ).encode()
    hint = StoredStrategyPayload.capture(payload)
    assert hint.competition
    assert hint.reports == (captured.target.original_report_id,)
    assert hint.news is None and not hint.commercial
    # This is only untrusted routing, never a validated/released saved report.

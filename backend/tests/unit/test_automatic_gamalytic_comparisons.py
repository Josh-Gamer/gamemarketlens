"""Commercial comparisons use saved B evidence; every supplier is simulated."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
    bind_gamalytic_comparisons,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileContent

if TYPE_CHECKING:
    from test_automatic_language_profile import language_document
    from test_automatic_news_binding import saved
    from test_automatic_news_inputs import document
    from test_automatic_research_planning import compile, context, target
    from test_commercial_product_phases import checkpoint, commercial_policy
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_language_profile import language_document
    from tests.unit.test_automatic_news_binding import saved
    from tests.unit.test_automatic_news_inputs import document
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_commercial_product_phases import checkpoint, commercial_policy
    from tests.unit.test_strategy_core import NOW

READY = NOW + timedelta(seconds=30)


@dataclass(frozen=True)
class Case:
    source: AutomaticNewsInput
    checkpoint: ProductJobCheckpoint
    authorization: BusinessSessionAuthorization | None

    def bind(self, at: datetime = READY) -> AutomaticGamalyticComparisons:
        execution = self.source.execution
        return bind_gamalytic_comparisons(
            self.source,
            context(execution.owner_user_id.int),
            execution.policy,
            ProductJobQuote.automatic(execution),
            self.checkpoint,
            authorization=self.authorization,
            now=at,
        )


def case(
    maximum: int = 3,
    *,
    owner: int = 1,
    languages: bool = False,
    play: bool = False,
    detail_contract: Literal["gamalytic-detail-v1", "gamalytic-detail-v2"] = (
        "gamalytic-detail-v1"
    ),
) -> Case:
    # Reuse existing captured B fixture; never invoke the Gamalytic adapter.
    original = AutomaticNewsInput.capture(
        language_document(owner=owner, play=play)
        if languages or play
        else document(owner=owner)
    )
    assert original.collection and original.bundle and original.prior_receipts
    policy = commercial_policy(maximum).model_dump()
    if languages or play:
        policy["language_profile"] = (
            "igdb-language-profile-request-v2"
            if play
            else "igdb-language-profile-request-v1"
        )
    policy["news"]["maximum_subjects"] = 1
    policy["gamalytic"]["detail_contract"] = detail_contract
    policy["gamalytic"]["permission"]["authorization_reference"] = (
        "independent-commercial-purpose"
    )
    execution = compile(UniformResearchPolicy.model_validate(policy), owner=owner)
    first = target(execution, original.original_bytes)
    candidate, _ = append_candidate_receipts(
        execution,
        context(owner),
        execution.policy,
        first,
        original.prior_receipts,
        original.discovery,
        now=READY,
    )
    bundle = CompetitionBundle.model_validate(
        {**original.bundle.model_dump(), "collected_at": NOW + timedelta(seconds=21)}
    )
    collection = AutomaticCollectionRun.model_validate(
        {
            **original.collection.model_dump(),
            "binding_sha256": candidate.sha256,
            "plan": candidate.plan,
            "automatic_budget": execution.budget,
            "created_at": NOW + timedelta(seconds=20),
            "updated_at": NOW + timedelta(seconds=21),
            "closed_at": NOW + timedelta(seconds=21),
            "deadline_at": NOW
            + timedelta(seconds=20 + execution.budget.collection_seconds),
            "bundle_sha256": bundle.sha256,
        }
    )
    attempt = saved(execution, original.original_bytes)
    assert attempt.original
    source = replace(
        original,
        execution=execution,
        attempt=attempt,
        target=first,
        candidate=candidate,
        collection=collection,
        bundle=bundle,
    )
    cp = checkpoint(execution, prefix=3).model_dump()
    cp["completed"][1]["reference"].update(
        report_id=attempt.original.report_id,
        content_sha256=attempt.original.content_sha256,
    )
    cp["completed"][2]["reference"].update(
        report_id=attempt.original.report_id,
        content_sha256=bundle.sha256,
        operation_id=collection.run_id,
    )
    return Case(
        source,
        ProductJobCheckpoint.model_validate(cp),
        BusinessSessionAuthorization(
            execution.owner_user_id,
            UUID(int=700),
            b"s" * 32,
            NOW + timedelta(hours=2),
        ),
    )


def republish(
    value: Case,
    bundle: dict[str, Any],
    rows: tuple[CollectionReceipt, ...] | None = None,
) -> Case:
    """Synthetic saved publication; keep its journal and lookup hashes consistent."""
    parsed = CompetitionBundle.model_validate(bundle)
    receipt = value.source.collection
    assert receipt
    receipt = AutomaticCollectionRun.model_validate(
        {
            **receipt.model_dump(),
            "bundle_sha256": parsed.sha256,
            "collection_receipts": receipt.collection_receipts
            if rows is None
            else rows,
        }
    )
    cp = value.checkpoint.model_dump()
    cp["completed"][2]["reference"]["content_sha256"] = parsed.sha256
    return replace(
        value,
        source=replace(value.source, bundle=parsed, collection=receipt),
        checkpoint=ProductJobCheckpoint.model_validate(cp),
    )


def changed_identity(value: Case, kind: str) -> Case:
    assert value.source.bundle
    bundle = value.source.bundle.model_dump()
    identity = bundle["news_identities"][1]
    content = identity["content"]
    if kind == "missing":
        content["external_games"] = ()
    elif kind == "ambiguous":
        edge = content["external_games"][0]
        content["external_games"] += (
            {**edge, "id": 991, "uid": "991", "locator": "/external_games/1"},
        )
    elif kind in {"duplicate", "target"}:
        content["external_games"][0]["uid"] = "2102" if kind == "duplicate" else "1000"
    elif kind in {"nonbase", "unqualified"}:
        profile = identity["profile"]
        fields = profile["content"]["profile"]
        fields["game_type" if kind == "nonbase" else "platforms"] = (
            "DLC Add-on" if kind == "nonbase" else ("Unrelated platform",)
        )
        profile["content_sha256"] = CompetitiveProfileContent.model_validate(
            profile["content"]
        ).sha256
        content["profile_sha256"] = profile["content_sha256"]
        bundle["profiles"] = (profile, *bundle["profiles"][1:])
    else:
        raise AssertionError(kind)
    identity["content_sha256"] = fingerprint(content)
    return republish(value, bundle)


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("maximum", [1, 2, 3])
@pytest.mark.parametrize("countries", [False, True])
def test_commercial_inventory_is_independent_of_news_cap_and_account(
    owner: int, maximum: int, countries: bool
) -> None:
    value = case(
        maximum,
        owner=owner,
        detail_contract="gamalytic-detail-v2" if countries else "gamalytic-detail-v1",
    )
    result = value.bind()
    calls = [s.collection for s in result.subjects if s.collection]
    assert len(calls) == maximum
    assert all(("countryData" in c.request.fields) == countries for c in calls)
    assert [c.request.steam_app_id for c in calls] == [2101, 2102, 2103][:maximum]
    assert all(c.context == context(owner) for c in calls)
    assert all(
        c.permission.authorization_reference == "independent-commercial-purpose"
        for c in calls
    )
    assert [s.omission for s in result.subjects] == [None] * maximum + [
        "commercial_subject_limit"
    ] * (3 - maximum)
    assert (
        AutomaticGamalyticComparisons.model_validate_json(result.model_dump_json())
        == result
    )
    assert value.bind(READY + timedelta(seconds=1)) == result


@pytest.mark.parametrize(
    "kind,omission,remaining",
    [
        ("missing", "missing_steam_identity", [2102, 2103]),
        ("ambiguous", "ambiguous_steam_identity", [2102, 2103]),
        ("nonbase", "non_base_game_identity", [2102, 2103]),
        ("unqualified", "unqualified_comparison", [2102, 2103]),
        ("duplicate", "duplicate_steam_identity", [2103]),
        ("target", "duplicate_steam_identity", [2102, 2103]),
    ],
)
def test_one_unusable_reference_does_not_discard_independent_comparisons(
    kind: str,
    omission: str,
    remaining: list[int],
) -> None:
    result = changed_identity(case(), kind).bind()
    assert result.subjects[0].omission == omission
    assert [
        s.collection.request.steam_app_id for s in result.subjects if s.collection
    ] == remaining


def missing_profile(value: Case) -> Case:
    """Saved failed B profile; the remaining identities keep their own custody."""
    assert value.source.bundle and value.source.collection
    bundle = value.source.bundle.model_dump()
    bundle["profiles"] = bundle["profiles"][1:]
    bundle["news_identities"] = (
        bundle["news_identities"][0],
        *bundle["news_identities"][2:],
    )
    bundle["decisions"][0]["role"] = None
    rows = tuple(
        CollectionReceipt(call=r.call, state="released")
        if r.call.call_id.startswith("igdb-101-")
        else r
        for r in value.source.collection.collection_receipts
    )
    return republish(value, bundle, rows)


def test_failed_profile_is_an_explicit_omission_not_a_new_lookup() -> None:
    result = missing_profile(case()).bind()
    assert result.subjects[0].omission == "profile_unavailable"
    assert [
        s.collection.request.steam_app_id for s in result.subjects if s.collection
    ] == [2102, 2103]


@pytest.mark.parametrize(
    "field", ["candidate", "prior_receipts", "collection", "bundle"]
)
def test_missing_saved_custody_cannot_become_a_zero_call_success(field: str) -> None:
    value = case()
    if field == "candidate":
        source = replace(value.source, candidate=None)
    elif field == "prior_receipts":
        source = replace(value.source, prior_receipts=None)
    elif field == "collection":
        source = replace(value.source, collection=None)
    else:
        assert field == "bundle"
        source = replace(value.source, bundle=None)
    value = replace(value, source=source)
    with pytest.raises(ValueError):
        value.bind()


@pytest.mark.parametrize("field", ["operation_id", "content_sha256"])
def test_phase_reference_must_match_the_saved_collection(field: str) -> None:
    value = case()
    cp = value.checkpoint.model_dump()
    cp["completed"][2]["reference"][field] = (
        UUID(int=901) if field == "operation_id" else "f" * 64
    )
    value = replace(value, checkpoint=ProductJobCheckpoint.model_validate(cp))
    with pytest.raises(ValueError, match="exact completed B receipt"):
        value.bind()


@pytest.mark.parametrize("stage", ["news_research", "strategic_synthesis"])
def test_later_model_dispatch_cannot_reopen_commercial_phase(stage: str) -> None:
    value = case()
    # A contradicted persisted journal remains a hard stop, not source failure.
    attempt = value.source.attempt.model_copy(
        update={
            "stages": tuple(
                s.model_copy(update={"state": "dispatched"}) if s.stage == stage else s
                for s in value.source.attempt.stages
            )
        }
    )
    value = replace(value, source=replace(value.source, attempt=attempt))
    with pytest.raises(ValueError, match="current and untouched"):
        value.bind()


def test_missing_session_and_expiry_cannot_renew_the_phase() -> None:
    value = case()
    with pytest.raises(SessionAuthorizationRequired):
        replace(value, authorization=None).bind()
    assert value.checkpoint.current
    with pytest.raises(ValueError, match="current and untouched"):
        value.bind(value.checkpoint.current.deadline_at)


def failed_discovery(value: Case) -> Case:
    """A completed B publication with no successful discovery or added profiles."""
    source = value.source
    assert source.bundle and source.collection and source.prior_receipts
    prior = tuple(
        CollectionReceipt.model_validate(
            {
                **r.model_dump(),
                "observation": {**r.observation.model_dump(), "status_code": 503},
            }
        )
        if r.call.stage == "games" and r.observation is not None
        else r
        for r in source.prior_receipts
    )
    candidate, expanded = append_candidate_receipts(
        source.execution,
        context(),
        source.execution.policy,
        source.target,
        prior,
        None,
        now=READY,
    )
    bundle = CompetitionBundle.model_validate(
        {
            **source.bundle.model_dump(),
            "discovery": None,
            "decisions": (),
            "profiles": (),
            "news_identities": (),
        }
    )
    rows = tuple(
        CollectionReceipt(call=r.call, state="released")
        if r.call.stage == "history"
        else r
        for r in expanded
    )
    collection = AutomaticCollectionRun.model_validate(
        {
            **source.collection.model_dump(),
            "plan": candidate.plan,
            "binding_sha256": candidate.sha256,
            "collection_receipts": rows,
            "bundle_sha256": bundle.sha256,
        }
    )
    value = replace(
        value,
        source=replace(
            source,
            candidate=candidate,
            prior_receipts=prior,
            discovery=None,
            collection=collection,
            bundle=bundle,
        ),
    )
    return republish(value, bundle.model_dump())


def test_failed_discovery_keeps_original_and_records_no_comparison_calls() -> None:
    value = failed_discovery(case())
    result = value.bind()
    assert result.discovery_unavailable and result.subjects == ()
    assert value.source.attempt.original
    assert result.original_sha256 == value.source.attempt.original.content_sha256


@pytest.mark.parametrize(
    "languages,play,version",
    [
        (False, False, "strategy_evidence_v3"),
        (True, False, "strategy_evidence_v6"),
        (True, True, "strategy_evidence_v7"),
    ],
)
def test_commercial_comparison_uses_exact_selected_language_custody(
    languages: bool,
    play: bool,
    version: str,
) -> None:
    value = case(languages=languages, play=play)
    result = value.bind()
    source = value.source
    assert source.candidate and source.candidate.plan and source.bundle
    assert source.candidate.plan.supports_language_profile is languages
    assert source.candidate.plan.supports_play_structure is play
    assert source.bundle.schema_version == version
    assert result.collection_binding_sha256 == source.candidate.sha256
    assert result.bundle_sha256 == source.bundle.sha256
    assert result.subjects and result.maximum_calls == 3


@pytest.mark.parametrize("languages", [False, True])
def test_mutated_projection_clock_is_not_an_accepted_preview(
    languages: bool,
) -> None:
    value = case(languages=languages).bind()
    data = value.model_dump()
    data["subjects"][0]["collection"]["deadline_at"] += timedelta(seconds=1)
    with pytest.raises(ValueError):
        AutomaticGamalyticComparisons.model_validate(data)

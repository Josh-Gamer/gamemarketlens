"""B-to-C exact custody, original-only distinction and protected capture."""

from __future__ import annotations

from copy import deepcopy
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    automatic_candidate_decision,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.sources.igdb_news_identity import (
    NewsIdentityContent,
    RetainedNewsIdentity,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.automatic_news_input import read_document
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_news_binding import READY, initial, saved
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, context, target
    from test_news_competitor_binding import prepared
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_news_binding import READY, initial, saved
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import compile, context, target
    from tests.unit.test_news_competitor_binding import prepared
    from tests.unit.test_strategy_core import NOW


def document(*, owner: int = 1, original_only: bool = False) -> dict[str, Any]:
    execution, raw, supplied = prepared(owner=owner, version=7)
    if original_only:
        policy = news_policy(version="uniform-research-policy-v7").model_dump()
        policy.update(
            profile_permission=None,
            history_permission=None,
            source_charge=None,
            maximum_comparisons=0,
        )
        policy["news"]["maximum_subjects"] = 1
        execution = compile(news_policy(**policy), owner=owner)
    first = target(execution, raw)
    result: dict[str, Any] = dict(
        execution=canonical(execution).hex(),
        attempt=saved(execution, raw).model_dump(mode="json"),
        original=raw.hex(),
        target=canonical(first).hex(),
        run_id=str(UUID(int=900)),
        candidate=None,
        prior_receipts=None,
        discovery=None,
        collection=None,
        bundle=None,
    )
    if original_only:
        return result
    prior, discovery = initial(execution, raw)
    assert discovery is not None
    candidate, _ = append_candidate_receipts(
        execution, context(owner), execution.policy, first, prior, discovery, now=READY
    )
    assert candidate.plan
    identities = supplied["competitor_identities"]
    # The target uses the root's verified Steam identity; its extra IGDB fields
    # remain retained with the bundle but never become another C subject.
    content = NewsIdentityContent(
        profile_sha256=discovery.content_sha256,
        igdb_id=discovery.content.profile.source_game_id,
        field_state="not_returned",
        external_games=(),
    )
    target_identity = RetainedNewsIdentity(
        profile=discovery,
        content=content,
        content_sha256=fingerprint(content.model_dump(mode="json")),
    )
    base = build_bundle(
        request_for((raw,), NOW),
        {first.original_report_id: raw},
        execution.model_plan.source_grants,
        now=READY,
    )
    bundle = CompetitionBundle(
        schema_version="strategy_evidence_v3",
        base=base,
        collected_at=READY,
        discovery=discovery,
        decisions=tuple(
            automatic_candidate_decision(discovery, i.profile) for i in identities
        ),
        profiles=tuple(i.profile for i in identities),
        histories=(),
        news_identities=(target_identity, *identities),
    )
    # History legitimately changes after candidate expansion. Never use the
    # final journal as the earlier prior_receipts snapshot.
    rows = tuple(
        CollectionReceipt(call=r.call, state="released")
        if r.call.stage == "history"
        else r
        for r in supplied["candidate_receipts"]
    )
    receipt = AutomaticCollectionRun(
        run_id=UUID(int=900),
        owner_user_id=execution.owner_user_id,
        report_id=first.original_report_id,
        binding_sha256=candidate.sha256,
        plan=candidate.plan,
        state="collected",
        collection_receipts=rows,
        created_at=NOW,
        updated_at=READY,
        closed_at=READY,
        deadline_at=NOW + timedelta(seconds=execution.budget.collection_seconds),
        bundle_sha256=bundle.sha256,
        automatic_budget=execution.budget,
    )
    result.update(
        candidate=canonical(candidate).hex(),
        prior_receipts=[r.model_dump(mode="json") for r in prior],
        discovery=canonical(discovery).hex(),
        collection=receipt.model_dump(mode="json"),
        bundle=canonical(bundle).hex(),
    )
    return result


def derive(value: dict[str, Any], *, owner: int = 1) -> AutomaticNewsBinding:
    captured = AutomaticNewsInput.capture(value)
    return captured.prepare(context(owner), captured.execution.policy, now=READY)


@pytest.mark.parametrize("owner", [1, 2, 100000])
@pytest.mark.parametrize("original_only", [False, True])
def test_recaptured_inputs_rebuild_without_collection_or_models(
    owner: int,
    original_only: bool,
) -> None:
    value = document(owner=owner, original_only=original_only)
    before = deepcopy(value)
    result = derive(value, owner=owner)
    assert result.plan is not None
    assert [s.request.steam_app_id for s in result.plan.sources] == (
        [1000] if original_only else [1000, 2101, 2102, 2103]
    )
    assert result.target_receipts_sha256 == fingerprint(value["prior_receipts"] or [])
    assert value == before


@pytest.mark.parametrize(
    "field", ["candidate", "prior_receipts", "collection", "bundle", "target"]
)
def test_missing_expected_b_cannot_fall_back_to_target_only(field: str) -> None:
    value = document()
    value[field] = None
    with pytest.raises((ValueError, TypeError)):
        derive(value)


def test_b_query_failure_preserves_the_independent_saved_steam_target() -> None:
    value = document()
    captured = AutomaticNewsInput.capture(value)
    assert captured.collection is not None and captured.bundle is not None
    assert captured.prior_receipts is not None
    prior = tuple(
        CollectionReceipt.model_validate(
            {
                **row.model_dump(),
                "observation": {
                    **row.observation.model_dump(),
                    "status_code": 503,
                },
            }
        )
        if row.call.stage == "games" and row.observation is not None
        else row
        for row in captured.prior_receipts
    )
    candidate, _ = append_candidate_receipts(
        captured.execution,
        context(),
        captured.execution.policy,
        captured.target,
        prior,
        None,
        now=READY,
    )
    bundle = CompetitionBundle(
        schema_version="strategy_evidence_v3",
        base=captured.bundle.base,
        collected_at=READY,
        discovery=None,
        decisions=(),
        profiles=(),
        histories=(),
        collection_limitations=("IGDB query returned an ordinary source failure.",),
        news_identities=(),
    )
    rows = tuple(
        CollectionReceipt(call=row.call, state="released")
        if row.call.stage == "history"
        else row
        for row in prior
    )
    receipt = AutomaticCollectionRun.model_validate(
        {
            **captured.collection.model_dump(),
            "plan": candidate.plan,
            "binding_sha256": candidate.sha256,
            "collection_receipts": rows,
            "bundle_sha256": bundle.sha256,
        }
    )
    value.update(
        candidate=canonical(candidate).hex(),
        discovery=None,
        prior_receipts=[row.model_dump(mode="json") for row in prior],
        collection=receipt.model_dump(mode="json"),
        bundle=canonical(bundle).hex(),
    )
    result = derive(value)
    assert result.plan is not None
    assert [row.request.steam_app_id for row in result.plan.sources] == [1000]
    assert result.candidate_receipts_sha256 == fingerprint(
        receipt.model_dump(mode="json")["collection_receipts"]
    )


def test_capture_rejects_an_original_above_the_existing_report_byte_limit() -> None:
    value = document(original_only=True)
    value["original"] = (b" " * 1_048_577).hex()
    with pytest.raises(ValueError, match="bytes unavailable"):
        AutomaticNewsInput.capture(value)


def test_final_receipts_cannot_impersonate_the_pre_expansion_journal() -> None:
    value = document()
    ids = {r["call"]["call_id"] for r in value["prior_receipts"]}
    value["prior_receipts"] = [
        r
        for r in value["collection"]["collection_receipts"]
        if r["call"]["call_id"] in ids
    ]
    with pytest.raises(ValueError, match="Target collection"):
        derive(value)


@pytest.mark.parametrize("case", ["run", "owner", "report", "closed", "future"])
def test_unrelated_or_unfinished_collection_is_rejected(case: str) -> None:
    value = document()
    if case == "run":
        value["run_id"] = str(UUID(int=901))
    elif case == "owner":
        value["collection"]["owner_user_id"] = str(UUID(int=99))
    elif case == "report":
        value["collection"]["report_id"] = "report-ffffffffffff"
    elif case == "closed":
        value["collection"].update(
            state="collecting", closed_at=None, bundle_sha256=None
        )
    else:
        value["collection"]["updated_at"] = (READY + timedelta(seconds=1)).isoformat()
    with pytest.raises(ValueError):
        derive(value)


@pytest.mark.parametrize("field", ["execution", "target", "candidate", "bundle"])
def test_noncanonical_or_changed_saved_bytes_cannot_keep_their_digest(
    field: str,
) -> None:
    value = document()
    value[field] += "20"  # Valid JSON with changed exact bytes.
    with pytest.raises(ValueError):
        derive(value)


@pytest.mark.parametrize("case", ["missing", "extra", "null", "bad-hex"])
def test_missing_fields_are_never_silently_zeroed(case: str) -> None:
    value = document()
    if case == "missing":
        del value["prior_receipts"]
    elif case == "extra":
        value["unknown"] = 0
    elif case == "null":
        value["attempt"] = None
    else:
        value["original"] = "not-hex"
    with pytest.raises(ValueError):
        derive(value)


def test_current_request_and_policy_are_rechecked_after_capture() -> None:
    value = AutomaticNewsInput.capture(document())
    with pytest.raises(ValueError):
        value.prepare(context(2), value.execution.policy, now=READY)
    with pytest.raises(ValueError):
        value.prepare(
            context(), value.execution.policy, now=value.execution.deadline_at
        )
    with pytest.raises(ValueError):
        value.prepare(
            context(),
            value.execution.policy.model_copy(update={"revision": 9}),
            now=READY,
        )


@pytest.mark.parametrize("denied", ["owner", "inactive", "session"])
def test_repository_preserves_existing_owner_and_authentication(denied: str) -> None:
    execution = AutomaticNewsInput.capture(document()).execution
    session = Mock(spec=Session)
    active = Mock(
        side_effect=ResearchCostUnavailable() if denied == "inactive" else None
    )
    repo = PostgresqlStrategyRepository(
        session, UUID(int=2) if denied == "owner" else execution.owner_user_id, active
    )
    with (
        patch(
            "game_market_intel.storage.postgresql.strategy.require_transaction_authorization",
            side_effect=SessionAuthorizationRequired(),
        ),
        patch(
            "game_market_intel.storage.postgresql.automatic_news_input.risk_command"
        ) as command,
        pytest.raises((ResearchCostUnavailable, SessionAuthorizationRequired)),
    ):
        repo.capture_automatic_news_input(execution)
    command.assert_not_called()
    session.commit.assert_not_called()


def test_read_capture_has_no_commit_and_uses_attempt_not_a_guessed_c_run() -> None:
    value = document()
    captured = AutomaticNewsInput.capture(value)
    session = Mock(spec=Session)
    with patch(
        "game_market_intel.storage.postgresql.automatic_news_input.risk_command",
        return_value=value,
    ) as command:
        result = read_document(session, captured.execution)
    assert result == value
    assert command.call_args.args[2] == dict(
        owner=captured.execution.owner_user_id,
        attempt=captured.execution.attempt_id,
        execution=captured.execution.sha256,
    )
    session.commit.assert_not_called()

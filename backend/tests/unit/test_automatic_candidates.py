"""Acknowledgement, replay and exact predecessor guards; no live source access."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from copy import deepcopy
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Literal
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    append_candidate_receipts,
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticCollectionInput,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_news_identity import IgdbNewsIdentityAdapter
from game_market_intel.storage.postgresql.automatic_candidate_install import (
    authority_body,
    publication_body,
    retirement_body,
)
from game_market_intel.storage.postgresql.automatic_candidates import (
    append_candidates,
    read_phase,
)
from game_market_intel.storage.postgresql.automatic_collection_schema import AUTHORITY
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH,
    RETIRE,
)
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_automatic_collection_transition import finished
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from test_continuing_research_policy import continuing
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_collection_transition import finished
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from tests.unit.test_continuing_research_policy import continuing
    from tests.unit.test_strategy_core import NOW


def prepared(
    mode: Literal["finite", "continuing", "news"] = "finite",
) -> tuple[
    AutomaticResearchPlan,
    AutomaticCollectionBinding,
    AutomaticCollectionRun,
    RetainedCompetitiveProfile,
    dict[str, Any],
]:
    selected = (
        news_policy(ongoing=True)
        if mode == "news"
        else (continuing() if mode == "continuing" else policy())
    )
    execution = compile(selected)
    initial = target(execution)
    assert initial.plan
    prior = AutomaticCollectionRun(
        run_id=UUID(int=10),
        owner_user_id=execution.owner_user_id,
        report_id=initial.original_report_id,
        binding_sha256=initial.sha256,
        plan=initial.plan,
        state="collecting",
        collection_receipts=finished(initial),
        created_at=NOW,
        updated_at=NOW,
        deadline_at=NOW + timedelta(seconds=execution.budget.collection_seconds),
        closed_at=None,
        bundle_sha256=None,
        automatic_budget=execution.budget,
    )
    source = discovery(initial)
    binding, rows = append_candidate_receipts(
        execution,
        context(),
        execution.policy,
        initial,
        prior.collection_receipts,
        source,
        now=NOW,
    )
    current = prior.model_copy(
        update=dict(
            binding_sha256=binding.sha256,
            plan=binding.plan,
            collection_receipts=rows,
        )
    )
    return (
        execution,
        initial,
        prior,
        source,
        dict(
            binding=binding.model_dump(mode="json"),
            receipt=current.model_dump(mode="json"),
        ),
    )


@pytest.mark.parametrize("action", ["register", "read", "append"])
@pytest.mark.parametrize("denied", ["owner", "session", "inactive"])
def test_repository_phase_operations_preserve_owner_session_and_scope(
    action: str,
    denied: str,
) -> None:
    execution, initial, prior, source, _ = prepared()
    session = Mock(spec=Session)
    active = Mock()
    if denied == "inactive":
        active.side_effect = ResearchCostUnavailable()
    repo = PostgresqlStrategyRepository(
        session, UUID(int=99) if denied == "owner" else execution.owner_user_id, active
    )
    with (
        patch(
            "game_market_intel.storage.postgresql.strategy."
            "require_transaction_authorization",
            side_effect=SessionAuthorizationRequired(),
        ) as authorization,
        patch(
            "game_market_intel.storage.postgresql.automatic_candidates.risk_command"
        ) as command,
        pytest.raises((ResearchCostUnavailable, SessionAuthorizationRequired)),
    ):
        if action == "register":
            repo.register_automatic_target(
                Mock(spec=AutomaticCollectionInput, execution=execution), prior.run_id
            )
        elif action == "read":
            repo.read_automatic_phase(execution, initial, prior.run_id)
        else:
            repo.append_automatic_phase(execution, initial, prior, source, now=NOW)
    command.assert_not_called()
    session.commit.assert_not_called()
    if denied != "session":
        authorization.assert_not_called()
        session.execute.assert_not_called()


@pytest.mark.parametrize("mode", ["finite", "continuing", "news"])
def test_append_and_read_do_not_commit_or_renew_the_execution(
    mode: Literal["finite", "continuing", "news"],
) -> None:
    execution, initial, prior, source, result = prepared(mode)
    session = Mock(spec=Session)
    with patch(
        "game_market_intel.storage.postgresql.automatic_candidates.risk_command",
        return_value=result,
    ) as command:
        phase = append_candidates(session, execution, initial, prior, source, now=NOW)
        values = command.call_args.args[2]
        assert values["target"] == initial.sha256
        assert values["run"] == prior.run_id
        assert source.content.sha256 == hashlib.sha256(values["source"]).hexdigest()
        assert len(values["requests"]) == len(phase.receipt.plan.profiles)
        adapter = (
            IgdbNewsIdentityAdapter()
            if mode == "news"
            else (IgdbCompetitiveProfileAdapter())
        )
        for use, request in zip(
            phase.receipt.plan.profiles, values["requests"], strict=True
        ):
            assert json.loads(request) == {
                "use": use.model_dump(mode="json"),
                "query": adapter.build_query(use.igdb_id),
            }
            calls = [
                row.call
                for row in phase.receipt.collection_receipts
                if row.call.call_id.startswith(f"igdb-{use.igdb_id}-")
            ]
            assert len(calls) == 4
            assert all(
                call.request_sha256 == hashlib.sha256(request).hexdigest()
                for call in calls
            )
        assert read_phase(session, execution, initial, prior.run_id) == phase
    assert phase.receipt.deadline_at == prior.deadline_at
    assert phase.receipt.automatic_budget == execution.budget
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


@pytest.mark.parametrize(
    "field,value",
    [
        ("owner_user_id", str(UUID(int=2))),
        ("run_id", str(UUID(int=99))),
        ("report_id", "report-ffffffffffff"),
        ("binding_sha256", "b" * 64),
    ],
)
def test_changed_receipt_is_not_a_phase_acknowledgement(field: str, value: str) -> None:
    execution, initial, prior, source, result = prepared()
    altered = deepcopy(result)
    altered["receipt"][field] = value
    with (
        patch(
            "game_market_intel.storage.postgresql.automatic_candidates.risk_command",
            return_value=altered,
        ),
        pytest.raises(ResearchCostUnavailable),
    ):
        append_candidates(
            Mock(spec=Session), execution, initial, prior, source, now=NOW
        )


def test_wrong_phase_parent_cannot_reconcile_a_lost_acknowledgement() -> None:
    execution, initial, prior, _, result = prepared()
    result["binding"]["parent_sha256"] = "f" * 64
    with (
        patch(
            "game_market_intel.storage.postgresql.automatic_candidates.risk_command",
            return_value=result,
        ),
        pytest.raises(ResearchCostUnavailable),
    ):
        read_phase(Mock(spec=Session), execution, initial, prior.run_id)


@pytest.mark.parametrize(
    "transform,source",
    [
        (authority_body, AUTHORITY),
        (publication_body, PUBLISH),
        (retirement_body, RETIRE),
    ],
    ids=["authority", "publication", "retirement"],
)
def test_component_requires_exact_predecessor_and_cannot_install_twice(
    transform: Callable[[str], str], source: str
) -> None:
    revised = transform(source)
    with pytest.raises(ValueError):
        transform(revised)
    with pytest.raises(ValueError):
        transform("unrecognized predecessor")

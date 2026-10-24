"""Owned known-journal capture and final validation; mocked SQL is not native proof."""

from dataclasses import replace
from typing import TYPE_CHECKING, Literal
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)

if TYPE_CHECKING:
    from test_news_collection_storage import changed
    from test_saved_news import Fixture, fixture
    from test_saved_news_projection import retained
else:
    from tests.unit.test_news_collection_storage import changed
    from tests.unit.test_saved_news import Fixture, fixture
    from tests.unit.test_saved_news_projection import retained

JOURNAL_READ = (
    "game_market_intel.storage.postgresql.news_projection."
    "PostgresqlNewsCollectionRepository.read"
)


def known(case: Fixture) -> NewsCollectionRun:
    from datetime import timedelta

    value = case.value
    binding = value.binding
    return NewsCollectionRun(
        run_id=UUID(int=703),
        owner_user_id=value.owner_user_id,
        attempt_id=value.attempt_id,
        request_sha256=value.request_sha256,
        report_id=value.original.report_id,
        original_sha256=value.original.content_sha256,
        execution_sha256=binding.execution_sha256,
        binding_sha256=binding.sha256,
        binding=binding,
        collection_receipts=value.collection,
        state="known",
        revision=12,
        created_at=binding.created_at,
        updated_at=value.completed_at,
        source_deadline_at=binding.created_at
        + timedelta(seconds=binding.plan.collection_seconds if binding.plan else 0),
        closed_at=value.completed_at,
    )


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
@pytest.mark.parametrize("source_failure", [False, True])
def test_capture_binds_complete_known_inventory_and_final_outcome(
    kind: Literal["reviewed", "empty", "identity"], source_failure: bool
) -> None:
    if kind == "identity":
        source_failure = False
    case = fixture(kind, source_failure=source_failure)
    expected = known(case)
    captures = retained(case) if expected.binding.plan else ()
    session, active = Mock(spec=Session), Mock()
    session.execute.return_value.scalar_one.side_effect = [
        canonical(value) for value in captures
    ]
    repo = PostgresqlNewsProjectionRepository(session, expected.owner_user_id, active)
    with patch(JOURNAL_READ, return_value=expected) as read:
        actual = repo.capture_known(expected)
    assert actual == captures
    assert read.call_count == 2
    assert session.execute.call_count == len(captures)
    assert (
        case.value.validate_creation(
            case.canonical, replace(case.evidence, projections=actual)
        )
        == case.seal()
    )
    if source_failure:
        # The failed first source is not fetched or replaced with an empty row.
        assert session.execute.call_args.args[1]["index"] == 1
    session.commit.assert_not_called()
    active.assert_not_called()


@pytest.mark.parametrize("state", ["collecting", "failed", "foreign"])
def test_nonterminal_or_unowned_capture_cannot_query_projections(state: str) -> None:
    expected = known(fixture())
    if state != "foreign":
        expected = changed(
            expected,
            state=state,
            closed_at=None if state == "collecting" else expected.closed_at,
        )
    session = Mock(spec=Session)
    owner = UUID(int=55) if state == "foreign" else expected.owner_user_id
    repo = PostgresqlNewsProjectionRepository(session, owner, Mock())
    with patch(JOURNAL_READ) as read, pytest.raises(ResearchCostUnavailable):
        repo.capture_known(expected)
    read.assert_not_called()
    session.execute.assert_not_called()


@pytest.mark.parametrize("change", ["before", "after", "missing", "bytes", "future"])
def test_mixed_or_missing_readback_never_becomes_absence(change: str) -> None:
    case = fixture()
    expected = known(case)
    saved = retained(case)[0]
    session = Mock(spec=Session)
    if change == "missing":
        payload = b""
    else:
        data = saved.model_dump()
        if change == "bytes":
            data["response_bytes"] += 1
        elif change == "future":
            data["retrieved_at"] = expected.updated_at
        payload = canonical(RetainedNewsProjection.model_validate(data))
    session.execute.return_value.scalar_one.return_value = payload
    changed_journal = changed(expected, revision=expected.revision + 1)
    reads = (
        [changed_journal]
        if change == "before"
        else [expected, changed_journal if change == "after" else expected]
    )
    repo = PostgresqlNewsProjectionRepository(session, expected.owner_user_id, Mock())
    with patch(JOURNAL_READ, side_effect=reads):
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            repo.capture_known(expected)
    session.commit.assert_not_called()

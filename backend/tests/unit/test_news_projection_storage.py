"""Application adapter binding checks; native SQL acceptance is separate."""

import json
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.sources.steam_news import SteamNewsSnapshot
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)

if TYPE_CHECKING:
    from test_news_collection_completion import observed
    from test_news_collection_storage import changed, journal
else:
    from tests.unit.test_news_collection_completion import observed
    from tests.unit.test_news_collection_storage import changed, journal


def prepared() -> tuple[
    PostgresqlNewsProjectionRepository,
    Mock,
    Mock,
    NewsCollectionRun,
    NewsCollectionRun,
    SteamNewsSnapshot,
]:
    case, run = journal()
    assert run.binding.plan is not None
    source = run.binding.plan.sources[0]
    snapshot = case.evidence.projections[0]
    assert isinstance(snapshot, SteamNewsSnapshot)
    at = snapshot.retrieved_at
    prior = observed(source, size=snapshot.response_bytes).advance("settled", at)
    before = changed(run, collection_receipts=(prior,), revision=4, updated_at=at)
    retained = RetainedNewsProjection.capture(source, snapshot, now=at)
    after = changed(
        before,
        collection_receipts=(retained.classify(prior, source, now=at),),
        revision=5,
    )
    session, active = Mock(spec=Session), Mock()
    session.execute.return_value.scalar_one.return_value = after.model_dump(mode="json")
    repository = PostgresqlNewsProjectionRepository(session, run.owner_user_id, active)
    return repository, session, active, before, after, snapshot


def test_publication_binds_exact_owner_revision_and_projection() -> None:
    repo, session, active, before, after, snapshot = prepared()
    assert repo.publish(before, 0, snapshot) == after
    active.assert_called_once()
    args = session.execute.call_args.args[1]
    assert args == dict(
        owner=before.owner_user_id,
        run=before.run_id,
        binding=before.binding_sha256,
        revision=4,
        index=0,
        payload=canonical(snapshot),
    )
    session.commit.assert_not_called()
    assert repo.publish(after, 0, snapshot) == after


@pytest.mark.parametrize("change", ["owner", "index", "boolean", "unsettled"])
def test_invalid_bound_input_never_reaches_sql(change: str) -> None:
    repo, session, _, before, _, snapshot = prepared()
    index = 0
    if change == "owner":
        repo = PostgresqlNewsProjectionRepository(session, uuid4(), Mock())
    elif change == "index":
        index = 6
    elif change == "boolean":
        index = True
    else:
        receipt = before.collection_receipts[0]
        receipt = receipt.model_copy(
            update={"state": "returned", "spent_usd_nano": None}
        )
        before = changed(before, collection_receipts=(receipt,))
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        repo.publish(before, index, snapshot)
    session.execute.assert_not_called()


@pytest.mark.parametrize("field", ["revision", "timestamp", "request"])
def test_changed_sql_result_is_not_accepted(field: str) -> None:
    repo, session, _, before, after, snapshot = prepared()
    data = after.model_dump(mode="json")
    if field == "revision":
        data["revision"] += 1
    elif field == "timestamp":
        data["updated_at"] = (after.updated_at - timedelta(seconds=1)).isoformat()
    else:
        data["request_sha256"] = "0" * 64
    session.execute.return_value.scalar_one.return_value = data
    with pytest.raises((ValueError, ResearchCostUnavailable)):
        repo.publish(before, 0, snapshot)
    session.commit.assert_not_called()


@pytest.mark.parametrize("change", ["none", "request", "missing"])
def test_saved_read_checks_the_owned_source_seal(change: str) -> None:
    repo, session, _, _, after, snapshot = prepared()
    assert after.binding.plan is not None
    source = after.binding.plan.sources[0]
    retained = RetainedNewsProjection.capture(source, snapshot, now=after.updated_at)
    data = retained.model_dump(mode="json")
    if change == "request":
        data["source_sha256"] = "0" * 64
    if change == "missing":
        payload = b""
    else:
        payload = canonical(
            RetainedNewsProjection.model_validate_json(json.dumps(data))
        )
    session.execute.return_value.scalar_one.return_value = payload
    target = (
        "game_market_intel.storage.postgresql.news_projection."
        "PostgresqlNewsCollectionRepository.read"
    )
    with patch(target, return_value=after):
        if change == "none":
            assert repo.read(after.report_id, after.run_id, 0) == retained
        else:
            with pytest.raises((ValueError, ResearchCostUnavailable)):
                repo.read(after.report_id, after.run_id, 0)
    session.commit.assert_not_called()

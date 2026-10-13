"""Source publication worker boundaries, without SQL or provider network claims."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_competition_accounting import Transactions
    from test_competition_collection_payload import prepared
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_accounting import Transactions
    from tests.unit.test_competition_collection_payload import prepared
    from tests.unit.test_strategy_core import NOW


class Publications(Transactions):
    def __init__(self) -> None:
        super().__init__()
        self.bundle, self.current, self.originals = prepared()
        self.proof = replace(self.proof, owner=self.current.owner_user_id)
        self.operation = replace(
            self.operation,
            operation_id=self.current.run_id,
            owner=self.current.owner_user_id,
            policy=self.current.plan.model_plan.cost,
            authorization=self.proof,
        )
        self.payload: bytes | None = None
        self.strategy.publish_collection.side_effect = self.publish

    def publish(
        self, expected: CompetitionCollectionRun, payload: bytes
    ) -> CompetitionCollectionRun:
        assert self.open and not completing_only()
        assert expected == self.current
        self.actions.append(("publish", completing_only(), threading.get_ident()))
        self.payload = payload
        self.pending = CompetitionCollectionRun.model_validate_json(
            self.current.model_copy(
                update={
                    "state": "collected",
                    "bundle_sha256": hashlib.sha256(payload).hexdigest(),
                    "closed_at": NOW,
                    "updated_at": NOW,
                }
            ).model_dump_json()
        )
        return self.pending

    async def save(self) -> CompetitionCollectionRun:
        return await self.adapter().publish(
            self.bundle,
            expected_base=self.bundle.base,
            originals=self.originals,
            clock=lambda: NOW,
        )


def test_validation_is_detached_and_publish_rechecks_business_authority() -> None:
    async def run() -> None:
        db = Publications()
        loop_thread = threading.get_ident()
        validated: list[int] = []

        def validate(*args: object, **kwargs: object) -> bytes:
            assert not db.open
            validated.append(threading.get_ident())
            return collection_payload(
                db.bundle,
                db.current,
                expected_base=db.bundle.base,
                originals=db.originals,
                now=NOW,
            )

        with patch(
            "game_market_intel.services.competition_accounting.collection_payload",
            side_effect=validate,
        ):
            saved = await db.save()
        assert validated and validated[0] != loop_thread
        assert all(row[2] != loop_thread for row in db.actions)
        assert [row[:2] for row in db.actions] == [
            ("inspect", True),
            ("publish", False),
        ]
        assert saved == db.current and saved.state == "collected"
        assert db.commits == 1 and db.rollbacks == 1 and not db.open
        assert db.payload is not None and saved.bundle_sha256 == db.bundle.sha256
        db.strategy.command.assert_not_called()
        db.daily_products.reserve.assert_not_called()
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


def test_unknown_commit_is_preserved_without_replay_or_failure_close() -> None:
    async def run() -> None:
        db = Publications()
        db.fail_commit = True
        with pytest.raises(ResearchCostUncertain):
            await db.save()
        assert db.current.state == "collected"
        assert db.commits == 1 and not db.open
        assert [row[0] for row in db.actions] == ["inspect", "publish"]

    asyncio.run(run())


def test_repeated_cancellation_drains_the_only_publish_commit() -> None:
    async def run() -> None:
        db = Publications()
        loop = asyncio.get_running_loop()
        entered = asyncio.Event()
        release = threading.Event()

        def hold() -> None:
            loop.call_soon_threadsafe(entered.set)
            assert release.wait(5), "Test did not release its committing worker."

        db.before_commit = hold
        task = asyncio.create_task(db.save())
        try:
            await asyncio.wait_for(entered.wait(), 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert db.open and not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert db.current.state == "collected" and db.commits == 1 and not db.open
        assert [row[0] for row in db.actions] == ["inspect", "publish"]

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["changed_original", "closed_run", "revoked"])
def test_failed_preflight_never_enters_publication(failure: str) -> None:
    async def run() -> None:
        db = Publications()
        if failure == "changed_original":
            db.originals[db.current.report_id] = b"changed"
        elif failure == "closed_run":
            db.current = db.current.model_copy(
                update={"state": "failed", "closed_at": NOW}
            )
        else:
            db.allowed = False
        with pytest.raises((ValueError, ResearchCostUnavailable)):
            await db.save()
        db.strategy.publish_collection.assert_not_called()
        assert db.commits == 0 and not db.open

    asyncio.run(run())


def test_revocation_after_detached_validation_prevents_commit() -> None:
    async def run() -> None:
        db = Publications()
        payload = collection_payload(
            db.bundle,
            db.current,
            expected_base=db.bundle.base,
            originals=db.originals,
            now=NOW,
        )

        def revoked(*args: object, **kwargs: object) -> bytes:
            db.allowed = False
            return payload

        with patch(
            "game_market_intel.services.competition_accounting.collection_payload",
            side_effect=revoked,
        ):
            with pytest.raises(ResearchCostUnavailable):
                await db.save()
        db.strategy.publish_collection.assert_not_called()
        assert db.commits == 0 and not db.open

    asyncio.run(run())


@pytest.mark.parametrize(
    "change", ["owner", "binding", "report", "hash", "deadline", "receipts", "auth"]
)
def test_repository_rejects_a_different_publication_receipt(change: str) -> None:
    db = Publications()
    payload = b"canonical synthetic bytes"
    saved = db.current.model_copy(
        update={
            "state": "collected",
            "bundle_sha256": hashlib.sha256(payload).hexdigest(),
            "closed_at": NOW,
            "updated_at": NOW,
        }
    )
    result = saved.model_dump(mode="json")
    if change == "owner":
        result["owner_user_id"] = str(type(db.current.owner_user_id)(int=999))
        result["plan"]["model_plan"]["owner_user_id"] = result["owner_user_id"]
    elif change == "binding":
        result["binding_sha256"] = "d" * 64
    elif change == "report":
        result["report_id"] = "report-" + "d" * 12
    elif change == "hash":
        result["bundle_sha256"] = "d" * 64
    elif change == "deadline":
        result["deadline_at"] = (
            db.current.deadline_at - timedelta(seconds=1)
        ).isoformat()
    elif change == "receipts":
        result["collection_receipts"][0]["observation"]["elapsed_ms"] = 2
    else:
        result = {"outcome": "authentication_required"}
    repository = PostgresqlStrategyRepository(
        Mock(spec=Session), db.current.owner_user_id, lambda: None
    )
    with patch(
        "game_market_intel.storage.postgresql.strategy.risk_command",
        return_value=result,
    ):
        with pytest.raises((ResearchCostUnavailable, SessionAuthorizationRequired)):
            repository.publish_collection(db.current, payload)


def test_repository_passes_exact_observed_receipts_without_committing() -> None:
    db = Publications()
    payload = db.bundle.model_dump_json().encode()
    saved = db.current.model_copy(
        update={
            "state": "collected",
            "bundle_sha256": hashlib.sha256(payload).hexdigest(),
            "closed_at": NOW,
            "updated_at": NOW,
        }
    )
    session = Mock(spec=Session)
    repository = PostgresqlStrategyRepository(
        session, db.current.owner_user_id, lambda: None
    )
    with patch(
        "game_market_intel.storage.postgresql.strategy.risk_command",
        return_value=saved.model_dump(mode="json"),
    ) as command:
        assert repository.publish_collection(db.current, payload) == saved
    assert command.call_args.args[2]["payload"] == payload
    session.commit.assert_not_called()

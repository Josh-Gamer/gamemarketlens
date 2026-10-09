"""Actual async worker/UoW/permit composition on the isolated source database."""

import asyncio
from functools import partial
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.services.durable_source_scheduler import (
    DurableSourceScheduler,
    current_source_turn,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceWork
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.source_queue import PostgresqlSourceQueue
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs):
    admin, runtime, *_, owners = resources
    owner, proof = owners[0], proofs[0]
    operation, request = uuid4(), uuid4()
    with admin.begin() as c:
        trial = c.scalar(
            text(
                "SELECT trial_id FROM gmi.research_trial_sources "
                "WHERE account_reference='synthetic:source-fence' AND provider='igdb'"
            )
        )
        assert trial is not None
        c.execute(
            text(
                "INSERT INTO gmi.research_trial_discovery_runs(operation_id,trial_id,"
                "owner_user_id,session_id,credential_digest) "
                "VALUES(:op,:trial,:owner,:session,:digest)"
            ),
            dict(
                op=operation,
                trial=trial,
                owner=owner,
                session=proof.session,
                digest=proof.credential_digest,
            ),
        )
    before = snapshot_data(admin)

    def factory(account):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=account
        )

    queue = PostgresqlSourceQueue(factory)
    admission = ResearchTrialAdmission(factory, trial)
    executor = BffWorkerExecutor()
    scheduler = DurableSourceScheduler(queue.command, executor)
    gate = SourceAcquisitionGate(scheduler=scheduler)
    permit_ids = set()
    stages = (("token", 8192), ("validate", 8192), ("games", 524288), ("revoke", 1024))

    async def run():
        item = SourceWork(
            owner,
            request,
            "igdb",
            "search",
            asyncio.get_running_loop().time() + 120,
            24,
            operation=operation,
        )
        with authorization_scope(proof):
            async with gate.provider(item):
                for key, cap in stages:
                    gate.require_dispatch(owner, "igdb", requests=(request,))
                    permit = uuid4()
                    permit_ids.add(str(permit))
                    result = await executor.run(
                        partial(
                            admission.discovery,
                            owner,
                            operation,
                            "permit",
                            permit=permit,
                            key=key,
                            maximum_bytes=cap,
                        )
                    )
                    assert result["outcome"] == "permitted"
                    # Zero-byte synthetic observation, no supplier HTTP at all.
                    assert await executor.run(
                        partial(
                            admission.discovery,
                            owner,
                            operation,
                            "observe",
                            permit=permit,
                            maximum_bytes=0,
                        )
                    ) == {"outcome": "completed"}
                assert await executor.run(
                    partial(
                        admission.discovery, owner, operation, "close", failed=False
                    )
                ) == {"outcome": "completed"}
            assert current_source_turn(owner) is None

    asyncio.run(run())
    after = snapshot_data(admin)
    changing = {
        "source_schedule_control",
        "source_schedule_owners",
        "source_turns",
        "research_trial_discovery_runs",
        "research_trial_discovery",
        "research_trial_sources",
    }
    assert {k: v for k, v in after.items() if k not in changing} == {
        k: v for k, v in before.items() if k not in changing
    }
    for prior in before["research_trial_discovery_runs"]:
        actual = next(
            r
            for r in after["research_trial_discovery_runs"]
            if r["operation_id"] == prior["operation_id"]
        )
        expected = dict(prior)
        if str(prior["operation_id"]) == str(operation):
            expected["closed"] = True
        assert actual == expected
    assert all(
        row in after["research_trial_discovery"]
        for row in before["research_trial_discovery"]
    )
    added = [
        row
        for row in after["research_trial_discovery"]
        if row not in before["research_trial_discovery"]
    ]
    assert {str(row["permit_id"]) for row in added} == permit_ids
    assert all(row["completed"] and row["response_observed"] for row in added)
    for prior in before["research_trial_sources"]:
        actual = next(
            r
            for r in after["research_trial_sources"]
            if (r["trial_id"], r["provider"]) == (prior["trial_id"], prior["provider"])
        )
        expected = dict(prior)
        if str(prior["trial_id"]) == str(trial) and prior["provider"] == "igdb":
            expected["requests_occupied"] += 4
            expected["bytes_occupied"] += sum(cap for _, cap in stages)
        assert actual == expected
    with admin.connect() as c:
        assert (
            c.scalar(
                text("SELECT state FROM gmi.source_turns WHERE request_id=:r"),
                {"r": request},
            )
            == "finished"
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.source_turns "
                    "WHERE state IN ('waiting','running')"
                )
            )
            == 0
        )
    return ["async_worker_uow_exact_permits_cleanup_and_preserved_source_occupations"]

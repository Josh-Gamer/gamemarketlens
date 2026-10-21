"""Cancellation and cost-conservation with real restricted PostgreSQL calls."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql.product_job_schema import TABLES
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_schema_cases import rejected

CANCEL = text("SELECT gmi.cancel_product_job(:owner,:request)")


def verify(resources, proofs):
    admin, runtime, *_rest, owners = resources
    before = snapshot_data(admin)
    with admin.connect() as c:
        active = {
            owner: request
            for owner, request in c.execute(
                text(
                    "SELECT owner_user_id,request_id FROM gmi.product_jobs "
                    "WHERE closed_at IS NULL"
                )
            )
        }
    assert set(active) == set(owners)
    with transaction(runtime, proofs[0]) as s:
        assert (
            s.scalar(CANCEL, dict(owner=owners[0], request=active[owners[1]])) is None
        )
        rejected(
            s, str(CANCEL), dict(owner=owners[1], request=active[owners[1]]), "P0001"
        )
        assert s.scalar(CANCEL, dict(owner=owners[0], request=uuid4())) is None
    with transaction(runtime, proofs[1]) as s:
        waiting = s.scalar(CANCEL, dict(owner=owners[1], request=active[owners[1]]))
        assert waiting["state"] == "cancelled"
        assert waiting["execution_started_at"] is None
        assert waiting["closed_at"] is not None
        assert waiting["cancellation_requested_at"] == waiting["closed_at"]
        assert (
            s.scalar(CANCEL, dict(owner=owners[1], request=active[owners[1]]))
            == waiting
        )

    barrier = Barrier(2)

    def cancel_same_job():
        with transaction(runtime, proofs[0]) as s:
            barrier.wait(timeout=10)
            return s.scalar(CANCEL, dict(owner=owners[0], request=active[owners[0]]))

    # Two real restricted connections race; only one transition/event may commit.
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(cancel_same_job) for _ in range(2)]
        results = [future.result(timeout=15) for future in futures]
    assert results[0] == results[1]
    assert results[0]["state"] == "recovering"
    assert results[0]["closed_at"] is None
    assert results[0]["cancellation_requested_at"] is not None
    after = snapshot_data(admin)
    assert all(
        after[name] == rows for name, rows in before.items() if name not in TABLES
    )
    with admin.connect() as c:
        waiting_row = (
            c.execute(
                text("SELECT * FROM gmi.product_jobs WHERE request_id=:request"),
                dict(request=active[owners[1]]),
            )
            .mappings()
            .one()
        )
        assert not waiting_row["reservation_pending"]
        assert waiting_row["command_content"] is None
        assert waiting_row["quote_content"] is None
        assert waiting_row["credential_digest"] is None
        running_row = (
            c.execute(
                text("SELECT * FROM gmi.product_jobs WHERE request_id=:request"),
                dict(request=active[owners[0]]),
            )
            .mappings()
            .one()
        )
        assert running_row["worker_id"] is None
        assert running_row["fence"] == 4
        assert running_row["command_content"] is not None
        assert running_row["quote_content"] is not None
        assert running_row["credential_digest"] is not None
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:request AND action='cancel_requested'"
                ),
                dict(request=active[owners[0]]),
            )
            == 1
        )
    return [
        "queued cancellation purges input and only releases its unused queue hold",
        "parallel cancellation commits one fence/event; running work stays recovering",
        "all preexisting fee, slot, attempt, account and saved-report rows unchanged",
    ]

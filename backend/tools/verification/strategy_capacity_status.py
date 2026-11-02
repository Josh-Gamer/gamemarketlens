"""One deliberate status-read lock conflict; preserve the accepted request."""

from contextlib import contextmanager
from unittest.mock import patch

import httpx
from sqlalchemy import text

from tools.verification.commercial_product_pipeline import save
from tools.verification.opencritic_pg_flow import GENERATE


@contextmanager
def status_read_conflict(admin, owner, output, *, enabled=False):
    original = httpx.AsyncClient.post
    receipt = {}
    injected = False

    def snapshot(identity):
        with admin.connect() as connection:
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            job = connection.execute(
                text(
                    "SELECT state,fence,worker_id,report_id,reservation_pending,"
                    "reserved_units FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                dict(owner=owner, request=identity),
            ).one()
            attempts = connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                dict(owner=owner, request=identity),
            )
            # Acceptance holds risk in the queue row. The daily attempt is
            # created only when execution starts; assert absence explicitly.
            assert type(attempts) is int and attempts == 0
            return dict(job=list(job), attempt_rows=attempts)

    async def post(client, url, **kwargs):
        nonlocal injected
        response = await original(client, url, **kwargs)
        if not enabled or injected or str(url) != GENERATE:
            return response
        assert response.status_code == 202
        injected = True
        accepted = response.json()["data"]
        identity = accepted["request_id"]
        path = "/api/v1/research-products/" + identity
        before = snapshot(identity)
        assert before["job"][:5] == ["queued", 0, None, None, True]
        assert type(before["job"][5]) is int and before["job"][5] > 0
        receipt.update(request_id=identity, before=before)
        with admin.connect() as blocker:
            blocker.exec_driver_sql("SET LOCAL lock_timeout='2s'")
            blocker.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            blocker.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
                dict(owner=owner),
            )
            try:
                failed = await client.get(path, headers=kwargs["headers"])
                receipt.update(status=failed.status_code, failure=failed.json())
                assert failed.status_code == 503
                assert "set-cookie" not in failed.headers
            finally:
                blocker.rollback()
        after = snapshot(identity)
        receipt["after"] = after
        assert after == before
        recovered = await client.get(path, headers=kwargs["headers"])
        receipt.update(recovered_status=recovered.status_code)
        assert recovered.status_code == 202
        assert recovered.json()["data"] == accepted
        assert snapshot(identity) == before
        receipt["same_task_recovered_without_mutation"] = True
        return response

    try:
        with patch.object(httpx.AsyncClient, "post", post):
            yield
        if enabled:
            assert injected
    finally:
        if enabled:
            save(output, "status-lock-recovery.json", receipt)

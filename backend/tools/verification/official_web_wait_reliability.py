"""Verify both finite workers around the accounting handoff, without new authority."""

from datetime import datetime

from sqlalchemy import text

from tools.verification.commercial_product_pipeline import save


def verify_handoff_lease(
    admin, owner, output, renewals, *, injected, verification_refresh=False
):
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        job = dict(
            connection.execute(
                text(
                    "SELECT request_id,state,fence,worker_id,lease_expires_at,"
                    "reservation_pending,closed_at FROM gmi.product_jobs "
                    "WHERE owner_user_id=:owner"
                ),
                dict(owner=owner),
            )
            .mappings()
            .one()
        )
        events = [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT action,state,reason,occurred_at "
                    "FROM gmi.product_job_events "
                    "WHERE owner_user_id=:owner AND request_id=:request "
                    "ORDER BY occurred_at,event_id"
                ),
                dict(owner=owner, request=job["request_id"]),
            ).mappings()
        ]
        wait = dict(
            connection.execute(
                text(
                    "SELECT original_worker_id,original_fence,opened_at,closed_at,"
                    "close_reason FROM gmi.official_web_accounting_waits "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                dict(owner=owner, request=job["request_id"]),
            )
            .mappings()
            .one()
        )
    save(output, "wait-lease-independent.json", dict(job=job, events=events, wait=wait))
    assert job["state"] == "completed" and job["fence"] == 4
    assert job["worker_id"] is None and job["lease_expires_at"] is None
    assert job["reservation_pending"] is False and wait["original_fence"] == 1
    assert wait["close_reason"] == "ready"
    lifecycle = [row for row in events if row["action"] != "phase"]
    refresh_actions = ["awaiting_auth", "reauthorized"] if verification_refresh else []
    assert [row["action"] for row in lifecycle] == [
        "accepted",
        "claimed",
        "recovering",
        *refresh_actions,
        "claimed",
        "completed",
    ]
    pause = lifecycle[2]["occurred_at"]
    assert lifecycle[2]["reason"] == "progress"
    if verification_refresh:
        expired, refreshed = lifecycle[3:5]
        assert expired["state"] == "awaiting_auth"
        assert refreshed["state"] == "recovering"
        assert expired["reason"] == refreshed["reason"] == "authentication"
        assert pause <= expired["occurred_at"] <= refreshed["occurred_at"]
        assert refreshed["occurred_at"] <= wait["closed_at"]
    assert pause <= wait["closed_at"] <= lifecycle[-2]["occurred_at"]
    assert all(row["state"] not in {"failed", "expired", "cancelled"} for row in events)
    assert renewals and {row["fence"] for row in renewals} == {1, 3}
    assert all(row["request_id"] == str(job["request_id"]) for row in renewals)
    workers = {
        fence: {row["worker_id"] for row in renewals if row["fence"] == fence}
        for fence in (1, 3)
    }
    assert all(len(values) == 1 for values in workers.values())
    assert workers[1] == {str(wait["original_worker_id"])}
    assert workers[1].isdisjoint(workers[3])
    forced = [
        row for row in renewals if row["event"] == "unavailable" and row["forced"]
    ]
    assert len(forced) == int(injected)
    if forced:
        assert forced[0]["fence"] == 3
    results = []
    for fence, end in ((1, pause), (3, job["closed_at"])):
        selected = [row for row in renewals if row["fence"] == fence]
        assert len(selected) % 2 == 0
        confirmed = datetime.fromisoformat(selected[0]["initial_expires_at"])
        failed, recovered, accepted = [], 0, 0
        for index in range(0, len(selected), 2):
            begin, result = selected[index : index + 2]
            assert begin["event"] == "begin"
            assert begin["worker_id"] == result["worker_id"]
            started = datetime.fromisoformat(begin["at"])
            finished = datetime.fromisoformat(result["at"])
            assert started <= finished
            if result["event"] == "unavailable":
                assert result["category"] == "PersistenceUnavailableError"
                assert finished < confirmed
                failed.append(finished)
                continue
            assert result["event"] == "returned"
            if result["accepted"]:
                expires = datetime.fromisoformat(result["expires_at"])
                assert started < end and finished < confirmed <= expires
                recovered += len(failed)
                failed.clear()
                confirmed = expires
                accepted += 1
            else:
                # Pause/close can race an already started renewal. Neither null
                # nor a failed response grants a replacement lease.
                assert end <= finished and result["expires_at"] is None
        assert accepted > 0 and end < confirmed
        assert not failed, "Renewal failure lacks a later confirmed same-fence receipt."
        results.append(
            dict(
                fence=fence,
                accepted=accepted,
                recovered_failures=recovered,
                end_margin_seconds=(confirmed - end).total_seconds(),
            )
        )
    save(
        output,
        "wait-lease-reliability.json",
        dict(
            passed=True,
            injected_conflicts=int(injected),
            workers=results,
            claims=2,
            accounting_handoffs=1,
            verification_refreshes=int(verification_refresh),
            unexpected_takeovers=0,
            lease_expired=False,
            no_duplicate_dispatch=True,
            zero_error_availability=False,
            production_changes=0,
            live_provider_calls=0,
        ),
    )

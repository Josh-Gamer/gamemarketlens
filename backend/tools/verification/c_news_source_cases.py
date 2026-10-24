"""C registration and source queue proof through real restricted interfaces.

The root/B/checkpoint and C source journal use their persistence owners.
Response metadata is synthetic; no source or model provider is called.
"""

import json
import time
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tools.verification.c_phase_handoff_cases import ACCOUNTING, denied
from tools.verification.competition_store_cases import QUEUE
from tools.verification.product_job_execution_cases import LEASE

PARENT = text("SELECT gmi.source_parent_deadline(:owner,:run,'report')")
SOURCE = text("SELECT gmi.require_product_job_source(:owner,:run,:family)")
ROWS = text("SELECT count(*) FROM gmi.source_turns WHERE operation_id=:run")


def encoded(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def verify(c, p, captured, checkpoint):
    # One rollback boundary includes legitimate worker heartbeats. Individual
    # source/model cases must not undo them while later cases are still running.
    with c.begin_nested() as group:
        result = _verify(c, p, captured, checkpoint)
        group.rollback()
    return result


def _verify(c, p, captured, checkpoint):
    accounting = c.execute(ACCOUNTING, p).one()
    now = c.scalar(text("SELECT clock_timestamp()"))
    binding = captured.prepare(
        ProductExecutionContext(
            p["owner"], p["request"], captured.execution.request_sha256
        ),
        captured.execution.policy,
        now=now,
        started_at=checkpoint.current.started_at,
    )
    assert binding.plan is not None and len(binding.plan.sources) == 1
    run = uuid4()
    args = p | dict(run=run, family="news")
    denied(c, SOURCE, args, "News source parent unavailable")
    register = text(
        "SELECT gmi.register_news_collection(:owner,:request,:run,:binding,:sources)"
    )
    registered = args | dict(
        binding=canonical(binding), sources=[canonical(s) for s in binding.plan.sources]
    )
    from tools.verification.c_news_source_uow_cases import verify as application_cases

    application_results = application_cases(c, p, binding)
    from tools.verification.c_owned_news_phase_cases import verify as owned_phase_cases

    application_results.extend(owned_phase_cases(c, p, captured, binding))
    with c.begin_nested() as seeded:
        # The growing composition proof runs without a background worker. Use
        # its existing renewal interface so the later source-lease expiry test
        # isolates that lease, instead of accidentally testing worker expiry.
        renewed = c.scalar(
            text("SELECT gmi.renew_product_job(:owner,:request,:worker,:fence)"), p
        )
        assert renewed is not None and renewed["fence"] == p["fence"]
        for field, changed in (
            ("created_at", (binding.created_at + timedelta(seconds=1)).isoformat()),
            ("execution_sha256", "0" * 64),
        ):
            invalid = binding.model_dump(mode="json") | {field: changed}
            denied(
                c,
                register,
                registered | dict(binding=encoded(invalid)),
                "News binding differs",
            )
        for field, changed in (("steam_app_id", 999), ("count", 1)):
            invalid = binding.model_dump(mode="json")
            invalid["plan"]["sources"][0]["request"][field] = changed
            denied(
                c,
                register,
                registered | dict(binding=encoded(invalid)),
                "News binding differs",
            )
        denied(c, register, registered | dict(owner=uuid4()), "authority unavailable")
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            denied(c, register, registered, "policy unavailable")
            revoked.rollback()
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        row = c.scalar(register, registered)
        assert row["revision"] == 1 and row["state"] == "collecting"
        assert c.scalar(register, registered) == row
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        denied(c, register, registered | dict(run=uuid4()), "closed or unresolved")
        assert c.scalar(ROWS, args) == 0
        expected = binding.created_at + timedelta(seconds=98)
        assert c.scalar(PARENT, args) == expected
        assert c.scalar(SOURCE, args) is True
        assert c.scalar(SOURCE, args | dict(family="report")) is True
        denied(c, SOURCE, args | dict(family="joint"), "News source parent unavailable")
        denied(c, SOURCE, args | dict(owner=uuid4()), "Product source context")
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                denied(c, SOURCE, args, "execution lease")
                stale.rollback()
        queue = dict(
            o=p["owner"],
            run=run,
            ticket=uuid4(),
            provider="steam",
            step="news-0",
            action="enter",
            remaining=98000,
        )
        for change in (
            dict(step="news-1"),
            dict(step="news-6"),
            dict(step="steam_store"),
            dict(provider="itad"),
        ):
            denied(c, QUEUE, queue | change, "News source step unavailable")
            assert c.scalar(ROWS, args) == 0
        assert (
            c.scalar(QUEUE, queue | dict(remaining=7000))["outcome"]
            == "source_budget_insufficient"
        )
        assert c.scalar(ROWS, args) == 0
        command = text(
            "SELECT gmi.news_collection_command("
            ":owner,:run,:hash,:revision,:action,:index,:payload)"
        )
        action = args | dict(
            hash=binding.sha256, revision=1, action="dispatch", index=0, payload=None
        )
        from tools.verification.c_news_projection_cases import (
            verify as projection_cases,
        )

        # Downstream model proofs outlive an eight-second source turn. Give the
        # independent projection case its own rolled-back turn; never reuse or
        # extend that elapsed permit for the later source-dispatch checks.
        with c.begin_nested() as projected:
            assert c.scalar(QUEUE, queue)["outcome"] == "running"
            c.execute(
                text("SELECT set_config('app.source_turn_id',:ticket,true)"),
                dict(ticket=str(queue["ticket"])),
            )
            projection_results = projection_cases(
                c, p, binding, command, action, captured, checkpoint
            )
            projected.rollback()
        assert c.scalar(ROWS, args) == 0
        assert c.scalar(QUEUE, queue)["outcome"] == "running"
        row = c.execute(
            text(
                "SELECT service_seconds,parent_deadline,lease_until "
                "FROM gmi.source_turns WHERE request_id=:ticket"
            ),
            queue,
        ).one()
        assert row.service_seconds == 8 and row.parent_deadline == expected
        assert row.lease_until <= expected
        assert c.scalar(PARENT, args) == expected
        # A source turn is necessary as well as the freshly rederived binding.
        denied(c, command, action, "Source dispatch turn")
        c.execute(
            text("SELECT set_config('app.source_turn_id',:ticket,true)"),
            dict(ticket=str(queue["ticket"])),
        )
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            denied(c, command, action, "policy unavailable")
            revoked.rollback()
        for status in (400, 401, 403):
            with c.begin_nested() as permission_failure:
                c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                c.execute(command, action)
                observed = dict(
                    status_code=status,
                    received_bytes=0,
                    body_complete=True,
                    elapsed_ms=8,
                )
                c.execute(
                    command,
                    action
                    | dict(
                        revision=2,
                        action="return",
                        payload=json.dumps(observed).encode(),
                    ),
                )
                c.execute(command, action | dict(revision=3, action="settle"))
                denied(c, command, action | dict(revision=4), "closed or unresolved")
                permission_failure.rollback()
        with c.begin_nested() as completed:
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            result = c.scalar(command, action)
            assert result["collection_receipts"][0]["state"] == "dispatched"
            denied(c, command, action | dict(revision=2), "closed or unresolved")
            observed = dict(
                status_code=503, received_bytes=12, body_complete=True, elapsed_ms=8
            )
            for revision, verb, payload in (
                (2, "return", json.dumps(observed).encode()),
                (3, "settle", None),
                (4, "ordinary_failure", b'{"reason":"news_upstream"}'),
                (5, "close", None),
            ):
                result = c.scalar(
                    command,
                    action
                    | dict(
                        revision=revision,
                        action=verb,
                        payload=payload,
                        index=None if verb == "close" else 0,
                    ),
                )
            assert result["state"] == "known"
            assert result["collection_receipts"][0]["spent_usd_nano"] == 0
            assert (
                result["collection_receipts"][0]["outcome"]["kind"]
                == "ordinary_failure"
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            assert c.execute(ACCOUNTING, p).one() == accounting
            from tools.verification.c_news_absence_cases import verify as absence_cases
            from tools.verification.c_news_model_queue_cases import verify_absent

            absence_results = verify_absent(c, p, binding)
            absence_results += absence_cases(c, p, captured, binding, result)
            completed.rollback()
        c.execute(text("SELECT set_config('app.source_turn_id','',true)"))
        with c.begin_nested() as stale:
            c.execute(text(LEASE), dict(worker=str(uuid4()), fence=str(p["fence"])))
            denied(c, SOURCE, args, "execution lease")
            assert c.scalar(QUEUE, queue | dict(action="cancel"))["outcome"] == "closed"
            stale.rollback()
        expiry_results = []
        if captured.execution.budget.profiles == 1:
            c.execute(
                text("SELECT set_config('app.source_turn_id',:ticket,true)"),
                dict(ticket=str(queue["ticket"])),
            )
            dispatch = text(
                "SELECT gmi.source_dispatch_guard("
                ":owner,:run,'steam','report','news-0',false)"
            )
            c.execute(dispatch, args)
            # Let the real eight-second lease expire; no longer timeout, fake
            # receipt or replacement clock can manufacture this observation.
            left = c.scalar(
                text("SELECT greatest(0,extract(epoch FROM :until-clock_timestamp()))"),
                dict(until=row.lease_until),
            )
            assert 0 <= left <= 8
            time.sleep(float(left) + 0.05)
            denied(c, dispatch, args, "Source dispatch turn expired")
            assert (
                c.scalar(QUEUE, queue | dict(action="claim"))["outcome"]
                == "source_wait_expired"
            )
            assert c.scalar(PARENT, args) == expected
            c.execute(text("SELECT set_config('app.source_turn_id','',true)"))
            expiry_results.append(
                "real eight-second source lease expires; claim cannot renew or dispatch"
            )
        assert c.scalar(QUEUE, queue | dict(action="finish"))["outcome"] == "closed"
        assert (
            c.scalar(QUEUE, queue | dict(ticket=uuid4()))["outcome"]
            == "source_queue_duplicate"
        )
        assert c.execute(ACCOUNTING, p).one() == accounting
        seeded.rollback()
    assert c.scalar(ROWS, args) == 0
    assert c.execute(ACCOUNTING, p).one() == accounting
    return [
        *application_results,
        *expiry_results,
        *projection_results,
        *absence_results,
        "registered C uses the original phase and fixed 98-second source deadline",
        "shared queue uses eight-second Steam service; too-short wait creates no turn",
        "wrong owner/family/worker/fence/provider/step rejected without queue mutation",
        "lost execution permits cleanup only; duplicate step cannot redispatch",
        "changed identity/count/time/hash/replay and revoked policy refuse dispatch",
        "400/401/403 hard-stop after settlement; safe 503 closes without fee changes",
        "registered source proof rolled back; acquisition/full C remain unverified",
    ]

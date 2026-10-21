"""Real SQL checks for queue holds and legacy-entry exclusion, without dispatch."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_quotes import (
    PendingProductHold,
    ProductJobQuote,
    usage_with_pending,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.storage.postgresql.product_job_schema import TABLES
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.automatic_plan_pg import insert_parent, transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_schema_cases import rejected

HOLDS = "SELECT gmi.read_product_job_holds(:owner)"


def fixture(admin, proof, cost):
    cost = ResearchCostPolicy.model_validate(
        cost.model_dump() | dict(translation_output=128)
    )
    accepted = datetime.now(UTC) - timedelta(seconds=5)
    stored = StoredProductCommand(
        command=TranslationJobCommand(
            report_id="report-000000000001",
            original_sha256="a" * 64,
            language="zh-CN",
        )
    )
    value = ProductAttempt(
        owner_user_id=proof.owner,
        attempt_id=uuid4(),
        request_sha256=stored.sha256,
        policy_version="synthetic-component-v1",
        kind="translation",
        window=DailyWindow.containing(accepted),
        created_at=accepted,
        stages=(
            StageCharge(
                stage="language",
                cost_policy=cost,
                reserved_units=cost.reserve("translation"),
                state="planned",
            ),
        ),
    )
    quote = ProductJobQuote.extension(value)
    command = stored.encoded()
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(
            text(
                "INSERT INTO gmi.product_jobs("
                "owner_user_id,request_id,request_sha256,command_sha256,quote_sha256,"
                "command_content,quote_content,kind,state,revision,fence,accepted_at,"
                "wait_deadline,execution_seconds,session_id,credential_digest,"
                "session_policy,session_deadline,reservation_day,reservation_pending,"
                "reserved_units) VALUES("
                ":owner,:request,:request_hash,:command_hash,:quote_hash,"
                ":command,:quote,'translation','queued',1,0,:accepted,:wait,1800,"
                ":session,:credential,:policy,:session_end,:day,true,:risk)"
            ),
            dict(
                owner=proof.owner,
                request=value.attempt_id,
                request_hash=value.request_sha256,
                command_hash=sha256(command).hexdigest(),
                quote_hash=quote.sha256,
                command=command,
                quote=canonical(quote),
                accepted=accepted,
                wait=accepted + timedelta(minutes=30),
                session=proof.session,
                credential=proof.credential_digest,
                policy=proof.policy_version,
                session_end=proof.deadline,
                day=accepted.date(),
                risk=quote.risk_units,
            ),
        )
    return value, quote


def reject_parent(session, value, *, state=None, message):
    savepoint = session.begin_nested()
    try:
        insert_parent(session, value, state)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert message in str(error.orig)
        savepoint.rollback()
    else:
        savepoint.rollback()
        raise AssertionError("Queue ownership bypassed by daily admission.")


def verify(resources, proofs, cost):
    admin, runtime, *_rest, owners = resources
    before = snapshot_data(admin)
    owner, proof = owners[1], proofs[1]
    value, quote = fixture(admin, proof, cost)
    with transaction(runtime, proof) as s:
        raw = s.scalar(text(HOLDS), dict(owner=owner))
        holds = tuple(
            PendingProductHold.model_validate_json(json.dumps(x)) for x in raw
        )
        assert holds == (quote.pending_hold(),)
        combined = usage_with_pending(
            DailyUsage.from_attempts(owner, value.window, ()), holds
        )
        assert combined.reserved_attempts == 1
        assert combined.reserved_reports == 0
        assert combined.held_units == quote.risk_units
        assert combined.paid_attempts == combined.spent_units == 0
        rejected(s, HOLDS, dict(owner=owners[0]), "P0001")
        # The queue control is still disabled by the previous endpoint cases.
        # Neither the matching request nor another legacy ID can bypass its hold.
        reject_parent(s, value, message="current execution lease")
        reject_parent(
            s,
            value.model_copy(update={"attempt_id": uuid4()}),
            message="current execution lease",
        )
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, HOLDS, dict(owner=owner), "42501")
    with runtime.authenticated_engine.begin() as c:
        rejected(c, HOLDS, dict(owner=owner), "P0001")
    with transaction(runtime, proofs[0]) as s:
        assert s.scalar(text(HOLDS), dict(owner=owners[0])) == []
    with transaction(runtime, proof) as s:
        cancelled = s.scalar(
            text("SELECT gmi.cancel_product_job(:owner,:request)"),
            dict(owner=owner, request=value.attempt_id),
        )
        assert cancelled["state"] == "cancelled"
        assert s.scalar(text(HOLDS), dict(owner=owner)) == []
        reject_parent(s, value, message="current execution lease")
        # Proven-unused cancellation releases ownership in the same transaction;
        # an unrelated legacy request retains its original independent gates.
        savepoint = s.begin_nested()
        insert_parent(s, value.model_copy(update={"attempt_id": uuid4()}))
        savepoint.rollback()
    value, quote = fixture(admin, proof, cost)
    # Fixture authority isolates the insertion guard here. Actual atomic starts
    # are covered independently by the normal-report and saved-extension cases.
    worker = uuid4()
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        started = c.scalar(text("SELECT clock_timestamp()"))
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET revision=revision+1,state='processing',"
                "fence=fence+1,worker_id=:worker,claimed_at=:stamp,"
                "lease_expires_at=:stamp+interval '30 seconds',"
                "execution_started_at=:stamp,"
                "execution_deadline=:stamp+interval '30 minutes',"
                "reservation_pending=false,phase='preparation' "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            dict(owner=owner, request=value.attempt_id, worker=worker, stamp=started),
        )
    value = ProductAttempt.model_validate(
        value.model_dump()
        | dict(created_at=started, window=DailyWindow.containing(started))
    ).bind_original("report-000000000001", "a" * 64, started)
    with transaction(runtime, proof) as s:
        assert s.scalar(text(HOLDS), dict(owner=owner)) == []
        reject_parent(s, value, message="current execution lease")
        s.execute(
            text(
                "SELECT set_config('app.product_job_worker',:worker,true),"
                "set_config('app.product_job_fence','2',true)"
            ),
            dict(worker=str(worker)),
        )
        reject_parent(s, value, message="current execution lease")
        s.execute(text("SELECT set_config('app.product_job_fence','1',true)"))
        for changed in (
            dict(request_sha256="c" * 64),
            dict(created_at=started - timedelta(seconds=1)),
        ):
            reject_parent(
                s, value.model_copy(update=changed), message="daily reservation differ"
            )
        changed = value.model_dump(mode="json")
        changed["stages"][0]["reserved_units"] += 1
        reject_parent(s, value, state=changed, message="daily reservation differ")
        for original_change in (
            None,
            {"report_id": "report-000000000002"},
            {"content_sha256": "f" * 64},
            {"bound_at": value.window.starts_at.isoformat()},
        ):
            changed = value.model_dump(mode="json")
            changed["original"] = (
                None
                if original_change is None
                else changed["original"] | original_change
            )
            reject_parent(s, value, state=changed, message="daily reservation differ")
        # This isolated positive write rolls back: it proves only the binding,
        # not atomic start/quota admission, dispatch, or completed queue behavior.
        savepoint = s.begin_nested()
        insert_parent(s, value)
        assert (
            s.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                dict(owner=owner, request=value.attempt_id),
            )
            == 1
        )
        savepoint.rollback()
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET revision=revision+1,state='recovering',"
                "fence=fence+1,worker_id=NULL,claimed_at=NULL,lease_expires_at=NULL "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            dict(owner=owner, request=value.attempt_id),
        )
    with transaction(runtime, proof) as s:
        s.execute(
            text(
                "SELECT set_config('app.product_job_worker',:worker,true),"
                "set_config('app.product_job_fence','1',true)"
            ),
            dict(worker=str(worker)),
        )
        reject_parent(s, value, message="current execution lease")
    after = snapshot_data(admin)
    assert all(
        after[name] == rows for name, rows in before.items() if name not in TABLES
    )
    return [
        "owned holds reserve risk/attempt only; payload and foreign reads denied",
        "disabled queue still excludes legacy admission while an owned job remains",
        "unused cancellation releases the hold; closed ID cannot become a new attempt",
        "daily insertion requires current job/session/fence and exact quote/clock",
        "fenced worker cannot create a daily record; old fee rows unchanged",
    ]

"""Native durable admission and idempotency, with synthetic providers only."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, DailyWindow
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tests.unit.test_joint_game_evidence import manifest, scope
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import verify as claim_cases
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_reauthorization_cases import verify as reauth_cases
from tools.verification.product_job_recovery_cases import verify as recovery_cases
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_start_cases import verify as start_cases
from tools.verification.strategy_timing_pg import revised

ADMIT = "SELECT gmi.admit_product_job(:owner,:request,:hash,:command,:quote)"


def verify_utc_allowance(admin, proof, parameters, limits):
    """Current-day checks with a rollback-only prior-day pending-row fixture.

    A future allowance read must remain rejected by the real database clock.
    The historical row is inserted under all native constraints/triggers; it is
    not a new admission, a clock change or actual wall-clock midnight acceptance.
    """
    before = snapshot_data(admin)
    p, _quote = parameters(proof)
    with admin.connect() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            hold_query = text("SELECT gmi.read_product_job_holds(:owner)")
            check = text(
                "SELECT gmi.product_job_allowance("
                ":owner,'report',:risk,:stamp,:exclude)"
            )
            values = dict(owner=proof.owner, risk=limits["risk_units"], exclude=None)
            accepted = s.begin_nested()
            assert s.scalar(text(ADMIT), p)["accepted"]
            stamp = s.scalar(text("SELECT clock_timestamp()"))
            held = s.scalar(hold_query, p)
            assert len(held) == 1
            assert held[0]["window"]["day"] == stamp.date().isoformat()
            assert s.scalar(check, values | dict(stamp=stamp)) == "daily_risk"
            rejected(
                s,
                check.text,
                values | dict(stamp=DailyWindow.containing(stamp).resets_at),
                "P0001",
            )
            old = s.scalar(
                text(
                    "SELECT to_jsonb(j) FROM gmi.product_jobs j "
                    "WHERE owner_user_id=:owner AND request_id=:request"
                ),
                p,
            )
            accepted.rollback()
            assert s.scalar(hold_query, p) == []
            for field in ("accepted_at", "wait_deadline"):
                old[field] = (
                    datetime.fromisoformat(old[field]) - timedelta(days=1)
                ).isoformat()
            old["reservation_day"] = (stamp.date() - timedelta(days=1)).isoformat()
            s.execute(
                text(
                    "INSERT INTO gmi.product_jobs SELECT * FROM "
                    "jsonb_populate_record(NULL::gmi.product_jobs,CAST(:row AS jsonb))"
                ),
                dict(row=json.dumps(old)),
            )
            prior = s.scalar(hold_query, p)
            assert len(prior) == 1
            assert prior[0]["window"]["day"] == old["reservation_day"]
            assert s.scalar(check, values | dict(stamp=stamp)) is None
            for field, amount, reason in (
                ("successful_reports", 5, "daily_reports"),
                ("reserved_reports", 5, "daily_reports"),
                ("paid_attempts", 8, "daily_attempts"),
                ("reserved_attempts", 8, "daily_attempts"),
                ("held_units", limits["risk_units"], "daily_risk"),
                ("spent_units", limits["risk_units"], "daily_risk"),
            ):
                savepoint = s.begin_nested()
                empty = DailyUsage.from_attempts(
                    proof.owner, DailyWindow.containing(stamp), ()
                )
                usage = DailyUsage.model_validate(empty.model_dump() | {field: amount})
                s.execute(
                    text(
                        "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
                        "VALUES(:o,:d,CAST(:u AS jsonb))"
                    ),
                    dict(o=proof.owner, d=usage.window.day, u=usage.model_dump_json()),
                )
                assert s.scalar(check, values | dict(stamp=stamp)) == reason
                savepoint.rollback()
            assert s.scalar(hold_query, p) == prior
            assert (
                s.scalar(
                    text(
                        "SELECT count(*) FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:owner AND attempt_id=:request"
                    ),
                    p,
                )
                == 0
            )
        c.rollback()
    assert snapshot_data(admin) == before


def verify(resources, proofs, policy, cost, admission):
    admin, runtime, *_rest, owners = resources
    proof = proofs[2]
    assert proof.owner == owners[2]
    policy = revised(policy, continuing=True, version="uniform-research-policy-v6")
    with runtime.operator_engine.begin() as c:
        c.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        configured = dict(control, revision=control["revision"] + 1, accepting=True)
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(configured),
            ),
        )
    # Fixture-only personal policy. The adopted operator role deliberately no
    # longer has the old direct policy setter; no runtime grant is added here.
    limits = dict(
        version="synthetic-queue-v1",
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=1000000,
    )
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_policies(version,limits) "
                "VALUES(:version,CAST(:limits AS jsonb))"
            ),
            dict(version=limits["version"], limits=json.dumps(limits)),
        )
        c.execute(
            text("UPDATE gmi.daily_product_control SET active_version=:version"),
            dict(version=limits["version"]),
        )
    admission(True)
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
    identity = manifest(scope(("igdb", "steam_store"))).model_copy(
        update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
    )
    command = StoredProductCommand(
        command=ReportJobCommand(identity=identity, report_language=None)
    )

    def parameters(selected_proof=proof):
        with transaction(runtime, selected_proof) as s:
            now = s.scalar(text("SELECT clock_timestamp()"))
        plan = compile_research_plan(
            policy,
            ProductExecutionContext(selected_proof.owner, uuid4(), "e" * 64),
            identity.scope.research_object,
            cost,
            translation_cost=None,
            authorization=selected_proof,
            now=now,
        )
        quote = ProductJobQuote.automatic(plan)
        quote.require_command(command, now)
        return dict(
            owner=selected_proof.owner,
            request=quote.request_id,
            hash=quote.request_sha256,
            command=command.encoded(),
            quote=canonical(quote),
        ), quote

    p, quote = parameters()
    baseline = snapshot_data(admin)
    for change in (
        dict(execution_seconds=quote.execution_seconds + 1),
        dict(policy_sha256="f" * 64),
        dict(request_sha256="f" * 64),
        dict(quoted_at=(quote.quoted_at - timedelta(minutes=1)).isoformat()),
        dict(
            stages=[
                s.model_dump(mode="json") | dict(reserved_units=s.reserved_units + 1)
                for s in quote.stages
            ]
        ),
    ):
        altered = quote.model_dump(mode="json") | change
        with transaction(runtime, proof) as s:
            rejected(s, ADMIT, p | dict(quote=json.dumps(altered).encode()), "P0001")
    for language in ("omitted", False, "en", "zh-CN", "zh-TW"):
        altered = command.model_dump(mode="json")
        if language == "omitted":
            del altered["command"]["report_language"]
        else:
            altered["command"]["report_language"] = language
        current, _ = parameters()
        with transaction(runtime, proof) as s:
            rejected(
                s,
                ADMIT,
                current | dict(command=json.dumps(altered).encode()),
                "P0001",
            )
    assert snapshot_data(admin) == baseline
    p, quote = parameters()
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, ADMIT, p, "42501")
    with transaction(runtime, proofs[0]) as s:
        rejected(s, ADMIT, p, "P0001")
    with runtime.authenticated_engine.begin() as c:
        rejected(c, ADMIT, p, "P0001")

    barrier = Barrier(2)

    def enqueue():
        with transaction(runtime, proof) as s:
            barrier.wait(timeout=10)
            return s.scalar(text(ADMIT), p)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: enqueue(), range(2)))
    assert all(r["accepted"] for r in results), results
    assert sorted(r["replayed"] for r in results) == [False, True]
    assert results[0]["job"] == results[1]["job"]
    job = results[0]["job"]
    assert job["state"] == "queued" and job["execution_started_at"] is None
    after = snapshot_data(admin)
    for name, rows in baseline.items():
        if name not in {"product_jobs", "product_job_events"}:
            assert after[name] == rows, name
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:r AND action='accepted'"
                ),
                dict(r=p["request"]),
            )
            == 1
        )
    with transaction(runtime, proof) as s:
        replay = s.scalar(text(ADMIT), p | dict(quote=b"{}"))
        assert replay["replayed"] and replay["job"] == job
        rejected(s, ADMIT, p | dict(hash="f" * 64), "P0001")
        holds = s.scalar(
            text("SELECT gmi.read_product_job_holds(:o)"), dict(o=proof.owner)
        )
        assert len(holds) == 1 and holds[0]["risk_units"] == quote.risk_units
        other, _ = parameters()
        assert s.scalar(text(ADMIT), other) == dict(accepted=False, reason="owner_busy")
        s.scalar(text("SELECT gmi.cancel_product_job(:owner,:request)"), p)
        terminal = s.scalar(text(ADMIT), p)
        assert terminal["replayed"] and terminal["job"]["state"] == "cancelled"
        assert (
            s.scalar(text("SELECT gmi.read_product_job_holds(:o)"), dict(o=proof.owner))
            == []
        )
    # Test the real daily read/refusal under a nested fixture transaction. The
    # synthetic day is rolled back; no historical charge or unknown fee changes.
    with admin.connect() as c:
        assert not c.scalar(
            text("SELECT gmi.designated_test_account(:o)"), dict(o=proof.owner)
        )
    after_cancel = snapshot_data(admin)
    verify_utc_allowance(admin, proof, parameters, limits)
    for field, value, reason in (
        ("successful_reports", 5, "daily_reports"),
        ("reserved_reports", 5, "daily_reports"),
        ("paid_attempts", 8, "daily_attempts"),
        ("reserved_attempts", 8, "daily_attempts"),
        ("held_units", limits["risk_units"], "daily_risk"),
        ("spent_units", limits["risk_units"], "daily_risk"),
    ):
        other, _ = parameters()
        with transaction(runtime, proof) as s:
            savepoint = s.begin_nested()
            stamp = s.scalar(text("SELECT clock_timestamp()"))
            empty = DailyUsage.from_attempts(
                proof.owner, DailyWindow.containing(stamp), ()
            )
            usage = DailyUsage.model_validate(empty.model_dump() | {field: value})
            s.execute(
                text(
                    "INSERT INTO gmi.daily_product_days(owner_user_id,day,usage) "
                    "VALUES(:o,:d,CAST(:u AS jsonb))"
                ),
                dict(o=proof.owner, d=usage.window.day, u=usage.model_dump_json()),
            )
            assert s.scalar(text(ADMIT), other) == dict(accepted=False, reason=reason)
            savepoint.rollback()
        assert snapshot_data(admin) == after_cancel

    def configure(**changes):
        with runtime.operator_engine.begin() as c:
            control = c.scalar(text(CONTROL), dict(request=uuid4()))
            updated = dict(control, revision=control["revision"] + 1) | changes
            c.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=control["revision"],
                    value=json.dumps(updated),
                ),
            )

    with admin.connect() as c:
        active = c.scalar(
            text("SELECT count(*) FROM gmi.product_jobs WHERE closed_at IS NULL")
        )
    assert active == 2
    for changes, reason in (
        (dict(maximum_nonterminal=active), "queue_full"),
        (
            dict(
                maximum_nonterminal=20,
                accepted_per_minute=1,
                accepted_per_owner_minute=1,
            ),
            "acceptance_rate",
        ),
        (dict(accepted_per_minute=100, accepted_per_owner_minute=1), "owner_rate"),
    ):
        configure(**changes)
        other, _ = parameters()
        before_refusal = snapshot_data(admin)
        with transaction(runtime, proof) as s:
            assert s.scalar(text(ADMIT), other) == dict(accepted=False, reason=reason)
            assert s.scalar(text(ADMIT), p)["job"]["state"] == "cancelled"
        assert snapshot_data(admin) == before_refusal
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        changed = dict(control, revision=control["revision"] + 1, accepting=False)
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(), expected=control["revision"], value=json.dumps(changed)
            ),
        )
    other, _ = parameters()
    with transaction(runtime, proof) as s:
        assert s.scalar(text(ADMIT), other) == dict(accepted=False, reason="closed")
        assert s.scalar(text(ADMIT), p)["job"]["state"] == "cancelled"
    claim_results = claim_cases(resources, proofs, parameters)
    reauth_results = reauth_cases(resources, proofs, parameters)
    start_results = start_cases(resources, proofs, parameters, cost)
    recovery_results = recovery_cases(resources, proofs, parameters)
    admission_results = [
        "admission checks current policy, priced stages, execution budget and proof",
        "missing/invalid language and unreserved English/Chinese stages refuse",
        "two concurrent identical submissions commit one job, one event and one hold",
        "queued acceptance creates no plan, daily attempt, charge or execution slot",
        "replay preserves wait and quote; owner busy/closed refuse without acceptance",
        "cancelled request replays its terminal outcome and never creates another job",
        "SC38 continuing policy applies without an artificial expiry",
        "success/attempt/risk limits include actual and reserved usage without writes",
        "prior-day synthetic holds leave current quota intact; future window refused",
        "queue full/global/owner rate refuse acceptance; replay remains readable",
    ]
    return (
        admission_results
        + claim_results
        + reauth_results
        + start_results
        + recovery_results
    )

"""Rollback-only extension starts over canonical synthetic saved reports.

Exercise the actual restricted queue SQL, not the still-unfrozen repository
catalog or provider execution. Fixture policy changes never leave the transaction.
"""

import json
from uuid import uuid4

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    StageCharge,
)
from game_market_intel.product_job_commands import (
    StoredProductCommand,
    StrategyJobCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.report_history_models import (
    REPORT_JSON_PROJECTIONS,
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import ADMIT, CANCEL, CLAIM
from tools.verification.product_job_execution_cases import LEASE
from tools.verification.product_job_recovery_cases import verify_settlement
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_start_cases import START
from tools.verification.product_job_terminal_cases import JOURNAL, READ, write_fixture
from tools.verification.strategy_fixtures import request_for

REPORTS = AutomaticReportRow.__table__
ARTIFACTS = AutomaticReportArtifactRow.__table__


def configure_fixture(connection, cost):
    # Synthetic, rollback-only settings. These are not operator adoption evidence.
    connection.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    translation = cost.model_copy(
        update=dict(version=cost.version + ".translation-v1", translation_output=512)
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_runtime")
    assert connection.scalar(
        text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
        dict(p=translation.model_dump_json()),
    )
    connection.exec_driver_sql("RESET ROLE")
    connection.execute(
        text(
            "UPDATE gmi.product_queue_control SET accepting=true,claiming=true,"
            "maximum_nonterminal=20,maximum_progress=2,accepted_per_minute=100,"
            "accepted_per_owner_minute=100,wait_seconds=1800,lease_seconds=30,recovery_batch=10"
        )
    )
    limits = dict(
        version="queue-extension-fixture",
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=1000000,
    )
    connection.execute(
        text(
            "INSERT INTO gmi.daily_product_policies(version,limits) "
            "VALUES(:v,CAST(:p AS jsonb))"
        ),
        dict(v=limits["version"], p=json.dumps(limits)),
    )
    connection.execute(
        text("UPDATE gmi.daily_product_control SET active_version=:v"),
        dict(v=limits["version"]),
    )
    return translation


def verify(resources, proofs, originals, cost):
    admin, _runtime, *_ = resources
    before = snapshot_data(admin)
    proof = proofs[0]
    for kind in ("translation", "strategy"):
        with admin.connect() as c:
            translation = configure_fixture(c, cost)
            now = c.scalar(text("SELECT clock_timestamp()"))
            request = request_for(originals, now)
            target = request.selections[0]
            row = dict(
                c.execute(
                    select(REPORTS).where(
                        REPORTS.c.owner_user_id == proof.owner,
                        REPORTS.c.report_id == target.report_id,
                    )
                )
                .mappings()
                .one()
            )
            artifacts = tuple(
                dict(a)
                for a in c.execute(
                    select(ARTIFACTS).where(
                        ARTIFACTS.c.owner_user_id == proof.owner,
                        ARTIFACTS.c.report_id == target.report_id,
                    )
                ).mappings()
            )
            detail = StoredAutomaticReportSnapshot(
                row, artifacts, proof.owner
            ).validate()
            assert detail.json_sha256 == target.original_sha256
            assert detail.report.owner_user_id == proof.owner
            stored = StoredProductCommand(
                command=(
                    TranslationJobCommand(
                        report_id=target.report_id,
                        original_sha256=target.original_sha256,
                        language="zh-CN",
                    )
                    if kind == "translation"
                    else StrategyJobCommand(request=request)
                )
            )
            stages = (
                (
                    StageCharge(
                        stage="language",
                        state="planned",
                        reserved_units=translation.reserve("translation"),
                        cost_policy=translation,
                    ),
                )
                if kind == "translation"
                else (
                    StageCharge(
                        stage="strategic_synthesis",
                        state="planned",
                        reserved_units=cost.reserve("extraction"),
                        cost_policy=cost,
                    ),
                    StageCharge(
                        stage="strategic_review",
                        state="planned",
                        reserved_units=cost.reserve("synthesis"),
                        cost_policy=cost,
                    ),
                )
            )
            candidate = ProductAttempt(
                owner_user_id=proof.owner,
                attempt_id=uuid4(),
                request_sha256=stored.sha256,
                policy_version="queue-extension-fixture",
                kind=kind,
                window=DailyWindow.containing(now),
                created_at=now,
                stages=stages,
            ).bind_original(target.report_id, target.original_sha256, now)
            quote = ProductJobQuote.extension(candidate)
            quote.require_command(stored, now)
            p = dict(
                owner=proof.owner,
                request=candidate.attempt_id,
                hash=stored.sha256,
                command=stored.encoded(),
                quote=canonical(quote),
            )
            c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
            with authorization_scope(proof), Session(bind=c) as s:
                set_transaction_local_owner_context(s, proof.owner)
                bind_transaction_authorization(s, proof.owner)
                broken = stored.model_dump(mode="json")
                if kind == "translation":
                    broken["command"]["original_sha256"] = "f" * 64
                else:
                    broken["command"]["request"]["selections"][-1][
                        "original_sha256"
                    ] = "f" * 64
                rejected(
                    s, ADMIT, p | dict(command=json.dumps(broken).encode()), "P0001"
                )
                # A different owner cannot borrow the same stored originals.
                with authorization_scope(proofs[1]):
                    set_transaction_local_owner_context(s, proofs[1].owner)
                    bind_transaction_authorization(s, proofs[1].owner)
                    foreign_quote = quote.model_dump(mode="json") | dict(
                        owner_user_id=str(proofs[1].owner)
                    )
                    rejected(
                        s,
                        ADMIT,
                        p
                        | dict(
                            owner=proofs[1].owner,
                            quote=json.dumps(foreign_quote).encode(),
                        ),
                        "P0001",
                    )
                set_transaction_local_owner_context(s, proof.owner)
                bind_transaction_authorization(s, proof.owner)
                accepted = s.scalar(text(ADMIT), p)
                assert accepted["accepted"] and not accepted["replayed"]
                assert accepted["job"]["execution_started_at"] is None
                assert s.scalar(text(JOURNAL), p) is None
                worker = uuid4()
                raw_claim = s.scalar(text(CLAIM), dict(worker=worker))
                now = s.scalar(text("SELECT clock_timestamp()"))
                claim = ProductJobClaim.decode(raw_claim, worker=worker, now=now)
                assert claim.stored == stored and claim.quote == quote
                args = p | dict(
                    worker=worker, fence=claim.lease.fence, started=now, plan=None
                )
                # Deletion, loss/corruption of a saved artifact and policy withdrawal
                # after acceptance must not convert the hold into a daily attempt.
                for change in ("deleted", "missing", "integrity", "permission"):
                    # Direct fixture writes need an eagerly opened SQL savepoint.
                    point = c.begin_nested()
                    c.exec_driver_sql("RESET ROLE")
                    selected = request.selections[-1] if kind == "strategy" else target
                    where = (
                        ARTIFACTS.c.owner_user_id == proof.owner,
                        ARTIFACTS.c.report_id == selected.report_id,
                    )
                    if change == "deleted":
                        c.execute(
                            update(REPORTS)
                            .where(
                                REPORTS.c.owner_user_id == proof.owner,
                                REPORTS.c.report_id == selected.report_id,
                            )
                            .values(
                                **{k: None for k in REPORT_JSON_PROJECTIONS},
                                research_object_title=None,
                                refinement_note=None,
                                lifecycle_state="user_deleted",
                                retirement_reason="user_deleted",
                                retired_at=now,
                            )
                        )
                    elif change == "missing":
                        c.execute(
                            delete(ARTIFACTS).where(
                                *where, ARTIFACTS.c.artifact_kind == "markdown"
                            )
                        )
                    elif change == "integrity":
                        c.execute(
                            update(ARTIFACTS)
                            .where(*where, ARTIFACTS.c.artifact_kind == "json")
                            .values(sha256="f" * 64)
                        )
                    else:
                        c.execute(
                            text(
                                "UPDATE gmi.report_translation_control "
                                "SET enabled=false"
                            )
                            if kind == "translation"
                            else text("UPDATE gmi.strategy_control SET enabled=false")
                        )
                    c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
                    rejected(s, START, args, "P0001")
                    assert s.scalar(text(JOURNAL), p) is None
                    assert s.scalar(
                        text("SELECT gmi.read_product_job_holds(:owner)"), p
                    )
                    point.rollback()
                first = s.scalar(text(START), args)
                replay = s.scalar(text(START), args)
                assert first["started"] and not first["replayed"] and replay["replayed"]
                assert first["attempt"] == replay["attempt"]
                attempt = ProductAttempt.model_validate_json(
                    json.dumps(first["attempt"])
                )
                assert json.loads(attempt.model_dump_json()) == first["attempt"]
                assert attempt.original is not None
                assert attempt.original.report_id == target.report_id
                assert attempt.original.content_sha256 == target.original_sha256
                assert attempt.original.bound_at == attempt.created_at == now
                assert attempt.stages == quote.stages and not attempt.dispatched
                assert attempt.spent_units == 0 and attempt.result is None
                assert (
                    s.scalar(text("SELECT gmi.read_product_job_holds(:owner)"), p) == []
                )
                usage = DailyUsage.model_validate_json(
                    json.dumps(
                        s.scalar(
                            text(
                                "SELECT usage FROM gmi.daily_product_days "
                                "WHERE owner_user_id=:owner AND day=:day"
                            ),
                            p | dict(day=now.date()),
                        )
                    )
                )
                assert (
                    usage.reserved_attempts == 1
                    and usage.held_units == quote.risk_units
                )
                assert (
                    usage.reserved_reports
                    == usage.paid_attempts
                    == usage.successful_reports
                    == usage.spent_units
                    == 0
                )
                # An unchanged existing parent is not a new extension result.
                s.execute(
                    text(LEASE), dict(worker=str(worker), fence=str(claim.lease.fence))
                )
                for uncertain in (False, True):
                    point = s.begin_nested()
                    finish_time = s.scalar(text("SELECT clock_timestamp()"))
                    value = (
                        attempt.dispatch(attempt.stages[0].stage, finish_time)
                        if uncertain
                        else attempt
                    )
                    value = value.fail_after_fencing(finish_time)
                    settled = write_fixture(s, p, value)
                    terminal = s.scalar(text(READ), p)
                    assert (
                        terminal["state"] == "failed"
                        and terminal["report_id"] == target.report_id
                    )
                    assert (
                        settled.successful_reports
                        == settled.reserved_reports
                        == settled.reserved_attempts
                        == 0
                    )
                    assert settled.paid_attempts == int(uncertain)
                    assert settled.held_units == (
                        attempt.stages[0].reserved_units if uncertain else 0
                    )
                    point.rollback()
                assert s.scalar(text(CANCEL), p)["state"] == "recovering"
                verify_settlement(c, p)
            c.rollback()
        assert snapshot_data(admin) == before
    return [
        "translation and strategy admission bind canonical owned saved originals",
        "changed parent/comparator digest and foreign original cannot be accepted",
        "deleted/corrupt originals and withdrawn permission block extension start",
        "extension start atomically binds its original and converts exactly one hold",
        "extension start preserves canonical UTC and counts no dispatch or success",
        "extension replay retains the same original, journal and execution clock",
        "existing parent alone is not a newly completed or partial extension",
        "extension failure releases only unused risk and preserves uncertain dispatch",
        "cancelled unused extensions close through actual maintenance without success",
        "extension fixtures roll back all policies, reports, fees and task rows",
    ]

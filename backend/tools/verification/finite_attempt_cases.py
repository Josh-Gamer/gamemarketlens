"""Actual child replacement, saved results and late-worker fences on task SQL."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from tools.verification.report_translation_execution_cases import (
    Wire as TranslationWire,
)
from tools.verification.strategy_fixtures import request_for
from tools.verification.strategy_wire import Wire as StrategyWire


def verify(admin, uow, queue, proof, originals, retained, plan, policy, isolated):
    owner = proof.owner
    translate = OwnedReportTranslationService(uow, queue=queue)
    strategy = OwnedStrategyService(uow, queue=queue)
    request = request_for(retained, datetime.now(UTC))

    def old_bytes(kind, identifier):
        table, column = (
            ("report_translation_attempts", "attempt_id")
            if kind == "translation"
            else ("strategy_attempts", "run_id")
        )
        with admin.connect() as c:
            return c.scalar(
                text(f"SELECT to_jsonb(t) FROM gmi.{table} t WHERE {column}=:i"),
                dict(i=identifier),
            )

    def money():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def reject(callback):
        before = money()
        try:
            callback()
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("A stale or fenced child was admitted.")
        assert money() == before

    with authorization_scope(proof):
        # Legacy and versioned read contracts both project the exact isolated proof.
        binding = TranslationBinding.for_original(
            owner, originals[0], version="joint-report-translation-v1"
        )
        before = old_bytes("translation", isolated[1])
        read = translate.read(owner, binding.report_id)
        assert read.attempt.attempt_id == isolated[1]
        assert read.attempt.replacement_allowed and read.attempt.allows_explicit_retry
        language = translate.read_language(owner, binding.report_id, binding.language)
        assert language.blocking_attempt is None
        wire = TranslationWire(admin)
        reject(lambda: translate.execute(owner, binding.report_id, client=wire))
        assert not wire.requests
        saved = translate.execute(
            owner, binding.report_id, client=wire, prior_attempt=isolated[1]
        )
        assert saved.attempt.progress == "completed" and saved.saved is not None
        assert len(wire.requests) == 1
        assert translate.read(owner, binding.report_id) == saved
        assert old_bytes("translation", isolated[1]) == before

        def late_translation(action, **kwargs):
            with uow(owner) as tx:
                tx.report_translation.command(
                    binding.report_id,
                    isolated[1],
                    action,
                    binding=binding,
                    policy=policy,
                    **kwargs,
                )
                tx.commit()

        reject(lambda: late_translation("settle", amount=1))
        reject(lambda: late_translation("complete", payload=b"{}"))
        assert translate.read(owner, binding.report_id) == saved

        # Versioned translation uses its own SQL command, same proof and fencing.
        second = TranslationBinding.for_original(
            owner, originals[1], language="zh-CN", version="joint-report-translation-v1"
        )
        unknown = uuid4()
        queue.acquire(owner, "translation", unknown)

        def version_command(action, **kwargs):
            with uow(owner) as tx:
                result = tx.report_translation.command(
                    second.report_id,
                    unknown,
                    action,
                    binding=second,
                    policy=policy,
                    language=second.language,
                    **kwargs,
                )
                tx.commit()
                return result

        version_command("reserve", mode="add")
        version_command("dispatch")
        bound = BoundModelExecution(uow, "translation", unknown, owner, proof)
        bound.register(
            ModelRequestBinding(
                operation_id=unknown,
                stage="translation",
                model=policy.model,
                request_sha256="d" * 64,
            )
        )
        version_command("fail")
        bound.finish()
        locked = translate.read_language(owner, second.report_id, "zh-CN")
        assert not locked.attempt.replacement_allowed
        assert locked.blocking_attempt.attempt_id == unknown
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.model_risk_isolations SET isolated_at="
                    "statement_timestamp()-interval '61 seconds' WHERE operation_id=:o"
                ),
                dict(o=unknown),
            )
        before = old_bytes("translation", unknown)
        wire = TranslationWire(admin)
        unlocked = translate.read_language(owner, second.report_id, "zh-CN")
        assert unlocked.attempt.replacement_allowed
        assert unlocked.blocking_attempt is None
        saved_version = translate.execute(
            owner,
            second.report_id,
            client=wire,
            prior_attempt=unknown,
            language="zh-CN",
            mode="retry",
        )
        assert saved_version.attempt.progress == "completed"
        assert saved_version.saved is not None and len(wire.requests) == 1
        assert (
            translate.read_language(owner, second.report_id, "zh-CN") == saved_version
        )
        reject(lambda: version_command("settle", amount=1))
        reject(lambda: version_command("complete", payload=b"{}"))
        assert old_bytes("translation", unknown) == before

        # The full strategic service now creates and reopens a new saved analysis.
        report = request.selections[0].report_id
        before = old_bytes("strategy", isolated[2])
        status = strategy.read(owner, report)
        assert status.latest_attempt.replacement_allowed
        wire = StrategyWire()
        reject(lambda: strategy.execute(owner, report, request, client=wire))
        assert not wire.requests
        completed = strategy.execute(
            owner, report, request, client=wire, prior=isolated[2]
        )
        assert completed.saved is not None and len(wire.requests) == 2
        assert completed.latest_attempt.state == "completed"
        assert strategy.read(owner, report).saved == completed.saved
        binding_hash = before["binding_sha256"]

        def late_strategy(action, **kwargs):
            with uow(owner) as tx:
                tx.strategy.command(
                    report,
                    isolated[2],
                    action,
                    binding=binding_hash,
                    plan=plan,
                    **kwargs,
                )
                tx.commit()

        reject(lambda: late_strategy("dispatch", stage="review"))
        reject(lambda: late_strategy("settle", stage="synthesis", amount=1))
        reject(lambda: late_strategy("complete", payload=b"{}"))
        assert old_bytes("strategy", isolated[2]) == before
        assert strategy.read(owner, report).saved == completed.saved
        assert money()[2] == 0
    return dict(
        legacy_and_versioned_translation_replacement_saved_and_reopened=True,
        strategic_replacement_saved_and_reopened=True,
        expired_isolation_read_proof_and_exact_prior_required=True,
        old_workers_cannot_settle_publish_or_advance=True,
        old_uncertain_receipts_and_liability_preserved=True,
    )

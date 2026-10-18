"""Exercise the real translation service with SQL and a synthetic wire response."""

from __future__ import annotations

import json
from uuid import uuid4

from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


class Wire:
    def __init__(self, admin, fault=""):
        self.admin, self.fault, self.requests = admin, fault, []

    @property
    def responses(self):
        return self

    def parse(self, **request):
        raise AssertionError("The unaccounted parse transport must never execute.")

    def create(self, **request):
        self.requests.append(request)
        assert request["text"]["format"]["name"] == "JointTranslationContent"
        # A separate session can acquire every accounting lock during model IO.
        with self.admin.begin() as c:
            c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            c.exec_driver_sql(
                "SELECT 1 FROM gmi.research_cost_control FOR UPDATE NOWAIT"
            )
            c.exec_driver_sql(
                "SELECT 1 FROM gmi.research_cost_owners FOR UPDATE NOWAIT"
            )
        return self.response_content(request)

    def response_content(self, request):
        rows = json.loads(request["input"])["translation_units"]
        content = {
            "translations": [
                {"unit_id": row["unit_id"], "text": "合成译文：" + row["original"]}
                for row in rows
            ]
        }
        if self.fault == "correspondence":
            content["translations"][0]["text"] += " 987654321"
        if self.fault == "identity":
            assert "fact-ffffffffffff" not in {row["unit_id"] for row in rows}
            content["translations"][0]["unit_id"] = "fact-ffffffffffff"
        return {
            "id": "resp_translation",
            "object": "response",
            "created_at": 0,
            "model": request["model"],
            "status": "completed",
            "service_tier": "default",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_translation",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(content),
                            "annotations": [],
                        }
                    ],
                }
            ],
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }


def verify_execution(resources, proof, originals):
    admin, runtime, *_ = resources
    owner = proof.owner
    service = OwnedReportTranslationService(
        lambda target: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )
    )
    bindings = [TranslationBinding.for_original(owner, raw) for raw in originals]
    with authorization_scope(proof):
        pending = service.read(owner, bindings[0].report_id)
        assert pending.attempt is None and pending.saved is None
        model = Wire(admin)
        result = service.execute(owner, bindings[0].report_id, client=model)
        assert result.attempt.progress == "completed"
        assert result.saved is not None and result.report.presentation is not None
        assert result.original == originals[0] and len(model.requests) == 1
        assert result.report.presentation.version == "joint-report-translation-v3"
        facts = result.report.report.structured_facts
        cited = {
            key
            for claim in result.report.report.report_claims
            for key in claim.fact_ids
        }
        retained = {fact.fact_id for fact in facts if fact.kind == "critic_entry"}
        assert retained - cited
        translated = {row.unit_id for row in result.report.presentation.translations}
        assert retained <= translated
        sent = json.loads(model.requests[0]["input"])["translation_units"]
        assert retained <= {row["unit_id"] for row in sent}
        assert service.read(owner, bindings[0].report_id) == result
        assert len(model.requests) == 1
        for prior in (None, uuid4(), result.attempt.attempt_id):
            try:
                service.execute(
                    owner, bindings[0].report_id, client=model, prior_attempt=prior
                )
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"
            else:
                raise AssertionError("A completed report was translated twice.")
        assert len(model.requests) == 1

        # Unknown identity remains global; known-unit numeric isolation is
        # covered by the normal product HTTP/SQL verifier.
        broken = Wire(admin, "identity")
        try:
            service.execute(owner, bindings[1].report_id, client=broken)
        except TranslationExecutionFailed as error:
            known = error.attempt
        else:
            raise AssertionError("A translation with unknown identity was published.")
        assert known.progress == "failed_after_settlement"
        assert known.settled_usd_nano > 0 and len(broken.requests) == 1
        pending = service.read(owner, bindings[1].report_id)
        assert pending.saved is None and pending.original == originals[1]
        cancelled_model = Wire(admin)
        try:
            service.execute(
                owner,
                bindings[1].report_id,
                client=cancelled_model,
                prior_attempt=known.attempt_id,
                cancelled=lambda: True,
            )
        except ResearchCostUnavailable:
            pass
        else:
            raise AssertionError("A cancelled request reserved a model operation.")
        assert service.read(owner, bindings[1].report_id).attempt == known

        try:
            service.execute(
                owner,
                bindings[1].report_id,
                client=cancelled_model,
                prior_attempt=known.attempt_id,
                cancelled=lambda: bool(cancelled_model.requests),
            )
        except TranslationExecutionFailed as error:
            cancelled = error.attempt
        else:
            raise AssertionError("A cancelled presentation was published.")
        assert cancelled.progress == "failed_after_settlement"
        assert cancelled.settled_usd_nano > 0 and len(cancelled_model.requests) == 1
        assert service.read(owner, bindings[1].report_id).original == originals[1]
        repaired = Wire(admin)
        result = service.execute(
            owner,
            bindings[1].report_id,
            client=repaired,
            prior_attempt=cancelled.attempt_id,
        )
        assert result.saved is not None and len(repaired.requests) == 1
        assert result.original == originals[1]
    print(
        "Translation service PG: original first, no SQL lock during model IO, "
        "settlement before identity validation, explicit-only retry, "
        "read-only reopen and cancellation PASS",
        flush=True,
    )

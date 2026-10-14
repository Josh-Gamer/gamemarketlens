"""Actual saved language revisions for the original fictional browser case."""

import json

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.report_translation_execution_cases import Wire as BaseWire
from tools.verification.strategy_language_fixture import presentation, wording


class Wire(BaseWire):
    def __init__(self, admin, language):
        super().__init__(admin)
        self.language = language

    def create(self, **request):
        response = super().create(**request)
        units = json.loads(request["input"])["translation_units"]
        response["output"][0]["content"][0]["text"] = json.dumps(
            {
                "translations": [
                    {
                        "unit_id": row["unit_id"],
                        "text": wording(row["original"], self.language),
                    }
                    for row in units
                ]
            }
        )
        return response


def seed(resources, proof, canonical, policy):
    admin, runtime, *_ = resources
    configured = ResearchCostPolicy.model_validate(
        {
            **policy.model_dump(mode="json"),
            "version": policy.version + ".translation-v1",
            "translation_output": 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            {"p": configured.model_dump_json()},
        )
    service = OwnedReportTranslationService(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )
    )
    report_id = JointReportExport.model_validate_json(canonical).report.report_id
    with authorization_scope(proof):
        for language in ("en", "zh-CN", "zh-TW"):
            wire = Wire(admin, language)
            saved = service.execute(
                proof.owner, report_id, client=wire, language=language, mode="add"
            )
            assert saved.saved is not None and len(wire.requests) == 1
            assert saved.saved.presentation == presentation(canonical, language)
            assert saved.original == canonical
            assert (
                service.read_language(proof.owner, report_id, language).saved
                == saved.saved
            )
    print(
        "Three actual saved language revisions seeded with offline wires.", flush=True
    )

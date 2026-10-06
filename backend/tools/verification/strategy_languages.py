"""Actual saved language revisions for the original fictional browser case."""

import json

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.report_translation_execution_cases import Wire as BaseWire

WORDS = {
    "IGDB lists developers: Fictional Studio.": (
        "IGDB 列出的开发者：Fictional Studio。",
        "IGDB 列出的開發者：Fictional Studio。",
    ),
    "IGDB lists platforms: PC (Microsoft Windows).": (
        "IGDB 列出的平台：PC (Microsoft Windows)。",
        "IGDB 列出的平台：PC (Microsoft Windows)。",
    ),
    "IGDB lists genres: Puzzle. IGDB reports game_type: Main Game.": (
        "IGDB 列出的类型：解谜。IGDB 报告的游戏类型：本体游戏。",
        "IGDB 列出的類型：解謎。IGDB 報告的遊戲類型：本體遊戲。",
    ),
    "IGDB lists game_modes: Co-operative.": (
        "IGDB 列出的游戏模式：合作。",
        "IGDB 列出的遊戲模式：合作。",
    ),
    "A cooperative orchard puzzle with short sessions.": (
        "一款单次游玩时间较短的合作果园解谜游戏。",
        "一款單次遊玩時間較短的合作果園解謎遊戲。",
    ),
}


def wording(original, language):
    return original if language == "en" else WORDS[original][language == "zh-TW"]


def presentation(raw, language):
    original = JointReportExport.model_validate_json(raw)
    return JointReportPresentation(
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=unit.unit_id,
                original_sha256=unit.sha256,
                text=wording(unit.original, language),
            )
            for unit in translation_sources(
                original.report.structured_facts,
                original.report.report_claims,
                original.critic_evidence,
            )
        ),
        untranslated_unit_ids=(),
        coverage="complete",
    )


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

"""Ordinal translations retain exact digits without changing the source report."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest

from game_market_intel.research_reports import joint_translation
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_translation import (
    JointTranslationContent,
    translate_joint_report,
    translation_instructions,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    TranslationSource,
)
from game_market_intel.research_reports.translation_anchors import (
    TranslationUnitFailure,
)
from tools.verification.publication_fixtures import canonical


@dataclass
class Reply:
    output_parsed: JointTranslationContent


class OrdinalModel:
    def __init__(self, language: ReportLanguage, omit_ordinal: bool) -> None:
        self.language = language
        self.omit_ordinal = omit_ordinal
        self.calls = 0

    @property
    def responses(self) -> OrdinalModel:
        return self

    def parse(self, **request: Any) -> Reply:
        self.calls += 1
        assert request["store"] is False
        payload = json.loads(request["input"])
        assert payload["report_language"] == self.language
        (unit,) = payload["translation_units"]
        tokens = {row["value"]: row["token"] for row in unit["protected_anchors"]}
        assert set(tokens) == {"2", "10", "15"}
        assert tokens["2"] + "nd half" in unit["original"]
        if self.language == "en":
            ordinal = "latter half" if self.omit_ordinal else tokens["2"] + "nd half"
            text = f"The {ordinal} lasts {tokens['10']} or {tokens['15']} hours."
        else:
            ordinal = "后半段" if self.language == "zh-CN" else "後半段"
            if not self.omit_ordinal:
                classifier = "个半程" if self.language == "zh-CN" else "個半程"
                ordinal = f"第{tokens['2']}{classifier}"
            hours = "小时" if self.language == "zh-CN" else "小時"
            text = f"{ordinal}：{tokens['10']}或{tokens['15']}{hours}。"
        return Reply(
            JointTranslationContent.model_validate_json(
                json.dumps(
                    {"translations": [{"unit_id": unit["unit_id"], "text": text}]}
                )
            )
        )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("omit_ordinal", [False, True])
def test_ordinal_wording_cannot_silently_drop_a_numeric_anchor(
    language: ReportLanguage, omit_ordinal: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    before = original.model_dump_json()
    source = TranslationSource(
        "fact-123456789abc", "The 2nd half lasts 10 or 15 hours.", (), True
    )
    monkeypatch.setattr(joint_translation, "translation_sources", lambda *_: (source,))
    model = OrdinalModel(language, omit_ordinal)
    admissions: list[str] = []

    def execute() -> JointReportPresentation:
        return translate_joint_report(
            original,
            language,
            client=model,
            model="synthetic-model",
            before_stage=lambda: admissions.append("admitted"),
        )

    if omit_ordinal:
        with pytest.raises(TranslationUnitFailure) as caught:
            execute()
        assert caught.value.unit_id == source.unit_id
        assert caught.value.counts == {
            "anchors_expected": 3,
            "anchors_missing": 1,
            "anchors_extra": 0,
            "unprotected_digits": 0,
            "malformed_prefixes": 0,
        }
    else:
        result = execute()
        assert result.coverage == "complete"
        assert result.untranslated_unit_ids == ()
        (translated,) = result.translations
        assert translated.original_sha256 == source.sha256
        assert all(value in translated.text for value in ("2", "10", "15"))
        if language != "en":
            half = "第2个半程" if language == "zh-CN" else "第2個半程"
            assert translated.text.startswith(half + "：")
            assert "或" in translated.text
        assert "[[GML_ANCHOR_" not in translated.text
        result.validate_sources((source,))
    assert admissions == ["admitted"]
    assert model.calls == 1
    assert original.model_dump_json() == before


def test_prompt_explains_ordinals_and_checks_each_unit_before_returning() -> None:
    instructions = translation_instructions()
    assert "Ordinal numbers are protected too." in instructions
    assert '"后半段" or "後半段"' in instructions
    assert '"个半程" (Simplified)' in instructions
    assert '"個半程" (Traditional)' in instructions
    assert 'weaken "half" into generic "部分"' in instructions
    assert "Never add a parenthetical duplicate" in instructions
    assert "Keep numeric alternatives as alternatives" in instructions
    assert "check each unit independently against its protected_anchors" in instructions
    assert "never remove the corresponding source content" in instructions

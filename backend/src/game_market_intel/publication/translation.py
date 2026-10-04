"""Translation navigation is bound to the original fact/claim appendix."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from game_market_intel.publication.model import Publication
    from game_market_intel.research_reports.report_language import ReportLanguage


def translation_label(
    language: ReportLanguage | None,
    key: Literal["original", "return", "appendix", "notice"],
) -> str:
    labels = {
        "en": {
            "original": "AI translation - read original in appendix",
            "return": "Return to translation",
            "appendix": "Original text",
            "notice": (
                "AI translations are presentation only. Original text and source "
                "attribution remain in the evidence appendix. Each translation "
                "links to its original; originals link back to every translated "
                "body occurrence. Missing translations remain explicitly original."
            ),
        },
        "zh-CN": {
            "original": "AI 翻译 - 查看附录原文",
            "return": "返回正文译文",
            "appendix": "原文",
            "notice": (
                "译文由 AI 生成，仅供阅读，不增加证据。原文与来源署名保留在证据附录中。"
                "正文译文可跳转到原文，附录可返回各处译文；未翻译的内容仍明确保留原文。"
            ),
        },
        "zh-TW": {
            "original": "AI 翻譯 - 查看附錄原文",
            "return": "返回正文譯文",
            "appendix": "原文",
            "notice": (
                "譯文由 AI 生成，僅供閱讀，不增加證據。原文與來源署名保留在證據附錄中。"
                "正文譯文可跳轉到原文，附錄可返回各處譯文；未翻譯的內容仍明確保留原文。"
            ),
        },
    }
    return labels[language or "en"][key]


def validate_translation_navigation(value: Publication) -> None:
    claims = {claim.key: claim for claim in value.claims}
    facts = {fact.key: fact for fact in value.facts}
    fact_readings: set[str] = set()
    targets: dict[str, str] = {}
    for section in value.sections:
        for block in section.blocks:
            original = block.original_reference
            if original is None:
                continue
            if value.report_language is None or original not in block.references:
                raise ValueError("Translation requires its original reference.")
            owned = [
                claims[key]
                for key in block.references
                if key in claims
                and claims[key].section == section.key
                and original
                == (
                    key
                    if claims[key].classification == "analysis_inference"
                    else claims[key].facts[0]
                )
            ]
            if not owned:
                fact = facts.get(original)
                if (
                    section.key != "professional_critic_evaluation"
                    or fact is None
                    or not fact.translation_reading
                    or fact.qualifications.split(" / ")[0] != "critic_entry"
                    or not fact.locator.startswith("/reviews/")
                    or not fact.locator.removeprefix("/reviews/").isascii()
                    or not fact.locator.removeprefix("/reviews/").isdecimal()
                    or original in fact_readings
                ):
                    raise ValueError("Translation has no owned reading occurrence.")
                fact_readings.add(original)
            for claim in owned:
                expected = (
                    claim.key
                    if claim.classification == "analysis_inference"
                    else claim.facts[0]
                )
                if original != expected or claim.key in targets:
                    raise ValueError("Translation reading ownership is ambiguous.")
                targets[claim.key] = original
    for claim in value.claims:
        needs_original = targets.get(claim.key) == claim.key
        if (claim.original_text is not None) != needs_original:
            raise ValueError("Translated inference requires its original text.")
    for fact in value.facts:
        expected_returns = tuple(
            claim.key for claim in value.claims if targets.get(claim.key) == fact.key
        )
        if (
            fact.translation_claims != expected_returns
            or fact.translation_reading != (fact.key in fact_readings)
            or (fact.translation_reading and expected_returns)
        ):
            raise ValueError("Original requires every exact translation return link.")
    for block in value.highlights:
        if block.original_reference is not None and not any(
            targets.get(key) == block.original_reference for key in block.references
        ):
            raise ValueError("Translated highlight has no complete reading target.")
    if any(block.original_reference is not None for block in value.outcomes):
        raise ValueError("Source outcomes are not model-translated evidence.")

"""Bind reviewer evidence and visible source credits to the saved report."""

import json

from game_market_intel.publication.reader import critic_owner, offer_owner
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage

from .content import Row, source_record

PARAPHRASE_CREDIT: dict[ReportLanguage, str] = {
    "en": "Paraphrase of one Steam player's comment",
    "zh-CN": "转述一位 Steam 玩家的评论",
    "zh-TW": "轉述一位 Steam 玩家的評論",
}

_NAMES = {
    "igdb": ("IGDB catalogue", "IGDB 档案", "IGDB 資料"),
    "opencritic": (
        "Critic review recorded by OpenCritic",
        "OpenCritic 收录的媒体评价",
        "OpenCritic 收錄的媒體評價",
    ),
    "steam_store": ("Steam store description", "Steam 商店简介", "Steam 商店簡介"),
    "itad": (
        "Historical offer recorded by IsThereAnyDeal",
        "IsThereAnyDeal 记录的历史报价",
        "IsThereAnyDeal 記錄的歷史報價",
    ),
}


def critic_review_evidence(original: JointReportExport, evidence: Row) -> Row:
    """Expose the cited review's own snippet and score fields in the model packet."""
    projected = evidence.copy()
    sources = {source.source_id: source for source in original.report.source_records}
    for fact in original.report.structured_facts:
        if fact.kind != "critic_entry" or fact.fact_id not in evidence:
            continue
        record = evidence[fact.fact_id]
        if not fact.model_eligible or record != source_record(
            fact, sources[fact.source_id]
        ):
            raise ValueError(
                "The critic evidence differs from the permitted saved entry."
            )
        # The report validator binds this JSON to the original review at its locator.
        # Decode the exact saved fields once, without duplicating the excerpt.
        bound = record.copy()
        bound["critic_review"] = json.loads(bound.pop("statement"))
        projected[fact.fact_id] = bound
    return projected


def review_credits(
    original: JointReportExport,
    units: Row,
    evidence: Row,
    *,
    attribute_critic_analysis: bool = False,
    include_store: bool = False,
) -> dict[str, tuple[str, str, str]]:
    """Attribute reviewed passages only through the sources bound to this report."""
    credits = {}
    facts = {f.fact_id: f for f in original.report.structured_facts}
    claims = {c.claim_id: c for c in original.report.report_claims}
    for key, unit in units.items():
        refs = unit["support"] + unit["contrary"]
        if key in claims and len(refs) == 1:
            ref = refs[0]
            fact = facts.get(ref)
            claim = claims[key]
            if (
                fact is None
                or not fact.model_eligible
                or claim.fact_ids != (ref,)
                or claim.classification != unit["classification"]
                or unit["contrary"]
                or not all(
                    evidence[ref].get(field) == getattr(fact, field)
                    for field in ("source_id", "stream", "kind", "locator")
                )
            ):
                continue
            if include_store and fact.stream == "itad" and fact.kind == "offer":
                pricing = original.pricing
                offer = offer_owner(original, fact)
                stores = {(61, "Steam"), (35, "GOG")}
                if (
                    not pricing
                    or not offer
                    or fact.statement != evidence[ref].get("statement")
                    or (offer.shop.id, offer.shop.name) not in stores
                ):
                    raise ValueError("Historical offer lacks a verified store.")
                context = f"{offer.shop.name} · {pricing.binding.country}"
                en, cn, tw = _NAMES["itad"]
                credits[key] = (
                    f"{en} · {context}",
                    f"{cn} · {context}",
                    f"{tw} · {context}",
                )
                continue
            outlet = critic_owner(original, fact)
            if outlet is None:
                continue
            name = outlet.outlet_name
            if claim.classification == "analysis_inference":
                if (
                    attribute_critic_analysis
                    and unit["draft"] == claim.statement
                    and evidence[ref].get("statement") == fact.statement
                ):
                    credits[key] = (
                        f"Report analysis of a review by {name} via OpenCritic",
                        f"报告分析，依据 OpenCritic 收录的 {name} 评价",
                        f"報告分析，依據 OpenCritic 收錄的 {name} 評價",
                    )
            else:
                credits[key] = (
                    f"{name} review, recorded by OpenCritic",
                    f"{name} 媒体评价，OpenCritic 收录",
                    f"{name} 媒體評價，OpenCritic 收錄",
                )
        elif key.startswith("f-") and refs:
            streams = set()
            for ref in refs:
                record = evidence[ref]
                fact = facts.get(record.get("original_fact_id"))
                if (
                    fact is None
                    or not fact.model_eligible
                    or record.get("subject_id") != "subject-0"
                    or ref != f"e-0-{fact.fact_id}"
                    or record.get("source_id") != f"s-0-{fact.source_id}"
                    or record.get("locator") != fact.locator
                    or record.get("model_allowed") is not True
                ):
                    break
                streams.add(fact.stream)
            else:
                if streams == {"steam_reviews"}:
                    credits[key] = (
                        "Analysis based on Steam player feedback",
                        "依据 Steam 玩家评论的分析",
                        "依據 Steam 玩家評論的分析",
                    )
                elif streams == {"steam_store"}:
                    credits[key] = (
                        "Analysis based on the Steam store description",
                        "依据 Steam 商店介绍的分析",
                        "依據 Steam 商店介紹的分析",
                    )
    return credits


def bound_steam_quote(original: JointReportExport, unit: Row, evidence: Row) -> bool:
    """Match this quotation with the eligible Steam fact in the saved report."""
    refs = unit["support"]
    if unit["classification"] != "quotation" or len(refs) != 1 or unit["contrary"]:
        return False
    ref = refs[0]
    fact = next((f for f in original.report.structured_facts if f.fact_id == ref), None)
    record = evidence.get(ref)
    if (
        fact is None
        or not fact.model_eligible
        or fact.stream != "steam_reviews"
        or fact.kind != "player_text"
        or unit["draft"] != fact.statement
        or record is None
        or not all(
            record.get(field) == getattr(fact, field)
            for field in (
                "source_id",
                "stream",
                "kind",
                "locator",
                "statement",
                "language",
                "polarity",
            )
        )
    ):
        return False
    return any(
        claim.claim_id == unit["unit_id"]
        and claim.classification == "quotation"
        and claim.fact_ids == (ref,)
        and claim.statement == unit["draft"]
        for claim in original.report.report_claims
    )


def can_review_feedback_placement(
    original: JointReportExport,
    unit: Row,
    evidence: Row,
    language: ReportLanguage,
    visible_credit: str | None,
    *,
    revised_wording: str | None = None,
) -> bool:
    if not (
        unit["section"] in {"strengths", "weaknesses_and_player_pain_points"}
        and visible_credit
        and any(
            s.section_id == "player_feedback_themes" for s in original.report.sections
        )
        and bound_steam_quote(original, unit, evidence)
    ):
        return False
    if revised_wording is None:
        expected = unit.get("source_credits", {}).get(language)
        return isinstance(expected, str) and visible_credit == expected
    # A paraphrase or translation can change the label, never the speaker.
    if not isinstance(revised_wording, str) or not revised_wording.strip():
        return False
    return visible_credit == credit(
        unit,
        evidence,
        language,
        {"reading": revised_wording},
        use_source_statement=True,
        paraphrased=True,
    )


def revisable_steam_quote(
    original: JointReportExport, unit: Row, vote: Row, evidence: Row
) -> bool:
    """An unsupported generalization may still have a directly witnessed reading."""
    return (
        vote["action"] == "revise"
        and vote["reason"] == "unsupported"
        and vote["evidence_ids"] == unit["support"]
        and bound_steam_quote(original, unit, evidence)
    )


def credit(
    unit: Row,
    evidence: Row,
    lang: ReportLanguage,
    reading: Row,
    *,
    use_source_statement: bool = False,
    paraphrased: bool = False,
    attribute_critic_analysis: bool = False,
) -> str | None:
    if (
        not unit["unit_id"].startswith("claim-")
        or len(unit["support"]) != 1
        or unit["contrary"]
    ):
        return None
    record = evidence[unit["support"][0]]
    family = record["stream"]
    index = ("en", "zh-CN", "zh-TW").index(lang)
    if family in _NAMES:
        if (
            attribute_critic_analysis
            and family == "opencritic"
            and unit["classification"] == "analysis_inference"
        ):
            return ("Report analysis", "报告分析", "報告分析")[index]
        return _NAMES[family][index]
    if family != "steam_reviews" or unit["classification"] != "quotation":
        return None
    speaker = (
        "One Steam player's comment",
        "一位 Steam 玩家的评论",
        "一位 Steam 玩家的評論",
    )[index]
    display = reading["reading"]
    original = record.get("statement") if use_source_statement else reading["original"]
    if paraphrased and display != original:
        speaker = PARAPHRASE_CREDIT[lang]
    if not isinstance(display, str) or not isinstance(original, str):
        return speaker
    source = {"english": "en", "schinese": "zh-CN"}.get(record.get("language"))
    original_has_han = any("\u3400" <= char <= "\u9fff" for char in original)
    if source and original_has_han != (source == "zh-CN"):
        return speaker
    if source == lang and display == original:
        return speaker + (" · original wording", " · 原文", " · 原文")[index]
    if use_source_statement:
        display_has_han = any("\u3400" <= char <= "\u9fff" for char in display)
        if display_has_han != (lang != "en"):
            return speaker
    if source and source != lang and display != original:
        labels = (
            ("translated from English", "译自英文", "譯自英文")
            if source == "en"
            else ("translated from Simplified Chinese", "译自简体中文", "譯自簡體中文")
        )
        return speaker + " · " + labels[index]
    return speaker

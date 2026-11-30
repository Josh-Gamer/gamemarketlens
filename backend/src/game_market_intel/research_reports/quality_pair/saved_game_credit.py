"""Source credits for saved passages and their reviewed language editions."""

from game_market_intel.publication.reader import critic_owner
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage

from .content import Row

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


def review_credits(
    original: JointReportExport, units: Row, evidence: Row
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
            outlet = critic_owner(original, fact)
            if outlet and claim.classification != "analysis_inference":
                name = outlet.outlet_name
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


def credit(unit: Row, evidence: Row, lang: ReportLanguage, reading: Row) -> str | None:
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
        return _NAMES[family][index]
    if family != "steam_reviews" or unit["classification"] != "quotation":
        return None
    speaker = (
        "One Steam player's comment",
        "一位 Steam 玩家的评论",
        "一位 Steam 玩家的評論",
    )[index]
    display = reading["reading"]
    if not isinstance(display, str) or not isinstance(reading["original"], str):
        return speaker
    source = {"english": "en", "schinese": "zh-CN"}.get(record.get("language"))
    original_has_han = any("\u3400" <= char <= "\u9fff" for char in reading["original"])
    if source and original_has_han != (source == "zh-CN"):
        return speaker
    if source == lang and display == reading["original"]:
        return speaker + (" · original wording", " · 原文", " · 原文")[index]
    if source and source != lang and display != reading["original"]:
        labels = (
            ("translated from English", "译自英文", "譯自英文")
            if source == "en"
            else ("translated from Simplified Chinese", "译自简体中文", "譯自簡體中文")
        )
        return speaker + " · " + labels[index]
    return speaker

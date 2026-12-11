"""Check source attribution and flag possible script mismatches."""

from functools import lru_cache

from ..joint_report import JointReportExport
from ..report_language import ReportLanguage
from .content import Row
from .editions import LOCALE

CHECKS = (
    "Check each localized wording against its cited text. Script hints are only "
    "questions: verify the requested Chinese script in context. Protect names, "
    "titles, literal originals and shared glyphs. Never reject solely on a hint. "
    "A copied comment may need translation; return just that reading for repair. "
    "Do not intensify comparisons or turn a personal view into consensus. Name "
    "the verified source of a historical price, keep its date, store, territory, "
    "currency and platform. Different snapshots do not establish simultaneity. "
    "Preserve player comparisons even without controlled measurements; identify "
    "what remains unverified. Keep supported directions of comparison without "
    "inventing a ranking. State the specific defect in a returned passage."
)

_PRICE = (
    "Analysis of historical prices from IsThereAnyDeal",
    "依据 IsThereAnyDeal 历史报价的分析",
    "依據 IsThereAnyDeal 歷史報價的分析",
)


def price_credit(
    original: JointReportExport, row: Row, evidence: Row, lang: ReportLanguage
) -> str | None:
    """Require one eligible source across all evidence roles."""
    refs = row["support"] + row["contrary"]
    if not row["unit_id"].startswith("f-") or not row["support"]:
        return None
    facts = {f.fact_id: f for f in original.report.structured_facts}
    records = {s.source_id: s for s in original.report.source_records}
    owner = None
    for ref in refs:
        e = evidence[ref]
        fact = facts.get(e.get("original_fact_id"))
        if not fact or fact.stream != "itad" or not fact.model_eligible:
            return None
        source = records.get(fact.source_id)
        if (
            not source
            or owner not in (None, fact.source_id)
            or ref != f"e-0-{fact.fact_id}"
            or e.get("evidence_id") != ref
            or e.get("subject_id") != "subject-0"
            or e.get("source_id") != f"s-0-{fact.source_id}"
            or e.get("locator") != fact.locator
            or e.get("source_url") != source.canonical_url
            or e.get("attribution") != source.attribution
            or not all(
                e.get(k) is True
                for k in ("model_allowed", "web_allowed", "pdf_allowed")
            )
        ):
            return None
        owner = fact.source_id
    return _PRICE[tuple(LOCALE).index(lang)]


@lru_cache(maxsize=4096)
def _distinctive(char: str, target: str) -> bool:
    # Repertoire differences only hint at a possible script mix. Names and
    # characters absent from both older repertoires are never converted.
    other = "big5" if target == "gb2312" else "gb2312"
    return not char.encode(target, "ignore") and bool(char.encode(other, "ignore"))


def script_checks(row: Row, evidence: Row, lang: ReportLanguage) -> Row:
    if lang == "en":
        return {}
    draft = row["draft"]
    fields = draft if isinstance(draft, dict) else {"text": draft}
    declared_original = row.get("reader_visible_source_credit", "").endswith(" · 原文")
    original = None
    if len(row["support"]) == 1 and not row["contrary"]:
        original = evidence[row["support"][0]].get("statement")
    target = "big5" if lang == "zh-TW" else "gb2312"
    checks = {}
    for field, text in fields.items():
        if not isinstance(text, str) or field == "priority":
            continue
        if declared_original and original == text:
            continue
        symbols = dict.fromkeys(
            c for c in text if "\u3400" <= c <= "\u9fff" and _distinctive(c, target)
        )
        if symbols:
            checks[field] = "".join(list(symbols)[:12])
    return checks


def prepare(
    original: JointReportExport, row: Row, evidence: Row, lang: ReportLanguage
) -> Row:
    prepared = dict(row)
    if not row.get("reader_visible_source_credit"):
        label = price_credit(original, row, evidence, lang)
        if label:
            prepared["reader_visible_source_credit"] = label
            prepared["source_credits"] = {**row.get("source_credits", {}), lang: label}
    return prepared


def annotate(
    row: Row, evidence: Row, lang: ReportLanguage, *, check_comparison: bool = False
) -> Row:
    checks = script_checks(row, evidence, lang)
    annotated = {**row, "script_hints": checks} if checks else row
    if not check_comparison or row.get("section") != "competitor_comparison":
        return annotated
    refs = row["support"] + row["contrary"]
    subjects: set[str] = set()
    for ref in refs:
        record = evidence[ref]
        subject = record.get("subject_id")
        if not (
            isinstance(subject, str)
            and ref == f"e-profile-{subject}-summary"
            and record.get("evidence_id") == ref
            and record.get("source_id") == f"s-profile-{subject}"
            and record.get("original_fact_id") == "profile-summary"
            and record.get("locator") == "/profile/summary"
            and record.get("attribution") == "IGDB"
        ):
            return annotated
        subjects.add(subject)
    if len(subjects) < 2:
        return annotated
    return {**annotated, "comparison_basis": "game_descriptions"}

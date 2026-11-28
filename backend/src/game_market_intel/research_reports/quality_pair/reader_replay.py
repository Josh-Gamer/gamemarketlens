"""Replay checked editorial changes on one saved language edition, offline.

The editorial plan and its digests come from the person checking the saved
sources and the final reviewer. No model verdict or saved report is rewritten.
Run with python -m ...quality_pair.reader_replay using a JSON object on stdin.
"""

import json
import sys
from typing import Literal

from game_market_intel.research_reports.strategy_contract import fingerprint

from .content import Closed, Row, edition


class ReaderEdit(Closed):
    # A reviewer may have examined the equivalent copy in another section.
    reviewed_id: str
    unit_id: str
    evidence_ids: list[str]
    section: str
    stage: Literal["first", "final"]
    reason: Literal["outside_section", "missing_qualification", "supported"]


class CheckedEdition(Closed):
    language: Literal["en", "zh-CN", "zh-TW"]
    original_sha256: str
    baseline_sha256: str
    canonical_sha256: str
    first_review_sha256: str
    final_review_sha256: str
    edits: list[ReaderEdit]
    # Pairs are ordered as (copy, preferred final reader location).
    duplicates: list[tuple[str, str]]


def source_label(source: str, language: str, row: Row) -> str:
    """Render a scoped source credit without rewriting the reviewed prose."""
    index = ("en", "zh-CN", "zh-TW").index(language)
    labels = {
        "itad_gog": (
            "Historical GOG offer recorded by IsThereAnyDeal",
            "IsThereAnyDeal 记录的 GOG 历史报价",
            "IsThereAnyDeal 記錄的 GOG 歷史報價",
        ),
        "igdb": ("IGDB catalogue", "IGDB 档案", "IGDB 資料"),
        "steam_store": ("Steam store description", "Steam 商店简介", "Steam 商店簡介"),
        "steam_review_en": (
            "One Steam player · English original",
            "一位 Steam 玩家的评论 · 英文原文的译文",
            "一位 Steam 玩家的評論 · 譯自英文",
        ),
        "steam_review_zh_cn": (
            "One Steam player · translated from Simplified Chinese",
            "一位 Steam 玩家的评论 · 简体中文原文",
            "一位 Steam 玩家的評論 · 簡體中文原評的繁體譯文",
        ),
    }
    if source not in labels:
        raise ValueError("Source credit has no verified mapping.")
    if source in ("steam_review_en", "steam_review_zh_cn"):
        original_language = "en" if source == "steam_review_en" else "zh-CN"
        if (row["original"] == row["reading"]) != (original_language == language):
            raise ValueError("Source language and displayed quotation disagree.")
    return labels[source][index]


def repair_edition(
    baseline: Row, review: Row, canonical: Row, plan: CheckedEdition
) -> Row:
    """Keep checked prose and references intact; change only labels and placement."""
    lang = plan.language
    if review["rewrites"] or review["independent_review"]:
        raise ValueError("A rewritten edition requires its checked final readings.")
    first = review["first_review"]
    final = review["final"][lang]
    if (
        review["original_sha256"] != plan.original_sha256
        or baseline["language"] != lang
        or fingerprint({k: v for k, v in baseline.items() if k != "edition_sha256"})
        != plan.baseline_sha256
        or baseline["edition_sha256"] != plan.baseline_sha256
        or fingerprint(canonical) != plan.canonical_sha256
        or fingerprint(first) != plan.first_review_sha256
        or fingerprint(final) != plan.final_review_sha256
    ):
        raise ValueError("Editorial plan belongs to different material or decisions.")
    rows = {u["unit_id"]: u for u in baseline["units"]}
    previous = final["locations"]
    if len(rows) != len(baseline["units"]) or rows.keys() != previous.keys():
        raise ValueError("Incomplete original edition.")

    def equivalent(a: str, b: str) -> bool:
        left, right = rows[a], rows[b]
        return (
            a in canonical
            and b in canonical
            and canonical[a].get("credit") == canonical[b].get("credit")
            and canonical[a]["kind"] == canonical[b]["kind"]
            and canonical[a]["wording_hash"] == canonical[b]["wording_hash"]
            and left["original"] == right["original"]
            and left["reading"] is not None
            and left["reading"] == right["reading"]
            and bool(left["fact_ids"])
            and left["fact_ids"] == right["fact_ids"] == canonical[a]["refs"]
            and left["fact_ids"] == canonical[b]["refs"]
        )

    body: Row = {}
    for key, location in previous.items():
        if location["action"] == "retain":
            vote = final["decisions"][key]
            row = rows[key]
            if (
                vote["action"] != "accept"
                or row["reading"] is None
                or not row["fact_ids"]
                or set(vote["evidence_ids"]) != set(row["fact_ids"])
            ):
                raise ValueError(
                    "Existing location lost its accepted wording or evidence."
                )
            body[key] = {**row, "section": location["section"], "label": ""}

    changed: set[str] = set()
    for edit in plan.edits:
        key, checked = edit.unit_id, edit.reviewed_id
        voted = first if edit.stage == "first" else final
        vote = voted["decisions"].get(checked, {})
        expected_action = "accept" if edit.reason == "supported" else "revise"
        if (
            key in changed
            or not equivalent(key, checked)
            or edit.evidence_ids != rows[key]["fact_ids"]
            or set(vote.get("evidence_ids", [])) != set(edit.evidence_ids)
            or (vote.get("action"), vote.get("reason"))
            != (expected_action, edit.reason)
        ):
            raise ValueError(
                "The editorial correction lacks its specific reviewed basis."
            )
        if edit.stage == "first":
            if (
                edit.reason != "outside_section"
                or key != checked
                or key in final["decisions"]
                or key in final["invalid"]
                or edit.section != "player_feedback_themes"
                or canonical[key]["kind"] != "quotation"
            ):
                raise ValueError(
                    "A placement correction cannot override a final decision."
                )
        elif edit.section != canonical[key]["section"]:
            raise ValueError("An attribution correction cannot move reviewed content.")
        changed.add(key)
        credit = source_label(canonical[key]["credit"], lang, rows[key])
        body[key] = {**rows[key], "section": edit.section, "label": credit}

    # Resolve only against a final, cited body location. Never mutate a target
    # while it is serving as the verified destination of another copy.
    copies = dict(plan.duplicates)
    if len(copies) != len(plan.duplicates) or copies.keys() & set(copies.values()):
        raise ValueError(
            "Duplicate destinations must be distinct from the removed copies."
        )
    locations: Row = {}
    for copy, target in copies.items():
        if target not in body or not equivalent(copy, target):
            raise ValueError("Duplicate has no equivalent cited final destination.")
        locations[copy] = {
            "action": "duplicate",
            "retained": target,
            "section": body[target]["section"],
        }
    for copy in copies:
        body.pop(copy, None)
    for key in rows.keys() - locations.keys():
        if key in body:
            locations[key] = {"action": "retain", "section": body[key]["section"]}
        elif previous[key]["action"] == "exclude":
            locations[key] = previous[key]
        else:
            raise ValueError("A previously readable item has no final location.")
    return edition(
        language=lang, units=[body[k] for k in rows if k in body], locations=locations
    )


def main() -> None:
    payload = json.load(sys.stdin)
    result = {
        lang: repair_edition(
            payload["baseline"][lang],
            payload["review"],
            payload["canonical"],
            CheckedEdition.model_validate_json(json.dumps(plan)),
        )
        for lang, plan in payload["plans"].items()
    }
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()

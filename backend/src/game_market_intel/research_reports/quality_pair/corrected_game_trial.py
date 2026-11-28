"""Build corrected OpenTTD first-pass packets from the original and paid baseline.
No provider client. A duplicate choice requires equal material in the actual draft
and the canonical input. Raw reviews and localized text remain in memory.
"""

import json
from collections.abc import Generator

from game_market_intel.research_reports.quality_pair.edition_review import (
    decision_input,
    review,
)
from game_market_intel.research_reports.quality_pair.reader_replay import source_label
from game_market_intel.research_reports.strategy_contract import fingerprint

from .content import Row
from .core import Answer
from .corrected_game_manifest import BASELINES, FIRST
from .edition_review import final_locations
from .workflow import Awaiting

LANGS = ("en", "zh-CN", "zh-TW")
LOW_SPEC = "claim-ecc12e45b6d6"
LABELS = {
    "fact-d89fc6de29c8": "itad_gog",
    "fact-5179b8677d7e": "igdb",
    "fact-375b882d1431": "igdb",
    "fact-0471bfeeb948": "igdb",
    "fact-924dcc02971e": "igdb",
    "fact-7d57def811a5": "igdb",
    "fact-a98e866d0ca9": "steam_store",
    "fact-3703283a7ca6": "steam_review_en",
    "fact-9c9d72108906": "steam_review_en",
    "fact-1cfecd8a8a98": "steam_review_en",
    "fact-0c9db662afbb": "steam_review_en",
    "fact-38dc7947f406": "steam_review_zh_cn",
    "fact-6d3fb275c15c": "steam_review_zh_cn",
}


def corrected_material(old: Row, baselines: Row) -> tuple[Row, Row, Row]:
    items: Row = {}
    evidence: Row = {}
    for bound in old["units"]:
        unit = {
            k: v
            for k, v in bound.items()
            if k not in ("eligible_duplicate_locations", "evidence")
        }
        key = unit["unit_id"]
        if key in items:
            raise ValueError("Duplicate input ID.")
        for ref, value in bound["evidence"].items():
            if ref in evidence and value != evidence[ref]:
                raise ValueError("Inconsistent evidence.")
            evidence[ref] = value
        if key == LOW_SPEC:
            if (
                unit["support"] != ["fact-0c9db662afbb"]
                or unit["section"] != "strengths"
            ):
                raise ValueError("Unbound placement correction.")
            unit["section"] = "player_feedback_themes"
        family = (
            LABELS.get(unit["support"][0])
            if len(unit["support"]) == 1 and key.startswith("claim-")
            else None
        )
        if family:
            if unit["contrary"]:
                raise ValueError("Attribution lost its original reference.")
            unit["source_family"] = family
        items[key] = unit
    if len(items) != 28 or sum(k.startswith("claim-") for k in items) != 23:
        raise ValueError("Incomplete common input.")
    translated = {}
    for lang in LANGS:
        baseline = baselines[lang]
        if baseline["edition_sha256"] != BASELINES[lang]:
            raise ValueError("Baseline edition differs from the saved trial.")
        by_id = {u["unit_id"]: u for u in baseline["units"]}
        if len(baseline["units"]) != 28 or by_id.keys() != items.keys():
            raise ValueError("Incomplete reader edition.")
        rows = {}
        for key, unit in items.items():
            row = by_id[key]
            family = unit.get("source_family")
            if row["reading"] is None or set(row["fact_ids"]) != set(
                unit["support"] + unit["contrary"]
            ):
                raise ValueError("Unbound baseline reading.")
            rendered = {**unit, "draft": row["reading"]}
            if family:
                rendered["reader_visible_source_credit"] = source_label(
                    family, lang, row
                )
            rows[key] = rendered
        translated[lang] = rows
    return items, translated, evidence


type Flow = Generator[Awaiting, Answer, tuple[Row, Row]]


def first_packet(items: Row, evidence: Row, parent: str) -> Flow:
    query = decision_input("OpenTTD", parent, list(items.values()), evidence)
    return review(
        34,
        query,
        items,
        "Review the supplied readings as report content. Source family and section "
        "are part of the presentation; individual player testimony does not "
        "establish a general product claim.",
    )


def final_packet(
    lang: str,
    items: Row,
    translated: Row,
    evidence: Row,
    first_hash: str,
    first: Row,
    invalid: Row,
) -> Flow | None:
    eligible = [
        translated[lang][k]
        for k in items
        if k in first
        and (first[k]["action"] == "accept" or first[k]["reason"] == "duplicate")
    ]
    if set(first) | set(invalid) != set(items) or set(first) & set(invalid):
        raise ValueError("Incomplete common first review.")
    if not eligible:
        return None
    query = decision_input(
        "OpenTTD", fingerprint([first_hash, lang]), eligible, evidence
    )
    return review(
        35 + LANGS.index(lang),
        query,
        items,
        f"Review the {lang} edition as the reader sees it. Read each visible credit "
        "with its paragraph. Check any claimed omission against the supplied wording. "
        "Evaluate source, translation, scope and the complete meaning of mixed "
        "feedback. Only reference a duplicate destination that will remain cited "
        "and readable.",
    )


def run(previous: Flow, answers: list[Answer], editions: Row) -> Flow:
    try:
        pending = next(previous)
        if len(answers) != 4:
            raise ValueError("Missing shared receipts.")
        for ordinal, answer in enumerate(answers, 24):
            if pending.ordinal != ordinal:
                raise ValueError("Baseline receipt out of order.")
            pending = previous.send(answer)
        if pending.ordinal != 28:
            raise ValueError("Baseline did not reach the original first review.")
        items, translated, evidence = corrected_material(
            json.loads(pending.packet.wire["input"]), editions["baseline"]
        )
        parent = pending.packet.fingerprint
    finally:
        previous.close()
    first_flow = first_packet(items, evidence, parent)
    request = next(first_flow)
    if request.packet.fingerprint != FIRST:
        raise ValueError("Corrected first review differs from the authorized request.")
    answer = yield request
    try:
        first_flow.send(answer)
    except StopIteration as done:
        first, errors = done.value
    else:
        raise ValueError("Unexpected content review continuation.")
    proof: Row = {"first_review": {"decisions": first, "errors": errors}, "final": {}}
    editions["review_progress"] = proof
    excluded = {
        **errors,
        **{
            k: v["explanation"]
            for k, v in first.items()
            if v["action"] != "accept" and v["reason"] != "duplicate"
        },
    }
    for lang in LANGS:
        flow = final_packet(
            lang, items, translated, evidence, fingerprint(answer.value), first, errors
        )
        votes, invalid = (yield from flow) if flow is not None else ({}, {})
        result = final_locations(
            items, translated[lang], votes, {**excluded, **invalid}
        )
        proof["final"][lang] = {
            "decisions": votes,
            "invalid": invalid,
            "locations": result["locations"],
        }
        editions["candidate"][lang] = result["published"]
    del editions["review_progress"]
    return editions, proof

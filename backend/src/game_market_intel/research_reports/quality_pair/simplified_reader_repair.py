"""Bind four revised readings to the full language verdict."""

from collections.abc import Generator
from datetime import date
from decimal import Decimal

from ..strategy_numeric_facts import NumericCatalog
from . import hollow_simplified_manifest as plan
from . import language_final
from .content import Row
from .core import Answer
from .edition_review import (
    checked_language_final,
    decision_input,
    duplicate_options,
    review_packet,
)
from .saved_trial import _ask
from .workflow import Awaiting


def qualified_readings(units: Row, catalog: NumericCatalog) -> Row:
    """Use the authorized numeric fact for each changed reading."""
    changed = {}
    for key, (fact_id, meaning) in plan.FIELDS.items():
        unit = units[key]
        if unit["support"] != [fact_id] or unit["contrary"]:
            raise ValueError("Different source for a returned reading.")
        matches = [
            f
            for f in catalog.facts
            if f.subject_id == "subject-0"
            and f.evidence_id == f"e-0-{fact_id}"
            and f.meaning == meaning
        ]
        if len(matches) != 1:
            raise ValueError("The returned item needs its exact source field.")
        fact = matches[0]
        value = fact.value
        if meaning == "release_date":
            if (
                type(value) is not date
                or fact.unit != "calendar_date"
                or fact.qualification != "source_release_date"
            ):
                raise ValueError("Unverified IGDB release date.")
            wording = (
                f"据 IGDB 记录，本作首次发行于 {value.year} 年 "
                f"{value.month} 月 {value.day} 日（UTC）。"
            )
        else:
            if (
                not isinstance(value, Decimal)
                or fact.qualification != "critic_denominator_unknown"
            ):
                raise ValueError("Unverified OpenCritic measure.")
            if meaning == "top_critic_average" and fact.unit == "score_100":
                metric = f"顶级媒体均分约为 {value:.2f}/100"
            elif meaning == "recommend_percent" and fact.unit == "percent":
                metric = f"媒体推荐率约为 {value:.2f}%"
            else:
                raise ValueError("OpenCritic metric and unit differ.")
            wording = (
                f"在本报告保存的 OpenCritic 跨平台汇总中，{metric}。"
                "来源未列出参与该项统计的媒体数量。"
            )
        changed[key] = {**unit, "draft": wording}
    return changed


def run(
    prior: Answer, query: Row, canonical: Row, instruction: str, catalog: NumericCatalog
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    options = duplicate_options(query, canonical)
    original, old_material = review_packet(query, options, instruction)
    compact, _ = review_packet(query, options, instruction, compact=True)
    if prior.request_hash != plan.REQUEST or prior.request_hash != compact.fingerprint:
        raise ValueError("The Simplified Chinese predecessor request differs.")
    try:
        checked_language_final(prior.value, compact, original, old_material)
    except language_final.UnusableLanguageFinal as rejected:
        frozen = rejected.checked
        if (
            len(frozen) != 34
            or set(rejected.errors) != plan.FIELDS.keys()
            or any(
                reason != "No retained matching duplicate."
                for reason in rejected.errors.values()
            )
        ):
            raise ValueError(
                "Different unresolved Simplified Chinese readings."
            ) from None
    else:
        raise ValueError("The previous language final was usable.")

    by_id = {u["unit_id"]: u for u in query["units"]}
    changed = qualified_readings(by_id, catalog)
    all_rows = [changed.get(k, row) for k, row in by_id.items()]
    revised = decision_input(
        query["subject"], old_material["edition_sha256"], all_rows, query["evidence"]
    )
    choices = duplicate_options(revised, canonical)
    scope = decision_input(
        query["subject"],
        revised["edition_sha256"],
        list(changed.values()),
        query["evidence"],
    )
    # No pending row is a retained destination. If both dates pass, the final
    # location resolver keeps the game profile and links the summary to it.
    available = {
        k: [d for d in choices[k] if frozen.get(d, {}).get("action") == "accept"]
        for k in changed
    }
    packet, four = review_packet(
        scope,
        available,
        "Assess each revised Simplified Chinese passage against its own source. "
        "Judge the two first-release passages on their evidence. The edition will "
        "merge equal accepted passages in the game profile after review. Check "
        "the OpenCritic average and recommendation rate separately, including "
        "rounding, units, mixed platforms and the unknown denominator. A paragraph "
        "returned for revision cannot retain a duplicate.",
        compact=True,
    )
    reply = yield from _ask(plan.NODE.ordinal, packet)
    result = packet.validate(reply.value).model_dump(mode="json", by_alias=True)
    if result["edition_sha256"] != four["edition_sha256"]:
        raise ValueError("The four reviewed readings differ.")
    full, bound = review_packet(revised, choices, instruction)
    final, _ = review_packet(revised, choices, instruction, compact=True)
    combined = {
        "edition_sha256": bound["edition_sha256"],
        "decisions": {**prior.value["decisions"], **result["decisions"]},
    }
    votes = checked_language_final(combined, final, full, bound)
    if any(votes[k] != vote for k, vote in frozen.items()):
        raise ValueError("Previously verified language decisions changed.")
    return votes, changed

"""One deterministic, finite paired report. No provider, database or network access
here.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    matching_language_units,
)
from game_market_intel.research_reports.quality_study_packets import (
    ContentReview,
    Review,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.research_reports.strategy_contract import fingerprint as sha
from game_market_intel.research_reports.strategy_semantic_artifact import (
    review_draft,
    semantic_input,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
    PreparedSynthesis,
    prepare_review,
    prepare_synthesis,
)

from .content import (
    ContentChanges,
    Row,
    edition,
    input_packet,
    partition,
    read_votes,
    revised_units,
    word_fields,
)
from .core import (
    ROOT_HASH,
    Answer,
    NeedsReceipt,
    Packet,
    encoded,
    report,
    strategy_bundle,
    translation,
    wire,
)
from .editions import (
    LANGUAGE_REPAIR,
    LOCALE,
    ReadingPatch,
    base_readings,
    candidate_language,
    decode_language,
    get_corrections,
    make_reading,
    repair_input,
    source_units,
)
from .graph import NODES, OUTPUT
from .material import Seed


@dataclass(frozen=True)
class Awaiting:
    ordinal: int
    packet: Packet
    evidence: Row | None = None


def required(f: Callable[[], object]) -> Packet:
    try:
        f()
    except NeedsReceipt as pending:
        return pending.packet
    raise ValueError("Planned stage has no eligible work.")


def submit(
    ordinal: int, packet: Packet, evidence: Row | None = None
) -> Generator[Awaiting, Answer, tuple[Answer, Any]]:
    expected = NODES[ordinal - 1]
    if packet.wire["max_output_tokens"] != OUTPUT[expected.role]:
        raise ValueError("Stage output ceiling differs.")
    answer = yield Awaiting(ordinal, packet, evidence)
    if not isinstance(answer, Answer) or answer.request_hash != packet.fingerprint:
        raise ValueError("Predecessor request differs.")
    return answer, packet.validate(answer.value)


def projection(
    original: JointReportExport, lang: ReportLanguage, translated: dict[str, str]
) -> JointReportPresentation:
    offered = source_units(original)
    same = matching_language_units(original, lang)
    selected = {k: s.original for k, s in offered.items() if k in same}
    selected.update({k: v for k, v in translated.items() if k in offered})
    rows = tuple(
        ReportTranslation(unit_id=k, original_sha256=s.sha256, text=selected[k])
        for k, s in offered.items()
        if k in selected
    )
    missing = tuple(k for k in offered if k not in selected)
    return JointReportPresentation(
        language=lang,
        translations=rows,
        untranslated_unit_ids=missing,
        coverage="partial" if missing else "complete",
    )


def review_packet(material: str) -> Packet:
    """Use the same public request structure for execution and custody checks."""
    return wire(_prompt("strategy_review", "v2"), material, DraftReview, 8192)


def control_steps(
    original: JointReportExport,
    bundle: CompetitionBundle,
    now: datetime,
    draft: PreparedSynthesis,
    lineage: list[list[Any]],
    editions: Row,
) -> Generator[Awaiting, Answer, tuple[Row, Row, Row]]:
    """Run the four independent control steps from a verified shared draft."""
    visible = semantic_input(bundle, now=now)
    prepared: Row = review_draft(draft)
    full, withheld = input_packet(original, bundle, draft, now, lineage)
    all_units = {u["unit_id"]: u for u in full["units"]}
    words = {row["finding_id"]: word_fields(row) for row in prepared["findings"]}
    q = review_packet(encoded({**visible, "draft": prepared}))
    _, judgments = yield from submit(4, q)
    review = prepare_review(judgments, draft, bundle, now=now)
    approved = {d.finding_id for d in review.decisions}
    control = {k: u for k, u in all_units.items() if k not in words or k in approved}
    editions.update(baseline={}, candidate={})
    proofs: Row = {
        "shared": lineage,
        "original_sha256": bundle.base.scope.subjects[0].original_sha256,
        "pre_review_exclusions": withheld,
        "baseline": dict(
            proposed=len(draft.findings),
            received=len(judgments.decisions),
            validated=len(review.decisions),
            excluded=[x.unit_id for x in review.excluded],
        ),
        "candidate": {},
    }
    for i, lang in enumerate(LOCALE, 5):
        p = required(lambda: translation(original, lang, []))
        a, _ = yield from submit(i, p)
        version = translation(original, lang, [a])
        published = base_readings(original, version, lang, legacy_metric_blocks=True)
        editions["baseline"][lang] = make_reading(
            original,
            control,
            words,
            lang,
            published,
            {},
            p,
            version.untranslated_unit_ids,
            legacy_metric_blocks=True,
        )

    return full, words, proofs


def process(
    seed: Seed,
    captured: CompetitionBundle,
    now: datetime,
    protocol: dict[str, str],
    *,
    editions: Row | None = None,
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    replies: list[Answer] = []
    lineage: list[list[Any]] = []
    for i in (1, 2):
        packet = required(lambda: report(seed, replies))
        if i == 1 and packet.fingerprint != ROOT_HASH:
            raise ValueError("Different root study evidence.")
        answer, _ = yield from submit(i, packet)
        replies.append(answer)
        lineage.append([i, answer.request_hash, answer.response_id, sha(answer.value)])
    original = report(seed, replies)
    bundle = strategy_bundle(original, captured, now)
    visible = semantic_input(bundle, now=now)
    p = wire(
        _prompt("strategy_synthesis", "v2"), encoded(visible), DraftSynthesis, 16384
    )
    draft_reply, raw = yield from submit(3, p)
    lineage.append(
        [3, draft_reply.request_hash, draft_reply.response_id, sha(draft_reply.value)]
    )
    draft = prepare_synthesis(raw, bundle, now=now)
    if not draft.findings:
        raise ValueError("No validated strategic proposal to review.")
    if editions is None:
        editions = {}
    full, words, proofs = yield from control_steps(
        original, bundle, now, draft, lineage, editions
    )
    all_units = {u["unit_id"]: u for u in full["units"]}

    def ask(
        i: int, information: Row, prompt: str, structure: type[BaseModel], cap: int
    ) -> Generator[Awaiting, Answer, tuple[Answer, Any]]:
        return submit(
            i, wire(prompt, encoded(information), structure, cap), information
        )

    _, res = yield from ask(8, full, protocol["content"], ContentReview, 8192)
    votes = read_votes(res, full)
    accepted, repair = partition(full, votes)
    stats = proofs["candidate"]
    stats["first_content"] = {k: v["action"] for k, v in votes.items()}
    revised_words = {}
    if repair is not None:
        # A model may only use the existing template markers owned by that finding.
        selected = {u["unit_id"] for u in repair["units"] if u["unit_id"] in words}
        raw_proposals = {r["finding_id"]: r for r in draft_reply.value["findings"]}
        if selected:
            details = {k: word_fields(raw_proposals[k]) for k in sorted(selected)}
            repair = edition(
                **{k: v for k, v in repair.items() if k != "edition_sha256"},
                wording_by_unit=details,
            )
        _, patch = yield from ask(
            9, repair, protocol["content_repair"], ContentChanges, 22528
        )
        narrowed, changed_words = revised_units(
            repair, patch, draft_reply.value, bundle, now
        )
        if narrowed:
            _, rereview = yield from ask(
                10, narrowed, protocol["content"], ContentReview, 8192
            )
            revotes = read_votes(rereview, narrowed)
            passed, _ = partition(narrowed, revotes)
            accepted.update(passed)
            revised_words.update(
                {k: v for k, v in changed_words.items() if k in passed}
            )
            stats["content_recheck"] = {k: v["action"] for k, v in revotes.items()}
    stats["content_accepted"] = sorted(accepted)
    if not accepted:
        stats["ended_because"] = "no_accepted_content"
        for lang in LOCALE:
            editions["candidate"][lang] = edition(language=lang, units=[])
        return editions, proofs
    effective_words = {**words, **revised_words}
    for i, lang in zip((11, 15, 19), LOCALE, strict=True):
        proposal, sources = candidate_language(original, accepted, lang)
        if proposal is None:
            stats["ended_because"] = "no_eligible_translation"
            stats["stopped_at_language"] = lang
            for outstanding in LOCALE:
                if outstanding not in editions["candidate"]:
                    editions["candidate"][outstanding] = edition(
                        language=outstanding, units=[]
                    )
            return editions, proofs
        p = proposal
        _, typed = yield from submit(i, p)
        translated = decode_language(typed, sources)
        published = base_readings(
            original,
            projection(original, lang, translated),
            lang,
            legacy_metric_blocks=True,
        )
        first = make_reading(
            original,
            accepted,
            effective_words,
            lang,
            published,
            translated,
            p,
            set(sources) - translated.keys(),
            legacy_metric_blocks=True,
        )
        _, checked = yield from ask(i + 1, first, protocol["final"], Review, 8192)
        verdicts = read_votes(checked, first)
        retained = {
            u["unit_id"]: u
            for u in first["units"]
            if verdicts[u["unit_id"]]["action"] == "accept"
        }
        req, src = repair_input(first, verdicts)
        detail = {k: v["action"] for k, v in verdicts.items()}
        stats[lang] = {"first": detail}
        if req:
            _, patch = yield from ask(i + 2, req, LANGUAGE_REPAIR, ReadingPatch, 32768)
            corrected = get_corrections(req, first, src, patch)
            if corrected:
                _, ver = yield from ask(
                    i + 3, corrected, protocol["final"], Review, 8192
                )
                second = read_votes(ver, corrected)
                stats[lang]["recheck"] = {k: v["action"] for k, v in second.items()}
                retained.update(
                    {
                        u["unit_id"]: u
                        for u in corrected["units"]
                        if second[u["unit_id"]]["action"] == "accept"
                    }
                )
        editions["candidate"][lang] = edition(
            language=lang, units=[retained[k] for k in all_units if k in retained]
        )
    return editions, proofs

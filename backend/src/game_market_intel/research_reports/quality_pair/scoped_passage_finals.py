"""Four independent language ballots bound to the two closed SC97 originals."""

import json
from collections.abc import Generator
from dataclasses import dataclass
from typing import cast

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import cohort_manifest, cohort_trial, language_final, saved_game_credit
from .content import Row
from .core import Answer, Packet
from .edition_review import decision_input, final_locations
from .graph import LANGUAGES, Node
from .workflow import Awaiting


@dataclass(frozen=True)
class Final:
    node: Node
    sample: cohort_manifest.Sample
    previous: int
    request: str
    observation: str
    parsed: str


def _final(
    ordinal: int,
    sample: cohort_manifest.Sample,
    lang: ReportLanguage,
    previous: int,
    request: str,
    observation: str,
    parsed: str,
) -> Final:
    return Final(
        Node(ordinal, "candidate", "final_review", lang, None, None),
        sample,
        previous,
        request,
        observation,
        parsed,
    )


FINALS = (
    _final(
        111,
        cohort_manifest.FACTORIO,
        "en",
        82,
        "7cd1ca7f62eecd84b5806171c291881f0fe793fc7180f68c90924d94d909c506",
        "88cd87e4b1a668d5e6704ca99f3388bd0c130b71bcd12906f6c74bbe3e17f285",
        "6eae6b081000878b2ecad1af245ae4db3417a63b0a402df48a2680bb9d88caec",
    ),
    _final(
        112,
        cohort_manifest.FACTORIO,
        "zh-CN",
        83,
        "24f950a985e5a4f763e4e87a5155b46e1fd78937d2426992e524d4256d917c90",
        "70af6211f8ddfad317f03ebd9325ce43146725ef58470d12cd7c3b69eb3e406c",
        "f1c1af8a2bb1140ef8bd4ebff14de7eb3389f5d2599a13208075f1241e71ac61",
    ),
    _final(
        113,
        cohort_manifest.FACTORIO,
        "zh-TW",
        84,
        "865e0a913dc7f003836bf7b6d08299083a3136206a78d4f91cdf0abba7daea66",
        "8a4b248145ccb5b334fc3c3b1d1503a28ae71f6a6fe69a6661b284771fe79702",
        "36ff68e392a2e6b99865ce2ae0fc036c92d215437100a5616c5b795815961a03",
    ),
    _final(
        114,
        cohort_manifest.OPENTTD,
        "zh-TW",
        78,
        "d3d98d48d7eaf065f8be93ad8d9bed94073985fa45c58399ae503bfee74d1fe6",
        "c700950028112106296bf57ed607f30b406e19fa420138e0cdf422010487a9d9",
        "6faa686352565b376c267c332532dd3abb05ab27c5402de0ee97b3ba7b9abb45",
    ),
)
CRITICS = {
    "claim-7d67e9f98480": ("fact-c52e38cab2a3", "NintendoWorldReport"),
    "claim-34268a11c5aa": ("fact-e4135e58882f", "SECTOR.sk"),
    "claim-141fd70ed6a3": ("fact-96c7834df73c", "PC Gamer"),
    "claim-d5a844c98d96": ("fact-96c7834df73c", "PC Gamer"),
}
AIRPORT = {
    "claim-9a45a6facd06": ("fact-3703283a7ca6", "Steam"),
    "claim-31891e7c7d91": ("fact-3703283a7ca6", "Steam"),
}
BY_ORDINAL = {f.node.ordinal: f for f in FINALS}
MAXIMUM_NANO_USD = 971_152_000
ROOT = canonical_sha256(
    {
        "rules": "scoped_media_credit_airport_v1",
        "targets": [CRITICS, AIRPORT],
        "finals": [
            [
                f.sample.original,
                f.previous,
                f.request,
                f.observation,
                f.parsed,
                str(f.node.operation),
                f.node.language,
                f.node.output_cap,
                f.node.reserve,
            ]
            for f in FINALS
        ],
    }
)


@dataclass(frozen=True, repr=False)
class EarlierReview:
    """Material from the same authenticated replay, before the language ballot."""

    packet: Packet
    answer: Answer
    editions: Row

    def omitted_reading(self, final: Final, key: str, ref: str) -> Row:
        language = final.node.language
        source = json.loads(self.packet.wire["input"])
        baseline = self.editions["baseline"][language]
        candidates = [u for u in source["units"] if u["unit_id"] == key]
        readings = [u for u in baseline["units"] if u["unit_id"] == key]
        vote = self.answer.value["decisions"].get(key, {})
        if (
            self.answer.request_hash != self.packet.fingerprint
            or source["subject"] != final.sample.title
            or baseline["language"] != language
            or len(candidates) != 1
            or len(readings) != 1
            or key in self.editions["review_progress"]["rewrites"]
            or vote.get("action") != "omit"
            or vote.get("reason") not in {"outside_section", "supported"}
            or vote.get("evidence_ids") != [ref]
        ):
            raise ValueError("Cannot bind the omitted passage to its content review.")
        candidate, reading = candidates[0], readings[0]
        credit = reading.get("reader_visible_source_credit")
        if (
            reading["fact_ids"] != [ref]
            or not isinstance(credit, str)
            or not credit.strip()
            or candidate["source_credits"].get(language) != credit
        ):
            raise ValueError("Earlier language reading has different source evidence.")
        return {
            **candidate,
            "draft": reading["reading"],
            "reader_visible_source_credit": credit,
            "previous_content_decision": {
                "action": vote["action"],
                "reason": vote["reason"],
                "content_request_sha256": self.answer.request_hash,
                "language_edition_sha256": baseline["edition_sha256"],
            },
        }


def prepare(
    final: Final,
    original: JointReportExport,
    previous: Packet,
    receipt: Answer,
    earlier: EarlierReview | None = None,
    *,
    remaining_targets: dict[str, tuple[str, str]] | None = None,
) -> tuple[Row, Row, Row]:
    if (
        previous.fingerprint != final.request
        or receipt.request_hash != final.request
        or canonical_sha256(receipt.value) != final.parsed
    ):
        raise ValueError("Original final request or its settled answer differs.")
    old = json.loads(previous.wire["input"])
    checked = previous.validate(receipt.value).model_dump(mode="json", by_alias=True)
    prior = language_final.expand(checked)
    items = {u["unit_id"]: u for u in old["units"]}
    if (
        len(items) != len(old["units"])
        or items.keys() != prior["decisions"].keys()
        or prior["edition_sha256"] != old["edition_sha256"]
        or old["subject"] != final.sample.title
    ):
        raise ValueError("Different original ballot coverage.")
    media = final.sample == cohort_manifest.FACTORIO
    targets = (
        remaining_targets
        if remaining_targets is not None
        else (CRITICS if media else AIRPORT)
    )
    facts = {f.fact_id: f for f in original.report.structured_facts}
    claims = {c.claim_id: c for c in original.report.report_claims}
    evidence: Row = {}
    selected: Row = {}
    for key, (ref, _) in targets.items():
        u = items.get(key)
        if u is None:
            if earlier is None or not any(
                other in items and other_ref == ref
                for other, (other_ref, _) in targets.items()
            ):
                raise ValueError("Missing the earlier review of a scoped alternate.")
            u = earlier.omitted_reading(final, key, ref)
        claim, fact = claims[key], facts[ref]
        record = u["evidence"].get(ref)
        if (
            not isinstance(record, dict)
            or u["support"] != [ref]
            or u["contrary"]
            or set(u["evidence"]) != {ref}
            or claim.fact_ids != (ref,)
            or not fact.model_eligible
            or u["classification"] != claim.classification
            or u["section"] != claim.section_id
            or not isinstance(u["draft"], str)
            or not u["draft"].strip()
            or any(
                record.get(field) != getattr(fact, field)
                for field in ("source_id", "stream", "kind", "locator", "statement")
            )
        ):
            raise ValueError("The specific saved wording or its bound source differs.")
        if (fact.stream, fact.kind) != (
            ("opencritic", "critic_entry")
            if media
            else ("steam_reviews", "player_text")
        ):
            raise ValueError("Wrong evidence family.")
        evidence[ref] = record
        selected[key] = {
            name: u[name]
            for name in (
                "unit_id",
                "classification",
                "draft",
                "section",
                "support",
                "contrary",
                "reader_visible_source_credit",
            )
        }
        for optional in ("subject_ids", "confidence", "previous_content_decision"):
            if optional in u:
                selected[key][optional] = u[optional]
        selected[key]["source_credits"] = {
            final.node.language: u["reader_visible_source_credit"]
        }
        selected[key]["original_wording_sha256"] = canonical_sha256(claim.statement)
    if media:
        credits = saved_game_credit.review_credits(
            original,
            selected,
            evidence,
            attribute_critic_analysis=remaining_targets is not None,
        )
        if final.node.language is None:
            raise ValueError("Language final has no language.")
        index = LANGUAGES.index(final.node.language)
        for key, (_, outlet) in targets.items():
            label = credits[key][index]
            if outlet not in label or "OpenCritic" not in label:
                raise ValueError("No verified outlet credit.")
            selected[key]["reader_visible_source_credit"] = label
            selected[key]["source_credits"] = {final.node.language: label}
    if remaining_targets is not None and not media:
        lang = final.node.language
        if lang not in ("en", "zh-CN", "zh-TW"):
            raise ValueError("Language final has no supported language.")
        if not all(
            saved_game_credit.can_review_feedback_placement(
                original,
                {**row, "draft": claims[key].statement},
                evidence,
                cast(ReportLanguage, lang),
                row["reader_visible_source_credit"],
            )
            for key, row in selected.items()
        ):
            raise ValueError(
                "The original comment or alternative chapter is unavailable."
            )
    prior_others = {k: v for k, v in prior["decisions"].items() if k not in selected}
    return (
        selected,
        evidence,
        {
            "untouched_count": len(prior_others),
            "untouched_sha256": canonical_sha256(prior_others),
            "old_final": final.previous,
            "old_response_sha256": final.observation,
        },
    )


def review(
    final: Final,
    units: Row,
    evidence: Row,
    lineage: Row,
    *,
    assessment: str | None = None,
    feedback_placements: set[str] | None = None,
    require_valid_votes: bool = False,
    compare_quote_text: bool = False,
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    query = decision_input(
        final.sample.title, final.request, list(units.values()), evidence
    )
    instruction = (
        "Check the named outlet, its own score and scale, the actual wording, "
        "and the visible credit against the cited review. Assess each separately."
        if final.sample == cohort_manifest.FACTORIO
        else "Check the player's account of the local authority and airport in "
        "Traditional Chinese against the cited Steam comment. Preserve the "
        "speaker and scope; do not treat a joke as a general game mechanic."
    )
    votes, errors = yield from cohort_trial.independent(
        final.node.ordinal,
        query,
        assessment or instruction,
        compact=True,
        feedback_placements=feedback_placements,
        compare_quote_text=compare_quote_text,
    )
    if require_valid_votes and (errors or votes.keys() != units.keys()):
        raise ValueError("The language review did not validate every target decision.")
    canonical = {
        k: {**u, "draft": u["original_wording_sha256"]} for k, u in units.items()
    }
    located = final_locations(canonical, units, votes, errors)
    return {}, {
        **lineage,
        "decisions": votes,
        "errors": errors,
        "locations": located["locations"],
        "retained": {
            k: {
                "section": row["section"],
                "text": row["draft"],
                "sha256": canonical_sha256(row["draft"]),
                "evidence": row["support"],
                "credit": row.get("reader_visible_source_credit"),
            }
            for k, row in located["published"].items()
        },
    }

"""Three independent attribution reviews bound to the same closed OpenTTD edition."""

import json
from dataclasses import replace

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from . import first_edition_manifest
from .content import Row, source_record
from .core import Answer, Packet
from .scoped_passage_finals import Final

SAMPLE = first_edition_manifest.SAMPLES[0]
FINDING = "f-creative-transport-testimony"
SAVES = ("claim-1e6c5578a96a", "claim-1677c7e57e26")
FINDING_REFS = ("e-0-fact-3703283a7ca6", "e-0-fact-9c9d72108906")
SAVE_REF = "fact-38dc7947f406"
# Only hashes of the proposed private editorial text enter the repository.
# The authorized reader supplies one language's text for this request.
WORDING_DIGESTS = {
    "en": "824c71383bb59588637da1eb36f248c6934546e9566d2e7f9166281493c1e8e5",
    "zh-CN": "a4161a0f91e30e18bf1755cfcbce9b58c4d987e2f0b0ebac0321a6bd0d972905",
    "zh-TW": "c03bc44b7bd224ac087ff389e2892edbd5bd5b1318144d975bd8112f0b9ef8d2",
}
# Request, response observation and parsed output of each previously settled final.
PARENTS = {
    130: (
        "9a98d9ab0ca792d03a1303a3cfca0d15edb8a54e3c797d2abf2dd50897826978",
        "2977ec8f3c771bf6b0a0952f9da70065c82f55533cbd5197652b270a89e83a5d",
        "8af95512538b03c378c5afc64e99942c81b078aca63aabe47e54148dc98870fb",
    ),
    131: (
        "650c18584e069ba9fec8a639f1eeb3d19d12977a235da58b363f168ea66f7503",
        "fed2a738590c69eb1be9b950a2305dd1784b7f70cae450b1f9ca9f5c5dda7cf8",
        "856719789cc83932fd925945e774a5ff291aa709ab8a4ffc6fc5a9a5999df751",
    ),
    132: (
        "44a11a76c24becab820add11b296f9733f12e61f77ca58b5e597320f924611ce",
        "4143d8b599d360788f7efad73cab2cad5adb8f10b710b1ea2c2220844650ffd8",
        "f561413af8b80cd7224d23cfdffaa485ae99d229471c7d79db4f672d2b91501c",
    ),
}
FINALS = {
    old.ordinal + 18: Final(
        replace(old, ordinal=old.ordinal + 18),
        SAMPLE,
        old.ordinal,
        *PARENTS[old.ordinal],
    )
    for old in SAMPLE.nodes
    if old.ordinal in PARENTS
}
PREVIEWS = {ordinal + 3: ordinal for ordinal in FINALS}
ROOT = canonical_sha256(
    [
        "openttd-attributed-readings-v1",
        SAMPLE.original,
        SAMPLE.report_hash,
        WORDING_DIGESTS,
        FINDING,
        FINDING_REFS,
        SAVES,
        SAVE_REF,
        [
            [
                f.node.ordinal,
                str(f.node.operation),
                f.node.language,
                f.node.output_cap,
                f.node.reserve,
                f.request,
                f.observation,
                f.parsed,
            ]
            for f in FINALS.values()
        ],
    ]
)


def approved_wording(ordinal: int, text: str) -> dict[str, str]:
    lang = FINALS[PREVIEWS.get(ordinal, ordinal)].node.language
    lines = text.splitlines()
    fields = ("rationale", "save") if lang == "zh-TW" else ("rationale",)
    if lang is None or len(fields) != len(lines):
        raise ValueError("Unexpected number of editorial corrections.")
    wording = dict(zip(fields, lines, strict=True))
    if canonical_sha256(wording) != WORDING_DIGESTS[lang]:
        raise ValueError("Wrong editorial wording for this language.")
    return wording


def targets(ordinal: int) -> dict[str, tuple[str, ...]]:
    result: dict[str, tuple[str, ...]] = {FINDING: FINDING_REFS}
    if FINALS[ordinal].node.language == "zh-TW":
        result.update(dict.fromkeys(SAVES, (SAVE_REF,)))
    return result


def prepare(
    final: Final,
    original: JointReportExport,
    previous: Packet,
    answer: Answer,
    wording: dict[str, str],
) -> tuple[Row, Row, Row]:
    """Recover the source wording from the settled ballot before applying an edit."""
    if (
        final != FINALS.get(final.node.ordinal)
        or previous.fingerprint != final.request
        or answer.request_hash != final.request
        or canonical_sha256(answer.value) != final.parsed
    ):
        raise ValueError("Different attribution review predecessor.")
    prior = previous.validate(answer.value).model_dump(mode="json", by_alias=True)
    packet = json.loads(previous.wire["input"])
    rows = {row["unit_id"]: row for row in packet["units"]}
    if (
        len(rows) != len(packet["units"])
        or len(rows) != 27
        or rows.keys() != prior["decisions"].keys()
        or packet["edition_sha256"] != prior["edition_sha256"]
        or packet["subject"] != final.sample.title
    ):
        raise ValueError("The language ballot or its coverage differs.")
    lang = final.node.language
    if lang not in ("en", "zh-CN", "zh-TW"):
        raise ValueError("Missing review language.")
    if canonical_sha256(wording) != WORDING_DIGESTS[lang]:
        raise ValueError(
            "The supplied editorial correction differs from its approved language."
        )
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    claims = {c.claim_id: c for c in original.report.report_claims}
    selected: Row = {}
    evidence: Row = {}
    for key, refs in targets(final.node.ordinal).items():
        row = rows[key]
        if (
            set(row["support"]) != set(refs)
            or row["contrary"]
            or set(row["evidence"]) != set(refs)
        ):
            raise ValueError("A target has different supporting or opposing evidence.")
        for ref in refs:
            fact = facts[ref.removeprefix("e-0-")]
            source = sources[fact.source_id]
            record = row["evidence"][ref]
            if (
                fact.stream != "steam_reviews"
                or fact.kind != "player_text"
                or not fact.model_eligible
                or record["statement"] != fact.statement
            ):
                raise ValueError("Different original Steam review.")
            if key == FINDING:
                if (
                    record["evidence_id"] != ref
                    or record["original_fact_id"] != fact.fact_id
                    or record["source_url"] != source.canonical_url
                    or record["original_sha256"] != final.sample.original
                    or not all(
                        record[k]
                        for k in ("model_allowed", "web_allowed", "pdf_allowed")
                    )
                ):
                    raise ValueError("Different strategic evidence or source use.")
            elif record != source_record(fact, source) or claims[key].fact_ids != (
                ref,
            ):
                raise ValueError("Different saved-game comment.")
            evidence[ref] = record
        item = {
            k: v
            for k, v in row.items()
            if k
            not in (
                "evidence",
                "eligible_duplicate_locations",
                "alternative_section",
                "standalone_reading",
            )
        }
        if key == FINDING:
            if not isinstance(row["draft"], dict) or not row["draft"].get("rationale"):
                raise ValueError("Missing original rationale.")
            item["draft"] = {**row["draft"], "rationale": wording["rationale"]}
            original_wording_digest = canonical_sha256(row["draft"])
        else:
            if not isinstance(row["draft"], str) or not row.get(
                "reader_visible_source_credit"
            ):
                raise ValueError("The saved quotation lacks wording or attribution.")
            item["draft"] = wording["save"]
            original_wording_digest = canonical_sha256(claims[key].statement)
        item["original_wording_sha256"] = original_wording_digest
        selected[key] = item
    others = {k: v for k, v in prior["decisions"].items() if k not in selected}
    return (
        selected,
        evidence,
        {
            "old_final": final.previous,
            "old_response_sha256": final.observation,
            "untouched_count": len(others),
            "untouched_sha256": canonical_sha256(others),
        },
    )

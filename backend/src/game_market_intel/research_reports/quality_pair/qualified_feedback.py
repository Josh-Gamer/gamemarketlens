"""One complete Traditional Chinese rendering after the abridged vote failed."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import attribution_finals as attribution
from . import save_feedback_final as previous
from .content import Row
from .scoped_passage_finals import Final

REPORT = "report-cb609f31f15f"
SAMPLE = previous.FINAL.sample
FINAL = Final(
    replace(previous.FINAL.node, ordinal=191),
    SAMPLE,
    previous.FINAL.node.ordinal,
    "db1c181f31ae834d9447cddb082639ae587590847d3f0ce9d646b3cb18451ed9",
    "fbf23e8e2f5f3fc6a9234ddfa6c12d71c522c2dd7891ed937630865ae27f0e19",
    "c6241f4fc5f8a6e141dc76d4d6a98f2c37fa8710fe2004e2f763bf83278954c9",
)
NODES = (FINAL.node,)
PREVIEW = 192
RECEIPTS = {
    f.previous: (f.request, f.observation, f.parsed)
    for f in (previous.PARENT, previous.FINAL, FINAL)
}
WORDING = "91779bc2ef88037a1348b350e35ee4421aeb7755d5ddbf25017c9596122a9278"
SOURCE = "4a1b85efb34c3c3a60233fd90e1a1156707c19bf45ccccf187fc3ac72a683b18"
ASSESSMENT = (
    "Independently compare each clause of this Traditional Chinese rendering "
    "with the cited Steam player comment. Check attribution, the opening "
    "qualifier and any implicit referent, scope, degree of certainty and "
    "chapter fit. Do not infer an unstated object. Identify the precise "
    "difference if any claim or qualification is missing or unsupported."
)
ROOT = canonical_sha256(
    [
        "one-complete-player-rendering-v1",
        previous.ROOT,
        REPORT,
        SAMPLE.original,
        list(RECEIPTS.items()),
        str(FINAL.node.operation),
        FINAL.node.output_cap,
        FINAL.node.reserve,
        WORDING,
        SOURCE,
        ASSESSMENT,
    ]
)


def approved_wording(text: str) -> dict[str, str]:
    parent, separator, wording = text.rpartition("\n")
    if not separator or canonical_sha256(wording) != WORDING:
        raise ValueError("Different full comment rendering.")
    return {**previous.approved_wording(parent), "complete": wording}


def prepare(
    previous_units: Row, evidence: Row, result: Row, published: Row, wording: str
) -> tuple[Row, Row, Row]:
    """Require the rejected passage and preserve every other publication decision."""
    key = previous.KEY
    ref = attribution.SAVE_REF
    if (
        set(previous_units) != {key}
        or canonical_sha256(wording) != WORDING
        or len(published) != 20
        or attribution.FINDING not in published
        or any(k in published for k in attribution.SAVES)
        or result["locations"][key]["action"] != "exclude"
        or result["decisions"][key]["action"] != "revise"
        or result["decisions"][key]["reason"] != "missing_qualification"
    ):
        raise ValueError("The rejected version or its remaining passages differ.")
    item = previous_units[key]
    source = evidence[ref]
    if (
        item["unit_id"] != key
        or item["section"] != previous.SECTION
        or item["classification"] != "quotation"
        or item["support"] != [ref]
        or item["contrary"]
        or not item["reader_visible_source_credit"]
        or canonical_sha256(item["draft"]) != previous.WORDING
        or source["stream"] != "steam_reviews"
        or source["kind"] != "player_text"
        or source["language"] != "schinese"
        or source["polarity"] != "negative"
        or canonical_sha256(source["statement"]) != item["original_wording_sha256"]
        or canonical_sha256("".join(source["statement"].split())) != SOURCE
    ):
        raise ValueError("The original player comment, attribution or chapter differs.")
    others = {k: v for k, v in result["decisions"].items() if k != key}
    return (
        {key: {**item, "draft": wording}},
        {ref: source},
        {
            "old_final": FINAL.previous,
            "old_response_sha256": FINAL.observation,
            "untouched_count": len(others),
            "untouched_sha256": canonical_sha256(others),
        },
    )

"""A single source-bound Traditional Chinese final following the closed case 150."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import attribution_finals as prior
from .content import Row
from .scoped_passage_finals import Final

PARENT = prior.FINALS[150]
FINAL = Final(
    replace(PARENT.node, ordinal=154),
    PARENT.sample,
    PARENT.node.ordinal,
    "95cb2b68f9fd2237059f8f20d01f1f9f6a1a95e8ede7e5ce68da25a129f7c612",
    "c18e2ccb38d71d5c5d581550e6c24f669285b6746e562761bd114b4b67001bc5",
    "f9755a358cf572d902f7160854cf3cf983f703e2c7f7eea7465b162458e5ed9b",
)
PREVIEW = 155
KEY = prior.SAVES[1]
SECTION = "player_feedback_themes"
WORDING = "04c3b0dab7d9a7bdfeadd8c21ff92c6401a001b33d8a766a157f1c21e32e8747"
ROOT = canonical_sha256(
    [
        "openttd-traditional-save-feedback-v1",
        prior.ROOT,
        FINAL.sample.original,
        FINAL.sample.report_hash,
        FINAL.previous,
        FINAL.request,
        FINAL.observation,
        FINAL.parsed,
        str(FINAL.node.operation),
        FINAL.node.output_cap,
        FINAL.node.reserve,
        KEY,
        SECTION,
        prior.SAVE_REF,
        WORDING,
    ]
)


def approved_wording(text: str) -> dict[str, str]:
    """Keep the parent's two verified fields separate from the single new reading."""
    parent, separator, proposed = text.rpartition("\n")
    if not separator or canonical_sha256(proposed) != WORDING:
        raise ValueError("Different proposed feedback wording.")
    return {**prior.approved_wording(PARENT.node.ordinal, parent), "narrowed": proposed}


def prepare(
    previous_units: Row,
    evidence: Row,
    previous_final: Row,
    previous_published: Row,
    wording: str,
) -> tuple[Row, Row, Row]:
    """Check both earlier exclusions and retain every other decision and passage."""
    final = previous_final
    if (
        canonical_sha256(wording) != WORDING
        or set(previous_units) != {prior.FINDING, *prior.SAVES}
        or prior.FINDING not in previous_published
        or not all(
            key not in previous_published
            and final["locations"][key]["action"] == "exclude"
            and final["decisions"][key]["action"] != "accept"
            for key in prior.SAVES
        )
    ):
        raise ValueError("The parent edition or the proposed correction differs.")
    item = previous_units[KEY]
    ref = prior.SAVE_REF
    source = evidence[ref]
    if (
        item["unit_id"] != KEY
        or item["section"] != SECTION
        or item["classification"] != "quotation"
        or item["support"] != [ref]
        or item["contrary"]
        or not item["reader_visible_source_credit"]
        or source["stream"] != "steam_reviews"
        or source["kind"] != "player_text"
        or source["language"] != "schinese"
        or source["polarity"] != "negative"
        or canonical_sha256(source["statement"]) != item["original_wording_sha256"]
    ):
        raise ValueError("The cited player, original comment or chapter differs.")
    others = {k: v for k, v in final["decisions"].items() if k != KEY}
    return (
        {KEY: {**item, "draft": wording}},
        {ref: source},
        {
            "old_final": FINAL.previous,
            "old_response_sha256": FINAL.observation,
            "untouched_count": len(others),
            "untouched_sha256": canonical_sha256(others),
        },
    )

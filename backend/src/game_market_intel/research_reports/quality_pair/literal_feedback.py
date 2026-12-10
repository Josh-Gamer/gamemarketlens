"""A single quote-aligned follow-up to the closed Traditional Chinese ballot."""

from dataclasses import replace

from ..model_recovery import canonical_sha256
from . import attribution_finals as attribution
from . import qualified_feedback as prior
from . import quote_comparison_v1, save_feedback_final
from .content import Row
from .scoped_passage_finals import Final

REPORT = prior.REPORT
SAMPLE = prior.SAMPLE
FINAL = Final(
    replace(prior.FINAL.node, ordinal=193),
    SAMPLE,
    prior.FINAL.node.ordinal,
    "ec31cbaf4703e782395d613091ec5abc4c86b62251fb03850d59f2987072aa61",
    "3d7706d8189bc7f23aa77f9dfca52623aab0e73e33a68ba35dc80cdd2bd329bc",
    "f0494a95aa5b822aa8cce9943447d8407f181978905439c4195c32489a1d2d0c",
)
PREVIEW = 194
NODES = (FINAL.node,)
RECEIPTS = {
    **prior.RECEIPTS,
    FINAL.previous: (FINAL.request, FINAL.observation, FINAL.parsed),
}
ROOT = canonical_sha256(
    [
        "literal-steam-feedback-v1",
        prior.ROOT,
        list(RECEIPTS.items()),
        str(FINAL.node.operation),
        FINAL.node.output_cap,
        FINAL.node.reserve,
        quote_comparison_v1.INSTRUCTION,
    ]
)


def prepare(
    previous_units: Row, evidence: Row, result: Row, published: Row, wording: str
) -> tuple[Row, Row, Row]:
    """Require the exact same rendering, its source and the settled rejection."""
    key, ref = save_feedback_final.KEY, attribution.SAVE_REF
    if (
        set(previous_units) != {key}
        or len(published) != 20
        or attribution.FINDING not in published
        or any(k in published for k in attribution.SAVES)
        or result["locations"][key]["action"] != "exclude"
        or result["decisions"][key]["action"] != "revise"
        or result["decisions"][key]["reason"] != "unsupported"
    ):
        raise ValueError("Expected the rejected full rendering and unchanged edition.")
    row, source = previous_units[key], evidence[ref]
    if (
        row["unit_id"] != key
        or row["section"] != save_feedback_final.SECTION
        or row["classification"] != "quotation"
        or row["support"] != [ref]
        or row["contrary"]
        or not row["reader_visible_source_credit"]
        or row["draft"] != wording
        or canonical_sha256(wording) != prior.WORDING
        or source["stream"] != "steam_reviews"
        or source["kind"] != "player_text"
        or source["language"] != "schinese"
        or source["polarity"] != "negative"
        or canonical_sha256(source["statement"]) != row["original_wording_sha256"]
        or canonical_sha256("".join(source["statement"].split())) != prior.SOURCE
        or not quote_comparison_v1.compare(source["statement"], wording)
    ):
        raise ValueError("The original, its complete reading or comparison differs.")
    others = {k: v for k, v in result["decisions"].items() if k != key}
    if len(others) != 26:
        raise ValueError("The untouched decisions have changed.")
    return (
        {key: row},
        {ref: source},
        {
            "old_final": FINAL.previous,
            "old_response_sha256": FINAL.observation,
            "untouched_count": len(others),
            "untouched_sha256": canonical_sha256(others),
        },
    )

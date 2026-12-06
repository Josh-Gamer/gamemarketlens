"""Two Chinese reviews of one corrected finding from the saved Factorio report."""

from collections.abc import Generator
from hashlib import sha256
from typing import cast

from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import factorio_synthesis_finals as original
from .content import Row
from .core import Answer, Packet, encoded
from .graph import Node
from .scoped_passage_finals import Final, review
from .workflow import Awaiting

CORE = "f-supported-core"
CONTRAST = "f-player-contrast"
RECEIPTS = {
    177: (
        "c0e280c9c513268ebeca3a17f708decc3094a2f742b288d1e84d01ed73ecd76f",
        "dcfe9fde6fbb0e30ab5fb9c1e7e705f94bab3f779202a096489af2ab6d0dba07",
        "22e2c655b07b53888cde3c3f13d7ca9103e5cf0a498b490db37b39a0aaa514f1",
    ),
    178: (
        "d2fae01b24f6a6326a18c0897c2776e50612441c67778a2093c8395c6c3296f3",
        "da068603d071fbd9b889bbcc31ba545a65584a3c5c49444b3b22ef5699383156",
        "b73410724c44c7a67dd840409e34ff05ed3cec06ad60cd7a68f5d2519fff5984",
    ),
}
# Complete replacement rationale and the resulting [text, rationale, limitations].
WORDING = {
    "zh-CN": (
        "b845e2d31ee3d91be10004ff6a3c162dcad10b90c341c01a04197548b0c82bd0",
        "210bf287d7b5940e7aec1a8106424f52d4c0024fe5fdd9269d06ff222a568916",
    ),
    "zh-TW": (
        "6c0e256506299decb787bb63a95e1fc7d0a875c7ff07d4206a3a556aff33eacd",
        "7972d1c5e44f131ef673776e2b3ebd774b31b93841221681a495cc386946ae90",
    ),
}
NODES = tuple(
    Node(n, "candidate", "final_review", lang, None, None)
    for n, lang in ((185, "zh-CN"), (186, "zh-TW"))
)
FINALS = {
    n.ordinal: Final(n, original.SAMPLE, prev, *RECEIPTS[prev])
    for n, prev in zip(NODES, (177, 178), strict=True)
}
ASSESSMENT = (
    "Review this player's experience comparison using all cited original comments. "
    "Check each speaker's attribution, the relationship between experiences, the "
    "temporal qualifications and the limits of this sample. "
    "Distinguish a change in a player's "
    "experience over time from a named gameplay phase. Identify the exact wording and "
    "source for any objection."
)
ROOT = canonical_sha256(
    [
        original.ROOT,
        RECEIPTS,
        WORDING,
        CORE,
        CONTRAST,
        ASSESSMENT,
        [[str(n.operation), n.output_cap, n.reserve] for n in NODES],
    ]
)
MAXIMUM_NANO_USD = sum(n.reserve for n in NODES)


def select(
    final: Final, revision: Packet, answer: Answer, rationale: str
) -> tuple[Row, Row]:
    language = final.node.language
    if final != FINALS.get(final.node.ordinal) or language not in WORDING:
        raise ValueError("Wrong Factorio comparison or language.")
    assert language is not None
    selected, evidence = original.select(
        cast(ReportLanguage, language), revision, answer
    )
    contrast = selected[CONTRAST]
    draft = {**contrast["draft"], "rationale": rationale}
    if (
        sha256(rationale.encode()).hexdigest(),
        sha256(
            encoded([draft[f] for f in ("text", "rationale", "limitations")]).encode()
        ).hexdigest(),
    ) != WORDING[language]:
        raise ValueError(
            "The proposed rationale does not match the fixed language edition."
        )
    return {CORE: selected[CORE], CONTRAST: {**contrast, "draft": draft}}, evidence


def ballot(
    final: Final, selected: Row, evidence: Row
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    return review(
        final,
        {CONTRAST: selected[CONTRAST]},
        evidence,
        {
            "original": original.SAMPLE.original,
            "old_final": final.previous,
            "old_response_sha256": final.observation,
            "old_parsed_sha256": final.parsed,
        },
        assessment=ASSESSMENT,
        require_valid_votes=True,
    )

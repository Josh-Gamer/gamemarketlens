"""Fixed costs, source identities and paid predecessors for the three-game trial."""

from dataclasses import dataclass

from ..model_recovery import canonical_sha256
from . import factorio_manifest, openttd_manifest, saved_manifest
from .graph import LANGUAGES, Node


@dataclass(frozen=True)
class Sample:
    title: str
    report_hash: str
    original: str
    start: int
    previous_review: int
    shared: tuple[Node, ...]
    receipts_sha256: str
    unit_count: int
    # Keep the ballots of closed trials reproducible when the protocol changes.
    review_localized_quotes: bool = True
    review_standalone_feedback: bool = True
    review_feedback_placement: bool = True
    bind_duplicate_readings: bool = True
    attribute_critic_analysis: bool = True
    review_localized_findings: bool = True
    preserve_synthesis: bool = True
    compare_quote_text: bool = True
    repair_language_finals: bool = True
    first_language_ordinal: int | None = None
    # Closed trials retain their ballot and patch protocols. New finals bind
    # their reading decisions to the common evidence checklist.
    final_reading_version: int = 3

    @property
    def nodes(self) -> tuple[Node, ...]:
        n = self.start
        language_start = self.first_language_ordinal or n + 3
        first = (
            Node(n, "candidate", "content_review", None, None, None),
            Node(n + 1, "candidate", "content_revision", None, n, "revise"),
            Node(n + 2, "candidate", "content_review", None, n + 1, "patched"),
            *(
                Node(language_start + i, "candidate", "final_review", lang, None, None)
                for i, lang in enumerate(LANGUAGES)
            ),
        )
        if not self.repair_language_finals:
            return first
        return first + tuple(
            node
            for i, lang in enumerate(LANGUAGES)
            for node in (
                Node(
                    language_start + 3 + i * 2,
                    "candidate",
                    "language_revision",
                    lang,
                    language_start + i,
                    "revise",
                ),
                Node(
                    language_start + 4 + i * 2,
                    "candidate",
                    "final_review",
                    lang,
                    language_start + 3 + i * 2,
                    "patched",
                ),
            )
        )


OPENTTD = Sample(
    "OpenTTD",
    openttd_manifest.REPORT_HASH,
    openttd_manifest.ORIGINAL,
    73,
    28,
    openttd_manifest.NODES[:4],
    "9c0a40d238bee4ea3745b6d1c25c7825f5710f9ff64426aaca833789d3e3ef89",
    28,
    final_reading_version=2,
    repair_language_finals=False,
    bind_duplicate_readings=False,
    review_localized_quotes=False,
    review_feedback_placement=False,
    attribute_critic_analysis=False,
    review_localized_findings=False,
    preserve_synthesis=False,
    compare_quote_text=False,
)
FACTORIO = Sample(
    "Factorio",
    factorio_manifest.REPORT_HASH,
    factorio_manifest.ORIGINAL,
    79,
    43,
    factorio_manifest.NODES[:5],
    "073c26e0ce164e0005cef7f7774ef156f7c61c28d3c72d31ddfade6819a87c3a",
    40,
    final_reading_version=2,
    repair_language_finals=False,
    bind_duplicate_readings=False,
    review_localized_quotes=False,
    review_feedback_placement=False,
    attribute_critic_analysis=False,
    review_localized_findings=False,
    preserve_synthesis=False,
    compare_quote_text=False,
)
VALLEY = Sample(
    "Stardew Valley",
    saved_manifest.REPORT_HASH,
    saved_manifest.ORIGINAL,
    85,
    13,
    saved_manifest.NODES[:2],
    "877996208c825059e81ab8f1d79bf3d19fcd47cf7c2050ccda126bcaee33b4bb",
    29,
    final_reading_version=2,
    repair_language_finals=False,
    bind_duplicate_readings=False,
    review_localized_quotes=False,
    review_feedback_placement=False,
    attribute_critic_analysis=False,
    review_localized_findings=False,
    preserve_synthesis=False,
    compare_quote_text=False,
)
SAMPLES = (OPENTTD, FACTORIO, VALLEY)
NODES = tuple(node for sample in SAMPLES for node in sample.nodes)
BY_ORDINAL = {node.ordinal: sample for sample in SAMPLES for node in sample.nodes}
MAXIMUM_NANO_USD = 4_347_144_000
ROOT = canonical_sha256(
    [
        [
            s.original,
            s.report_hash,
            s.receipts_sha256,
            [[str(n.operation), n.output_cap, n.reserve] for n in s.nodes],
        ]
        for s in SAMPLES
    ]
)

"""C's three unretained translations from the closed three-comment trial."""

from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import saved_manifest
from .graph import Node
from .valley_quote_review_manifest import CLAIMS

CRASH, MODS = CLAIMS[1:]
TARGETS: dict[str, tuple[ReportLanguage, ...]] = {
    CRASH[0]: ("en",),
    MODS[0]: ("en", "zh-TW"),
}
CLOSED_LINEAGE = "895ca13700506186180b93a428a607e7d907e0ec0568d5898b4ce6bcdf0e1d68"
# Digests of the two settled responses needed to reconstruct the inputs.
# The other four decisions and charges are covered by the closed ledger lineage.
FIRST_REVIEW = "b60bc4ddbdd4ca06bfcc9ca4a02fdeff25b29932dc3d2e3c9deab50ee9ea111c"
OLD_REVISION = "cffbf5c9865dedc669a9c59710fc415feadc175d1c56f38f902498564ec086b1"
NODES = (
    Node(106, "candidate", "content_revision", None, None, None),
    Node(107, "candidate", "content_review", None, 106, "patched"),
    Node(108, "candidate", "final_review", "en", None, None),
    Node(110, "candidate", "final_review", "zh-TW", None, None),
)
MAXIMUM_NANO_USD = 969_616_000
ROOT = canonical_sha256(
    {
        "rules": "separately_reviewed_steam_paragraphs_v1",
        "report": saved_manifest.REPORT_HASH,
        "original": saved_manifest.ORIGINAL,
        "closed_lineage": CLOSED_LINEAGE,
        "targets": TARGETS,
        "nodes": [
            [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
            for n in NODES
        ],
    }
)

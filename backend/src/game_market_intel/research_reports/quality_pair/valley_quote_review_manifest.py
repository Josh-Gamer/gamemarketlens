"""Identity and maximum exposure of the three-comment reader comparison."""

from ..model_recovery import canonical_sha256
from . import saved_manifest
from .graph import LANGUAGES, Node
from .valley_quote_readings import READER_CREDITS_SHA256, READER_MATERIAL_SHA256

CLAIMS = (
    ("claim-35988096fc7f", "fact-fea8b2847c84"),
    ("claim-1f2a1539b4fa", "fact-044f2767b11b"),
    ("claim-6b3a0a6f44b9", "fact-7d5cefc86a47"),
)
NODES = (
    Node(100, "candidate", "content_review", None, None, None),
    Node(101, "candidate", "content_revision", None, 100, "revise"),
    Node(102, "candidate", "content_review", None, 101, "patched"),
    *(
        Node(i, "candidate", "final_review", language, None, None)
        for i, language in enumerate(LANGUAGES, 103)
    ),
)
MAXIMUM_NANO_USD = 1_449_048_000
ROOT = canonical_sha256(
    {
        "rules": "three_saved_steam_comments_localized_review_v1",
        "report": saved_manifest.REPORT_HASH,
        "original": saved_manifest.ORIGINAL,
        "claims": CLAIMS,
        "reader_material": READER_MATERIAL_SHA256,
        "reader_credits": READER_CREDITS_SHA256,
        "nodes": [
            [n.ordinal, str(n.operation), n.role, n.language, n.output_cap, n.reserve]
            for n in NODES
        ],
        "maximum_nano_usd": MAXIMUM_NANO_USD,
    }
)

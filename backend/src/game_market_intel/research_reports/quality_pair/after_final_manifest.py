"""Only the four returned language groups of the two sealed first editions."""

from dataclasses import dataclass
from hashlib import sha256

from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import blind_manifest as first
from .graph import Node

# SHA-256 of the request, observed response and validated result hashes in order.
PINS = {
    195: "d16478a150b45faaafec0d7fbb81f35cd7a8db180e6e6f070468ef2e3f8f243a",
    196: "555db81b376da7a1e3bd1dfe252ed29f6cf6fa0d96126e265cb1ce47b1845bd3",
    197: "0286bf07591cbc3d74db012bf5bff7958527dea0974df5d300f8226116bc660e",
    198: "e62fa2897573cdf04eee9f27aca28ebe52b54eac3df53325cc3343b75febfc87",
    199: "f4e0192a698671b642c9ea6213b87b2bafa598993e6d0ac73e08d50a7e6574db",
    200: "7f26e4402dcd1b690becb801911b886b57285a54a3a494c75dcdba7439ce1988",
    201: "b5d72f69e3b74d1e5490a92181661a19652dd363e0156b3535184a2d595f8c6e",
    202: "4caae25fd8cd6d51d1c024f6e7249c28a4e6b168c6c83bfd15b7bc08cfc8159b",
    203: "1187de8a5271970169b7e07be31808d57c96300a083648f2a15ff186e96a856a",
    204: "52b089724df39869929d9f40dd244a2635eaab427bc718d85b396d7c4a641de3",
    205: "cc3c7f633c890249b1b5a75e0c7c3f8e6b39563b042f69fd72285b0573d24750",
    206: "c4d52c64ff60adf17d9e0a43f9c6bbefceff05f84b52c2416f7debb21b9018c1",
    207: "8a8e032b5ecf40542283e3d39a2a2be4f1242b2b2d3a78f59b163cf0ad489c89",
    208: "08a64886dbd9977e07119c00034d839d69c06b74c9f722f1230c0b45d24c8385",
}


def matches(ordinal: int, request: str, observation: str, parsed: str) -> bool:
    return (
        PINS.get(ordinal)
        == sha256(":".join((request, observation, parsed)).encode()).hexdigest()
    )


@dataclass(frozen=True)
class Group:
    start: int
    parent: int
    language: ReportLanguage
    targets: tuple[str, ...]

    @property
    def sample(self) -> first.Original:
        return first.FINALS[self.parent]

    @property
    def nodes(self) -> tuple[Node, Node]:
        return (
            Node(
                self.start,
                "candidate",
                "language_revision",
                self.language,
                self.parent,
                "revise",
            ),
            Node(
                self.start + 1,
                "candidate",
                "final_review",
                self.language,
                self.start,
                "patched",
            ),
        )


GROUPS = (
    Group(
        211,
        200,
        "zh-TW",
        (
            "claim-3900bdfffe85",
            "claim-6efa7bcc5cc2",
            "claim-795d82be436e",
            "claim-7e43b71268d1",
            "claim-daa20b97a497",
            "claim-eb9f6df6d39b",
            "claim-f2e0c6a223b2",
            "claim-f3aba93b428f",
            "f-comparisons",
        ),
    ),
    Group(213, 206, "en", ("claim-96d8dd7c6103",)),
    Group(215, 207, "zh-CN", ("f-price-snapshot",)),
    Group(
        217, 208, "zh-TW", ("claim-397824e4acef", "claim-9f32504a6566", "f-compare-gap")
    ),
)
NODES = tuple(n for g in GROUPS for n in g.nodes)
BY_ORDINAL = {n.ordinal: g for g in GROUPS for n in g.nodes}
PREVIEWS = {219 + i: g for i, g in enumerate(GROUPS)}
FINALS = {g.start + 1: g for g in GROUPS}
MAXIMUM_NANO_USD = 1_991_456_000
ROOT = canonical_sha256(
    [
        "localized-final-returns-v1",
        first.ROOT,
        sorted(PINS.items()),
        [[g.parent, g.language, g.targets] for g in GROUPS],
        [
            [str(n.operation), n.ordinal, n.role, n.language, n.output_cap, n.reserve]
            for n in NODES
        ],
    ]
)

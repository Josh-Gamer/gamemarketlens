"""Four source-bound reading repairs and a single Simplified Chinese ballot."""

from collections.abc import Generator

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import saved_game_credit, saved_manifest
from .cohort_manifest import VALLEY
from .content import Row, claim_unit, source_record
from .core import Answer
from .graph import Node
from .scoped_passage_finals import Final, review
from .valley_returned_manifest import CRASH, MODS
from .workflow import Awaiting

REPORT = "report-1416c415a7e5"
FARM = ("claim-82b26c8ef174", "fact-20dc8a5bd480")
CASES = {
    106: (
        "860d73cdeb31f79a96463bbeb5af4e2e478ddeeaf9e3cf3b5a618f690fe7fab6",
        "50faebbdd869f8cbfe17c6fc92054649c7b41c9525f7509e72c066d5e5328d6d",
        "cfece912bcb5e3e3e398e43aa84785bb36a94e9d9d1a2009d9ccd3322460be28",
    ),
    107: (
        "9b3298a0cc38328dc6fb93e421ea26c1b3ae846f36dc16e3fc0cd8ada9eb9733",
        "faf5edb65fd78e355bcad46036c4dcb6148de01190e5cff3ef17aa5bf969490a",
        "ff4c569d2f977bff99d0e6126ad39fadff7078a85c122b624fe9ded7d5de3a2a",
    ),
    108: (
        "df207efb4d116ac0643dc22e1e1d381db64a4481cbeea6e7872ad3fe6fae3a00",
        "780ba63b46cfaaa70e9d7de9610a346ac5a7dd30be385e7caac2e2c4759cb3b8",
        "a2db85af4966417f2bb8776fafe7b5826f5f4d86051e2980b3c0f322dc210ed6",
    ),
    110: (
        "70a8fd007cbf5a56f1101497a71461b4c04289c9ba042dd02405d7c955714caf",
        "6505e333f6f020f63377608176a7c00f73ce0c20db7da85ca45da8131364e0a7",
        "4e7d809d492300cb13cb924a14ce4454f8cb18176ac58693bc461bbef7bfebec",
    ),
    166: (
        "31525e8ab7df6d7c6838b224176edf602b120e467b44d4de51bcae373ec4d739",
        "49c6bfee5c00203b7c1042bd170f19e38415929bc3cd3043ad8447bf7ee7df1d",
        "f15ac78c6390ab4dca78592bca12ac66418704e36b0fec82ee7da0a89c1111bf",
    ),
    167: (
        "ec4ffbfa9f57a85279cdf789afe2dc6ac6a52ecd42486f423d46b0d1e48b8fca",
        "e209219fdf68fe59d5f91cc06cfc3327268f29ea64d2ea9bbefb54a0dbc4c3df",
        "bfd6a0fa1d96e0a0f44cabb45b3736c2d58f4ab37f19ce2ff269b9f94988d0bb",
    ),
    168: (
        "6392a24faea870152d388173a260543c935cd2a92504e58f8a5411a0568e0ec8",
        "de2daf3bb4d57d9f33152c0932801d9f33f98a694779766105eb557ae3bc6b9b",
        "dd46d038ce4aa9ea103db1c20c20c72a8ab0c06a5ac15ef5be03a178802367d3",
    ),
}
FINAL = Final(
    Node(171, "candidate", "final_review", "zh-CN", None, None),
    VALLEY,
    167,
    *CASES[167],
)
PREVIEW = 172
READINGS: dict[int, ReportLanguage] = {173: "en", 174: "zh-CN", 175: "zh-TW"}
TARGETS = {
    "en": (
        (CRASH, "13b67dd9e1466c04669a1477c23975fb5f8344df5e947f82c4d609d5c55c7092"),
        (MODS, "99d6a0dbf8d8e6c42933bece1511d8eabdb23d5fdbdfc6f515a42a74a6d16980"),
    ),
    "zh-CN": (
        (FARM, "5eb1371eabca427af66a5704eb1f25ddeaf7911146742013c5093da3e33279d5"),
    ),
    "zh-TW": (
        (MODS, "515780ea99cac0369470f0311678ca1580b387905f1b8b514f7c1079bd7315b2"),
    ),
}
ROOT = canonical_sha256(
    [
        "stardew_four_reviewed_passages_v1",
        saved_manifest.ORIGINAL,
        CASES,
        TARGETS,
        str(FINAL.node.operation),
        FINAL.node.output_cap,
        FINAL.node.reserve,
    ]
)


def wordings(language: str, text: str) -> dict[str, str]:
    """The published copy is the exact reviewed wording, including attribution."""
    lines = text.split("\n")
    targets = TARGETS[language]
    if len(lines) != len(targets):
        raise ValueError("Unexpected number of approved passages.")
    result = {}
    for ((key, _), digest), line in zip(targets, lines, strict=True):
        if canonical_sha256(line) != digest:
            raise ValueError("The reading differs from the source-checked wording.")
        result[key] = line
    return result


def select(
    original: JointReportExport, language: ReportLanguage, text: str
) -> tuple[Row, Row]:
    readings = wordings(language, text)
    if original.report.report_id != REPORT:
        raise ValueError("The original report differs.")
    claims = {c.claim_id: c for c in original.report.report_claims}
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    selected: Row = {}
    evidence: Row = {}
    for (key, ref), _ in TARGETS[language]:
        claim, fact = claims[key], facts[ref]
        unit = claim_unit(claim)
        source = sources[fact.source_id]
        evidence[ref] = source_record(fact, source)
        if source.synthetic or not fact.model_eligible or claim.fact_ids != (ref,):
            raise ValueError("The cited claim or source differs.")
        if key == FARM[0]:
            if (source.stream, fact.kind, fact.locator, claim.section_id) != (
                "steam_store",
                "store_text",
                "/short_description",
                "product_positioning",
            ):
                raise ValueError("The saved store description differs.")
        elif not saved_game_credit.bound_steam_quote(original, unit, evidence):
            raise ValueError("The saved review does not match the player quotation.")
        label = saved_game_credit.credit(
            unit,
            evidence,
            language,
            {"reading": readings[key]},
            use_source_statement=True,
            paraphrased=key != FARM[0],
        )
        if not label:
            raise ValueError("The saved source credit is missing.")
        selected[key] = {
            **unit,
            "draft": readings[key],
            "original_wording_sha256": canonical_sha256(claim.statement),
            "reader_visible_source_credit": label,
            "source_credits": {language: label},
        }
    return selected, evidence


def farm_ballot(
    original: JointReportExport, wording: str
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    units, evidence = select(original, "zh-CN", wording)
    return review(
        FINAL,
        units,
        evidence,
        {"old_final": FINAL.previous, "old_response_sha256": FINAL.observation},
        assessment=(
            "Independently check the proposed Simplified Chinese product-positioning "
            "passage against the original Steam store description. Check who inherited "
            "the farm plot, the tools and coins and the distinction between a premise "
            "and a promise. "
            "Judge only the supplied wording; explain any specific unsupported claim."
        ),
        require_valid_votes=True,
    )

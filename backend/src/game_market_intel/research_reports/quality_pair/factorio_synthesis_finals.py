"""Three independent finals on the two Factorio findings returned in case 157."""

import json
from collections.abc import Generator
from hashlib import sha256
from typing import cast

from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import localized_quote_review, remaining_editions
from .content import Row
from .core import Answer, Packet, encoded
from .graph import LANGUAGES, Node
from .scoped_passage_finals import Final, review
from .workflow import Awaiting

REPORT = "report-463fab0a2339"
SAMPLE = remaining_editions.SAMPLES[0]
# Request, observation and parsed answer from the closed original study.
RECEIPTS = {
    157: (
        "e6bd887d203451df48f9f318d424e545cd4f24576b0cfa0898e839f72f28a901",
        "525042f90c4c6088001a15aee575f443ebd6bd1d2355461f3561f303ac145fe7",
        "c7458ebd973e634e74c8c92118814d9dc7f048acc5fe8ff256f0118dcadfc084",
    ),
    158: (
        "5d0d8339ef9a24b6573e137593c5b757db795584cea3f9376d59fe770f5566d4",
        "0c1e111c04acd9396c4cb8bc1203b2c05d39a0d05bb495a7d901f1e99f42b724",
        "c92d308a75a91ad1984926f0a523cfdc8c1fdafd07729d4f6ced461b7210000f",
    ),
    159: (
        "adedb41bfd92a0f4439cc5a3e9903bee085e496aee6c810d190c1087711fad02",
        "dcac26d3351383d6cc56e3afdee36519118cc5ef80907bee745591ff3e8803ec",
        "21ce31c5171fef3be55f0cc229f9bf5e2cb5272299018abe10abc16c1b49ccad",
    ),
    160: (
        "2c746d591c57e6e5b87b72af33b95e982dce15f3aa9f9da60588cf81d30a8a27",
        "6ce3165ac88089229b604e7f90357367aaeecb5ed79bd2c3f87b220c2f6bd5ab",
        "a7751d7968453b1b0c5315441fcbfbc64e160c65d49fcebc43472e3c8995eeb4",
    ),
    161: (
        "6d120a30d57fe8ceaa00e093ffccd6bb6da5aab1855de300dac289844c7bae52",
        "ab76befabe45b1acd3184088af4f78db94fb246190744c788688f4518a381c8f",
        "1418a838f74da90aa4ce7fc9000338b8bcd62515047214179a9a85c10e65fef4",
    ),
    162: (
        "74d4e0c9816dc06f09090cffc1786590bf7b37e92b512250dad0958171014f11",
        "80362749eb0923ccd8c3f726a8350c6f7665a52cf427a0355087f88bc059acc1",
        "1fb02ecba7890e6781df3851fa72f560a992b143519e4e5658c22020b8dedb28",
    ),
}
FIRST_EDITION = {
    "en": "0e1dfa43603a3f4b1e559aa7edee322a983e082bdf837a1719112fea1d265c1a",
    "zh-CN": "8d910f637b281db5bc2f8020bb571d7860936ac29d4b75ad7ea5908a51f3bb8b",
    "zh-TW": "828e5d56c8b9ef476943504783741e3be4517ef4f7e62db07d24e6fa8c71c3a9",
}
NODES = tuple(
    Node(n, "candidate", "final_review", language, None, None)
    for n, language in enumerate(LANGUAGES, 176)
)
FINALS = {
    n.ordinal: Final(n, SAMPLE, previous, *RECEIPTS[previous])
    for n, previous in zip(NODES, (160, 161, 162), strict=True)
}
TARGETS = {
    "f-supported-core": (
        "core_experience_and_differentiation",
        (
            "e-0-fact-ddc67f8f057c",
            "e-0-fact-8a5b40ac9185",
            "e-0-fact-c6aabe76dabe",
            "e-0-fact-23ec24b12295",
            "e-0-fact-a42fb3a62a77",
        ),
    ),
    "f-player-contrast": (
        "player_feedback_themes",
        (
            "e-0-fact-41244716cab6",
            "e-0-fact-4f95cc3ac9ab",
            "e-0-fact-a42fb3a62a77",
        ),
    ),
}
# Hash of the exact UTF-8 JSON list [text, rationale, limitations] in each edition.
WORDING = {
    "en": {
        "f-supported-core": (
            "712168429c6a0ae478becad123ff8e6c23646072d5a05c211bfda97e4873984b"
        ),
        "f-player-contrast": (
            "c09847ec4e9c7ed1e16ba5f12ca8c34617cbfe5576768a48a62350c23202a41b"
        ),
    },
    "zh-CN": {
        "f-supported-core": (
            "48b54668f5f7b1c7f588aafa4d5be661afcaf5e9680d289eb6f4e90b6f0c63c4"
        ),
        "f-player-contrast": (
            "a7fb4381ee5ee539e50bdd86a8577d6e4b981feaffb1df85b8b952b0a0d0aa8e"
        ),
    },
    "zh-TW": {
        "f-supported-core": (
            "432df8bab7a7215eb9ace4bb5b7bf9f68602297c196b600f5a1732b553425a0f"
        ),
        "f-player-contrast": (
            "98dd280f7325e495681ce027ce0a94cab31ecd008055bbb560c446493e3b7c56"
        ),
    },
}
ROOT = canonical_sha256(
    [
        "factorio_two_revised_findings_v1",
        REPORT,
        SAMPLE.original,
        RECEIPTS,
        TARGETS,
        WORDING,
        [[str(n.operation), n.output_cap, n.reserve] for n in NODES],
    ]
)
MAXIMUM_NANO_USD = sum(n.reserve for n in NODES)


def select(
    language: ReportLanguage, revision: Packet, answer: Answer
) -> tuple[Row, Row]:
    """Recover only these localized fields from the original, attributed revision."""
    request, _, parsed = RECEIPTS[158]
    if (
        revision.fingerprint != request
        or answer.request_hash != request
        or canonical_sha256(answer.value) != parsed
    ):
        raise ValueError("Different settled Factorio revision.")
    revision.validate(answer.value)
    material = json.loads(revision.wire["input"])
    return _select(language, material, answer.value)


def _select(language: ReportLanguage, material: Row, response: Row) -> tuple[Row, Row]:
    if (
        material["subject"] != SAMPLE.title
        or material["edition_sha256"] != response["edition_sha256"]
    ):
        raise ValueError("Different revised edition.")
    units = [u for u in material["units"] if u["unit_id"] in TARGETS]
    edits = [i for i in response["items"] if i["unit_id"] in TARGETS]
    if len(units) != len(TARGETS) or {u["unit_id"] for u in units} != TARGETS.keys():
        raise ValueError("Missing or repeated finding.")
    previous = {u["unit_id"]: u["prior"] for u in units}
    places = {u["unit_id"]: u["decision"]["returned_fields"] for u in units}
    languages = {u["unit_id"]: u["decision"]["returned_languages"] for u in units}
    corrected, errors = localized_quote_review.edited_readings(
        {**response, "items": edits},
        {**material, "units": units},
        previous,
        languages,
        places,
        allow_grouped_finding_edits=True,
    )
    if errors:
        raise ValueError("Revised findings did not match the returned fields.")
    selected: Row = {}
    evidence: Row = {}
    for u in units:
        key = u["unit_id"]
        section, refs = TARGETS[key]
        wording = corrected[key][language]
        fields = ("text", "rationale", "limitations")
        if (
            u["section"] != section
            or tuple(u["support"] + u["contrary"]) != refs
            or set(wording) != set(fields)
            or sha256(encoded([wording[f] for f in fields]).encode()).hexdigest()
            != WORDING[language][key]
        ):
            raise ValueError("Finding wording, section or evidence differs.")
        selected[key] = {
            name: u[name]
            for name in (
                "unit_id",
                "classification",
                "section",
                "subject_ids",
                "confidence",
                "support",
                "contrary",
            )
        }
        selected[key].update(
            draft=wording,
            original_wording_sha256=canonical_sha256(u["draft"]),
            reader_visible_source_credit=u["source_credits"].get(language, ""),
        )
        for ref in refs:
            evidence[ref] = material["evidence"][ref]
    return selected, evidence


def ballot(
    final: Final, revision: Packet, answer: Answer
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    language = final.node.language
    if final != FINALS.get(final.node.ordinal) or language not in (
        "en",
        "zh-CN",
        "zh-TW",
    ):
        raise ValueError("Different Factorio review.")
    units, evidence = select(cast(ReportLanguage, language), revision, answer)
    return review(
        final,
        units,
        evidence,
        {
            "original": SAMPLE.original,
            "revision": answer.request_hash,
            "previous_final": final.previous,
            "previous_response": final.observation,
        },
        assessment=(
            f"Review both {language} findings independently. Check the text, rationale "
            "and limitations against the supporting and contrary evidence. Check "
            "whether the automation and late-game micromanagement comparison stays "
            "within the two players' experiences. Check the relationship between "
            "building, rising complexity and defense, including the qualification "
            "on enjoyment. "
            "Accept only relationships present in the evidence. Identify any specific "
            "unsupported wording and its source."
        ),
        require_valid_votes=True,
    )

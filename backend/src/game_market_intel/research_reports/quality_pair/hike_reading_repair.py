"""Two Chinese readings of C's saved A Short Hike. No new collection or first review."""

from collections.abc import Callable, Generator
from dataclasses import replace
from hashlib import sha256

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from ..report_language import ReportLanguage
from . import (
    cohort_trial,
    final_repair,
    passage_vote,
    prepublication_manifest,
    reading_amendment,
    reading_preflight,
)
from .blind_manifest import HIKE as HIKE
from .content import Row
from .core import Answer
from .edition_review import decision_input
from .graph import Node
from .workflow import Awaiting

COMPARISON = "f-comparisons"
PRICE = "claim-a2f8f3c323ac"
EVIDENCE = "42057c78a318a98b247987be23b76f5415403b688d3a66cf785833eb45023125"
PRICE_EVIDENCE = "a4450a6e5d890535ea87fc7eece73d5e5aca2c8fb2d60fd1884793df1fbd58e4"
WORDINGS = {
    224: "585e56120d8be110c1b463cc66c1c0168b6a4e7acfd13b1167dc09cc370b73fc",
    230: "4b762928a97d7ad1a4b6fde22121c1265eccf9184572541f28e2b6dfa0815811",
    231: "85b4d2f78188aeb05adc7fba908af43b8bea99518341e930b40cdbebcdf1faa4",
}
PRICE_WORDING = "1b6d27138a6d7950551047031856a2d9050a86e0e2c798d6178092257c29a560"
NODES = (
    Node(249, "candidate", "language_revision", "zh-CN", 230, "revise"),
    Node(250, "candidate", "final_review", "zh-CN", 249, "patched"),
)
ORDINALS = tuple(node.ordinal for node in NODES)
PREVIEW = 251
DONOR_PINS = (
    "6c74f3a4f7dc69b3edb299b5cd27745697486ddd142a290b71ba3b1d8d48ea05",
    "0ab90619a4a3d60ad2c5c0182ba5de9db276262959f44f8a970803ea5efd50bf",
)
ROOT = canonical_sha256(
    [
        "saved-chinese-readings-v1",
        HIKE.original,
        prepublication_manifest.REDELIVERY_CHAIN,
        DONOR_PINS,
        WORDINGS,
        EVIDENCE,
        PRICE_EVIDENCE,
        PRICE_WORDING,
        [[n.ordinal, str(n.operation), n.output_cap, n.reserve] for n in NODES],
    ]
)
# The first preview stopped before either operation acquired a reservation.
# Its operation IDs remain addressable and are never reused for a new grant.
CONTINUATION = (
    replace(NODES[0], ordinal=252),
    replace(NODES[1], ordinal=253, gate=252),
)
CONTINUATION_ROOT = canonical_sha256(
    [ROOT, "unused-preview-continuation", [str(n.operation) for n in CONTINUATION]]
)
# The second grant stopped before binding. Its successor requires the exact
# request reconstructed from the two closed chains after destination checks.
VERIFIED_REQUEST = "ceca048b5133fc7bc66002dc209cc2af71f8544d823e46c1a699a5ecfdd0ac73"
VERIFIED = (
    replace(NODES[0], ordinal=255),
    replace(NODES[1], ordinal=256, gate=255),
)
VERIFIED_ROOT = canonical_sha256(
    [
        CONTINUATION_ROOT,
        "verified-merged-reading",
        VERIFIED_REQUEST,
        [str(n.operation) for n in VERIFIED],
    ]
)
# A lost preview response must not reopen the stopped grant or change its input.
RECOVERY = (
    replace(NODES[0], ordinal=258),
    replace(NODES[1], ordinal=259, gate=258),
)
RECOVERY_ROOT = canonical_sha256(
    [VERIFIED_ROOT, "unbound-preview-recovery", [str(n.operation) for n in RECOVERY]]
)
WINDOWS = {
    PREVIEW: (NODES, ROOT),
    254: (CONTINUATION, CONTINUATION_ROOT),
    257: (VERIFIED, VERIFIED_ROOT),
    260: (RECOVERY, RECOVERY_ROOT),
}
BY_CASE = {n.ordinal: window for window in WINDOWS.values() for n in window[0]}
ALL_NODES = tuple(n for nodes, _ in WINDOWS.values() for n in nodes)
READINGS: dict[int, ReportLanguage] = {
    249: "zh-TW",
    250: "zh-CN",
    252: "zh-TW",
    253: "zh-CN",
    255: "zh-TW",
    256: "zh-CN",
    258: "zh-TW",
    259: "zh-CN",
}

RETURN = (
    "Compare the documented game features and their differences. These individual "
    "profiles establish neither an overall ranking nor commercial substitution "
    "or its absence. Preserve the evidence-backed comparison and state these limits."
)


def _base(final: Row, published: Row, evidence: Row, ordinal: int) -> Row:
    row: Row = published[COMPARISON]
    refs = row["support"] + row["contrary"]
    vote = final["decisions"][COMPARISON]
    if (
        row["unit_id"] != COMPARISON
        or row["section"] != "competitor_comparison"
        or final["locations"][COMPARISON]
        != {"action": "retain", "section": "competitor_comparison"}
        or vote["action"] != "accept"
        or vote["reason"] != "supported"
        or vote["duplicate_of"] is not None
        or sorted(vote["evidence_ids"]) != sorted(refs)
        or not refs
        or len(refs) != len(set(refs))
        or final["reviewed_sha256"].get(COMPARISON)
        != passage_vote.duplicate_reading_digest(row)
        or canonical_sha256(row["draft"]) != WORDINGS[ordinal]
        or canonical_sha256({k: evidence[k] for k in refs}) != EVIDENCE
    ):
        raise ValueError("Different first reading or game summaries.")
    return row


def traditional(
    units: Row,
    rows: Row,
    evidence: Row,
    published: Row,
    final: Row,
    donor: Row,
    prior: Row,
    donor_evidence: Row,
    *,
    reviewed_proposals: Row | None = None,
) -> tuple[Row, Row]:
    current = _base(final, published, evidence, 231)
    text, vote = reading_amendment.accepted_reading(
        COMPARISON,
        current,
        donor[COMPARISON],
        prior,
        evidence,
        donor_evidence,
        reviewed_proposals=reviewed_proposals,
        expected_wording=WORDINGS[224],
        expected_evidence=EVIDENCE,
    )
    return reading_amendment.apply_decisions(
        "zh-TW",
        units,
        rows,
        published,
        final,
        {COMPARISON: text},
        {COMPARISON: vote},
        {},
        basis={
            "prior_review": 224,
            "prior_wording": WORDINGS[224],
            "evidence": EVIDENCE,
        },
    )


def simplified(
    original: JointReportExport,
    units: Row,
    rows: Row,
    evidence: Row,
    published: Row,
    final: Row,
    settled_price: Answer,
    authorize: Callable[[], None],
    *,
    nodes: tuple[Node, Node] = NODES,
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    authorize()
    if original.report.report_id != HIKE.report:
        raise ValueError("Wrong original for the Chinese reader amendment.")
    current = _base(final, published, evidence, 230)
    first = final["repair"]["first_final"]
    price_refs = rows[PRICE]["support"] + rows[PRICE]["contrary"]
    if (
        PRICE in published
        or price_refs != ["fact-167c000e9909"]
        or canonical_sha256({r: evidence[r] for r in price_refs}) != PRICE_EVIDENCE
        or PRICE not in final["repair"]["withdrawn"]
    ):
        raise ValueError("The earlier price correction is not an outstanding return.")
    # Regenerate the original request, then reparse the settled response with current
    # display padding rules. This generator must never yield outside this function.
    historical = next(n for n in prepublication_manifest.NODES if n.ordinal == 234)
    replay = final_repair.revise(
        original,
        HIKE.title,
        "zh-CN",
        historical,
        units,
        rows,
        evidence,
        first,
        final_reading_version=2,
    )
    try:
        if next(replay).packet.fingerprint != settled_price.request_hash:
            raise ValueError("Different settled price revision request.")
        try:
            replay.send(settled_price)
        except StopIteration as done:
            recovered, _ = done.value
        else:
            raise ValueError("Historical price recovery requested another call.")
    finally:
        replay.close()
    price = recovered["proposed"][PRICE]
    if sha256(price["draft"].encode("utf-8")).hexdigest() != PRICE_WORDING:
        raise ValueError(
            "Recovered price wording differs from the verified correction."
        )
    reader_return = {
        "action": "revise",
        "reason": "overstatement",
        "duplicate_of": None,
        "explanation": RETURN,
        "evidence_ids": current["support"] + current["contrary"],
    }
    # This is a reader finding. Keep the model's former acceptance in the parent final.
    requested = {
        "locations": {COMPARISON: {"action": "exclude", "reason": RETURN}},
        "decisions": {COMPARISON: reader_return},
    }
    authorize()
    revised, audit = yield from final_repair.revise(
        original,
        HIKE.title,
        "zh-CN",
        nodes[0],
        units,
        {COMPARISON: current},
        evidence,
        requested,
        only=frozenset({COMPARISON}),
        final_reading_version=2,
    )
    changes = {PRICE: price, **revised.get("proposed", {})}
    correction = {PRICE: first["decisions"][PRICE]["explanation"], COMPARISON: RETURN}
    items = [
        reading_preflight.annotate(
            {
                **row,
                "previous_reading": rows[key]["draft"],
                "requested_correction": correction[key],
            },
            evidence,
            "zh-CN",
            check_comparison=True,
        )
        for key, row in changes.items()
    ]
    basis = {
        "reused_revision": 234,
        "prior_request": settled_price.request_hash,
        "price": PRICE_WORDING,
        "comparison_reader_return": reader_return,
        "new_revision": audit,
    }
    query = decision_input(HIKE.title, canonical_sha256(basis), items, evidence)
    authorize()
    votes, invalid = yield from cohort_trial.independent(
        nodes[1].ordinal,
        query,
        final_repair.REVIEW,
        compact=True,
        compare_quote_text=True,
    )
    if COMPARISON not in changes:
        changes[COMPARISON] = current
        invalid[COMPARISON] = "The targeted revision did not supply corrected wording."
    authorize()
    return reading_amendment.apply_decisions(
        "zh-CN", units, rows, published, final, changes, votes, invalid, basis=basis
    )

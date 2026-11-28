"""Rebuild the closed pilot and independently review each reader edition."""

import json
from collections.abc import Generator, Sequence
from datetime import datetime

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import JointReportPresentation
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SemanticArtifact,
)

from . import saved_trial
from .content import Row
from .core import Answer
from .editions import LOCALE
from .saved_estimate import EstimateReviewGrant
from .saved_reader_repair import FinalReview, prepare
from .workflow import Awaiting


def plans(
    original: JointReportExport,
    strategy: SemanticArtifact,
    english: JointReportPresentation,
    now: datetime,
    grant: EstimateReviewGrant,
    parents: Sequence[Answer],
) -> list[FinalReview]:
    if len(parents) != 7 or len({p.response_id for p in parents}) != 7:
        raise ValueError("Seven distinct, attributable historical responses required.")
    common, _ = saved_trial.scoped_input(original, strategy, now, grant)
    editions: Row = {}
    history: Row = {}
    flow = saved_trial.run(original, strategy, english, now, editions, grant)
    try:
        step = next(flow)
        for ordinal, reply in enumerate(parents, 11):
            if (
                step.ordinal != ordinal
                or step.packet.fingerprint != reply.request_hash
                or not reply.response_id
            ):
                raise ValueError("Different historical edition or receipt.")
            if ordinal >= 16:
                material = json.loads(step.packet.wire["input"])
                history["en" if ordinal == 16 else "zh-CN"] = (
                    step.packet,
                    material,
                    reply.value,
                )
            if ordinal < 17:
                step = flow.send(reply)
    finally:
        flow.close()
    return [
        prepare(
            common, editions["baseline"], editions["review_progress"], history, language
        )
        for language in LOCALE
    ]


def run(
    review: FinalReview, ordinal: int
) -> Generator[Awaiting, Answer, tuple[Row, Row]]:
    from . import reader_manifest

    packet, _ = review.packet()
    index = ordinal - 19
    if not 0 <= index < 3 or (
        review.language != reader_manifest.NODES[index].language
        or packet.fingerprint != reader_manifest.REQUESTS[index]
    ):
        raise ValueError("Unapproved edition or request digest.")
    reply = yield Awaiting(ordinal, packet)
    result = review.finish(reply)
    return {review.language: result["published"]}, {
        review.language: result["locations"]
    }

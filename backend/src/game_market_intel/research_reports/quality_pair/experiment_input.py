"""Rebuild fixed inputs through the existing extraction, synthesis and strategy code.

No source transport, model client, new baseline or grant is constructed here.
Only the existing three-stream replay format is supported. Event studies keep
their own independent review and cannot be smuggled into this protocol.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from game_market_intel.publication.study_reading import StudyReading

from ..competition_bundle import CompetitionBundle
from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..strategy_agents import _prompt
from ..strategy_contract import fingerprint
from ..strategy_semantic_artifact import semantic_input
from ..strategy_semantic_units import DraftSynthesis, prepare_synthesis
from . import core
from .claim_editions import Final
from .claim_graph import Graph, Link, compile_graph
from .claim_review import Review
from .claim_revision import SecondLook, inspect_content, revise_content
from .content import ContentChanges, Row, input_packet
from .experiment_protocol import Spec
from .experiment_replay import Replay, replay
from .graph import OUTPUT
from .material import Material


@dataclass(frozen=True)
class Prepared:
    original: JointReportExport
    bundle: CompetitionBundle
    now: datetime
    packet: Row
    excluded: tuple[str, ...]
    pins: tuple[str, str, str]

    @property
    def canonical(self) -> bytes:
        return self.original.model_dump_json().encode("utf-8")

    def compile(self, links: tuple[Link, ...]) -> Graph:
        return compile_graph(
            self.original, sha256(self.canonical).hexdigest(), self.packet, links
        )


def strategy_request(bundle: CompetitionBundle, now: datetime) -> core.Packet:
    return core.wire(
        _prompt("strategy_synthesis", "v2"),
        core.encoded(semantic_input(bundle, now=now)),
        DraftSynthesis,
        OUTPUT["strategy_draft"],
    )


def reconstruct(
    fixed: Material,
    replies: tuple[core.Answer, core.Answer, core.Answer],
) -> Prepared:
    """Consume exactly three server-held replies from the same authorized sample."""
    if len(replies) != 3 or len({a.response_id for a in replies if a.response_id}) != 3:
        raise ValueError("Incomplete or repeated upstream observation.")
    extraction, synthesis, strategy = replies
    original = core.report(fixed.seed, [extraction, synthesis])
    bundle = core.strategy_bundle(original, fixed.captured, fixed.now)
    request = strategy_request(bundle, fixed.now)
    if strategy.request_hash != request.fingerprint:
        raise ValueError("Different strategic input.")
    raw = request.validate(strategy.value)
    if not isinstance(raw, DraftSynthesis):
        raise ValueError("Unexpected strategy response.")
    draft = prepare_synthesis(raw, bundle, now=fixed.now)
    if not draft.findings:
        raise ValueError("No validated strategic proposal.")
    lineage = [
        [i, answer.request_hash, answer.response_id, fingerprint(answer.value)]
        for i, answer in enumerate(replies, start=1)
    ]
    packet, exclusions = input_packet(original, bundle, draft, fixed.now, lineage)
    one, two, three = (digest(row) for row in lineage)
    pins = (one, two, three)
    return Prepared(original, bundle, fixed.now, packet, tuple(exclusions), pins)


@dataclass(frozen=True)
class Reviews:
    links: tuple[Link, ...]
    first: Review
    finals: tuple[Final, ...]
    revision: tuple[ContentChanges, Review] | None = None
    ruling: SecondLook | None = None
    corrections: tuple[Final, ...] = ()


def reproduce(
    spec: Spec,
    fixed: Material,
    replies: tuple[core.Answer, core.Answer, core.Answer],
    baseline: tuple[StudyReading, ...],
    reviews: Reviews,
) -> Replay:
    """Replay a frozen six-stage result from separately held typed artifacts."""
    data = reconstruct(fixed, replies)
    canonical = data.canonical
    first = inspect_content(canonical, data.packet, reviews.links, reviews.first)
    revised = None
    if reviews.revision:
        patch, recheck = reviews.revision
        packet = revise_content(first, patch, replies[2].value, data.bundle, data.now)
        revised = inspect_content(
            canonical, packet, reviews.links, recheck, previous=first.graph
        )
    return replay(
        canonical,
        spec,
        first,
        baseline,
        data.pins,
        reviews.finals,
        revised=revised,
        adjudication=reviews.ruling,
        corrections=reviews.corrections,
    )

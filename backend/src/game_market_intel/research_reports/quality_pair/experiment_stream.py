"""Operator-side interpreter for replies that do not yet exist at registration.

Each request is derived from the prior observations. Only an invoked slot may
receive a reply. The opaque journal goes to restricted custody, never readers.
There is no model client, service location or statement in the input format.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Literal, Self

from game_market_intel.publication.study_reading import StudyReading

from ..competition_bundle import CompetitionBundle
from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from . import claim_review
from .claim_editions import Final
from .claim_graph import Frozen, Graph, Link, compile_graph
from .claim_review import Reading, Review
from .claim_revision import (
    SecondLook,
    SharedPass,
    finish,
    inspect_content,
    repair_request,
    repair_scope,
    revise_content,
)
from .content import ContentChanges, Row
from .editions import LOCALE
from .experiment_protocol import SLOTS, Decision, Run, Slot, Spec, skip_input
from .experiment_replay import FixedMaterial, Result, replay, ruling_decision


class Strategy(Frozen):
    draft: Row
    bundle: CompetitionBundle
    now: datetime


class Inputs(Frozen):
    """Pinned server inventory. The only existing editions are controls."""

    spec: Spec
    canonical: bytes
    packet: Row
    links: tuple[Link, ...]
    baseline: tuple[StudyReading, StudyReading, StudyReading]
    strategy: Strategy | None
    lineage: Hash

    def graph(self) -> Graph:
        spec = self.spec
        graph = compile_graph(
            JointReportExport.model_validate_json(self.canonical),
            sha256(self.canonical).hexdigest(),
            self.packet,
            self.links,
        )
        if (
            spec.executor != "restricted-execution-v1"
            or graph.sha256 != spec.graph_sha256
            or spec.original_sha256 != graph.original_sha256
            or spec.evidence_sha256 != digest(self.packet["evidence"])
            or any(
                r.report_id != spec.report_id or r.arm != "baseline"
                for r in self.baseline
            )
            or tuple(r.language for r in self.baseline) != tuple(LOCALE)
            or tuple(digest(r.model_dump(mode="json")) for r in self.baseline)
            != spec.baseline
            or self.lineage
            != digest(
                [
                    spec.root,
                    "control-v1",
                    "claim-editions-v1",
                    digest(self.strategy.model_dump(mode="json"))
                    if self.strategy
                    else None,
                ]
            )
        ):
            raise ValueError("Unbound fixed inputs.")
        return graph

    @classmethod
    def restore(cls, wire: bytes, expected: str, spec: Spec) -> Self:
        if len(wire) > 4194304 or sha256(wire).hexdigest() != expected:
            raise ValueError("Unbound inventory digest.")
        value = cls.model_validate_json(wire)
        if value.spec != spec or value.model_dump_json().encode() != wire:
            raise ValueError("Different sample.")
        value.graph()
        return value


@dataclass(frozen=True)
class Request:
    slot: Slot
    pin: str
    graph: Graph
    packet: Row
    targets: tuple[str, ...]
    readings: tuple[Reading, ...]
    allowed: frozenset[str]


class Observation(Frozen):
    ordinal: int
    pin: Hash
    body: str


class Journal(Frozen):
    version: Literal["experiment-replies-v1"] = "experiment-replies-v1"
    records: tuple[Observation, ...]


class Stream:
    """Reconstruct an exact prefix after a restart. No unobserved next reply."""

    def __init__(self, inputs: Inputs) -> None:
        self.inputs = inputs
        self.graph = inputs.graph()
        self.packet = inputs.packet
        self.original = JointReportExport.model_validate_json(inputs.canonical)
        self.first: SharedPass | None = None
        self.revised: SharedPass | None = None
        self.ruling: SecondLook | None = None
        self.finals: list[Final] = []
        self.fixes: list[Final] = []
        self.rows: tuple[Reading, ...] = ()
        self.records: list[Observation] = []
        self.steps: list[Result | None] = []
        self.failed = False

    @property
    def shared(self) -> SharedPass:
        current = self.revised or self.first
        if not current:
            raise ValueError("Missing content review.")
        return current

    def request(self) -> Request | None:
        if self.failed or len(self.steps) >= len(SLOTS):
            raise ValueError("Execution has stopped.")
        slot = SLOTS[len(self.steps)]
        purpose = slot.purpose
        lang = slot.language
        targets = tuple(self.graph.index)
        allowed: frozenset[str] = frozenset()
        rows: tuple[Reading, ...] = ()
        packet = self.packet
        material: object = self.graph.sha256
        if purpose == "content_revision":
            repair = repair_request(self.shared)
            if repair is None:
                return None
            packet = repair
            targets = tuple(repair["decisions"])
            material = packet["edition_sha256"]
        elif purpose == "content_recheck":
            if self.first and self.graph == self.first.graph:
                return None
        elif purpose != "content_review":
            shared = self.shared
            targets = shared.retained
            if purpose == "language":
                material = [self.graph.sha256, targets]
            elif purpose in ("final_review", "language_recheck"):
                if purpose == "language_recheck" and self.steps[-1] is None:
                    return None
                rows = self.rows
                material = claim_review.material(self.graph, lang, targets, rows)
            else:
                finals = tuple(self.finals)
                delivery = finish(
                    self.inputs.canonical, shared, finals, adjudication=self.ruling
                )
                raw = delivery.raw
                if purpose == "adjudication":
                    disputed = {i.unit_id for i in raw.issues if i.route == "shared"}
                    targets = tuple(k for k in targets if k in disputed)
                    if not targets:
                        return None
                    material = [raw.proof_sha256, targets]
                else:
                    if lang is None:
                        raise ValueError("Missing language.")
                    allowed = repair_scope(shared, finals, raw, self.ruling)[lang]
                    if not allowed:
                        return None
                    f = next(f for f in finals if f.language == lang)
                    rows = f.readings
                    issues = claim_review.assess(
                        self.graph,
                        self.packet["evidence"],
                        targets,
                        f.review,
                        language=lang,
                        readings=rows,
                    )
                    material = [raw.proof_sha256, [i.decision_sha256 for i in issues]]
        pin = digest([self.inputs.spec.root, purpose, lang, material])
        return Request(slot, pin, self.graph, packet, targets, rows, allowed)

    def _consume(self, req: Request, body: str) -> Result:
        p = req.slot.purpose
        lang = req.slot.language
        key = req.pin
        data = self.inputs
        decision: Decision = "usable"
        output: object
        if p == "content_revision":
            patch = ContentChanges.model_validate_json(body)
            seed = data.strategy
            if seed is None:
                raise ValueError("This sample has no strategic editing rights.")
            self.packet = revise_content(
                self.shared, patch, seed.draft, seed.bundle, seed.now
            )
            self.graph = compile_graph(
                self.original,
                data.spec.original_sha256,
                self.packet,
                data.links,
                previous=self.shared.graph,
            )
            output = self.graph.sha256
        elif p in ("language", "language_revision"):
            words = json.loads(body)
            if lang is None or not isinstance(words, dict):
                raise ValueError("Invalid realization.")
            self.rows = claim_review.realize(
                self.original, self.graph, self.packet, lang, words, req.targets
            )
            output = [r.model_dump(mode="json") for r in self.rows]
        else:
            review = Review.model_validate_json(body)
            output = review.model_dump(mode="json")
            if p in ("content_review", "content_recheck"):
                stage = inspect_content(
                    data.canonical,
                    self.packet,
                    data.links,
                    review,
                    previous=self.first.graph if self.first else None,
                )
                if p == "content_review":
                    self.first = stage
                    if repair_request(stage):
                        decision = "returned"
                else:
                    self.revised = stage
                    if stage.issues:
                        decision = "returned"
                if not stage.retained and (
                    p == "content_recheck" or decision != "returned"
                ):
                    decision = "invalid"
            elif p == "adjudication":
                finals = tuple(self.finals)
                initial = finish(data.canonical, self.shared, finals)
                self.ruling = SecondLook(initial.raw.proof_sha256, review)
                decision = ruling_decision(self.shared, finals, initial, self.ruling)
            else:
                if lang is None:
                    raise ValueError("Missing review language.")
                issues = claim_review.assess(
                    self.graph,
                    self.packet["evidence"],
                    req.targets,
                    review,
                    language=lang,
                    readings=req.readings,
                )
                final = Final(lang, req.readings, review)
                if issues:
                    decision = "returned"
                if p == "final_review":
                    if any(i.route == "shared" for i in issues):
                        decision = "disputed"
                    self.finals.append(final)
                else:
                    self.fixes.append(final)
                    finish(
                        data.canonical,
                        self.shared,
                        tuple(self.finals),
                        adjudication=self.ruling,
                        corrections=tuple(self.fixes),
                    )
        return Result(key, digest(output), decision)

    def accept(self, record: Observation) -> Result:
        req = self.request()
        if not req or req.pin != record.pin or req.slot.ordinal != record.ordinal:
            raise ValueError("Observation for a different request.")
        try:
            result = self._consume(req, record.body)
        except (ValueError, TypeError, KeyError):
            result = Result(req.pin, digest(["invalid", record.body]), "invalid")
        self.records.append(record)
        self.steps.append(result)
        self.failed = result.decision == "invalid"
        return result

    def skip(self) -> None:
        if self.request() is not None:
            raise ValueError("Cannot skip a required call.")
        self.steps.append(None)

    def seal(self, run: Run) -> FixedMaterial:
        data = self.inputs
        if not self.first or self.failed or len(self.steps) != 16:
            raise ValueError("No completed chain.")
        result = replay(
            data.canonical,
            data.spec,
            self.first,
            data.baseline,
            data.spec.upstream,
            tuple(self.finals),
            revised=self.revised,
            adjudication=self.ruling,
            corrections=tuple(self.fixes),
        )
        if result.steps != tuple(self.steps) or not result.editions:
            raise ValueError("No matching publication.")
        result.verify(run)
        return FixedMaterial(
            canonical=data.canonical, baseline=data.baseline, result=result
        )

    @classmethod
    def resume(cls, inputs: Inputs, records: tuple[Observation, ...], run: Run) -> Self:
        if inputs.spec != run.spec:
            raise ValueError("Another run.")
        stream = cls(inputs)
        for row in run.history:
            op = row.operation
            if row.state in ("unknown", "released"):
                raise ValueError("Do not replay a dispatch or a release.")
            req = stream.request()
            if req is None:
                pin = skip_input(op.parent_sha256, op.slot)
                if (
                    op.input_sha256 != pin
                    or row.decision != "skipped"
                    or row.output_sha256 != digest([pin, "no-call"])
                ):
                    raise ValueError("Changed skip.")
                stream.skip()
                continue
            if req.pin != op.input_sha256:
                raise ValueError("Changed input.")
            if row.state == "reserved":
                break
            index = len(stream.records)
            if index >= len(records):
                raise ValueError("Missing observation.")
            result = stream.accept(records[index])
            if row.state == "settled" and (
                row.output_sha256 != result.output_sha256
                or row.decision != result.decision
            ):
                raise ValueError("Output differs from receipt.")
        if tuple(stream.records) != records:
            raise ValueError("Foreign or premature observation.")
        return stream

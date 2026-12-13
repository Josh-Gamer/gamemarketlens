"""Reproduce the six responsibilities from fixed inputs and recorded operations.

This entry point has no dispatch capability. It validates the selected report,
prepared strategic content, independent verdicts, and first paired editions
against the exact sequence stored by the experiment authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from game_market_intel.publication.study_reading import StudyReading

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256 as digest
from ..report_language import ReportLanguage
from ..strategy_contract import Hash
from . import claim_review
from .claim_editions import Final
from .claim_graph import Frozen
from .claim_revision import (
    FirstDelivery,
    Followup,
    SecondLook,
    SharedPass,
    finish,
    inspect_content,
    repair_request,
    repair_scope,
)
from .editions import LOCALE
from .experiment_protocol import (
    REPAIRS,
    SLOTS,
    Decision,
    Purpose,
    ReadingEdition,
    Run,
    Spec,
    skip_input,
)


@dataclass(frozen=True)
class Result:
    input_sha256: str
    output_sha256: str
    decision: Decision


class ReviewArchive(Frozen):
    """Private evidence. Never part of a StudyReading or public BFF response."""

    first: SharedPass
    revised: SharedPass | None
    finals: tuple[Final, ...]
    ruling: SecondLook | None
    corrections: tuple[Final, ...]


@dataclass(frozen=True)
class Replay:
    """A complete bounded trace, or a legacy read-only projection."""

    spec: Spec
    delivery: FirstDelivery
    steps: tuple[Result | None, ...]
    editions: tuple[ReadingEdition, ...]
    audit: ReviewArchive | None = None

    def verify(self, run: Run, *, complete: bool = True) -> None:
        if run.spec != self.spec or (complete and len(run.history) != len(self.steps)):
            raise ValueError("Wrong experiment or incomplete execution.")
        previous = run.spec.root
        for receipt, step in zip(run.history, self.steps, strict=False):
            op = receipt.operation
            if step is None:
                key = skip_input(previous, op.slot)
                step = Result(key, digest([key, "no-call"]), "skipped")
            if (
                receipt.state != "settled"
                or op.input_sha256 != step.input_sha256
                or receipt.output_sha256 != step.output_sha256
                or receipt.decision != step.decision
            ):
                raise ValueError("Unsettled or substituted experiment result.")
            previous = receipt.key


class FixedMaterial(Frozen):
    """Server-owned fixed inputs and synthetic results, never a client spec."""

    canonical: bytes
    baseline: tuple[StudyReading, StudyReading, StudyReading]
    result: Replay

    @classmethod
    def restore(cls, wire: bytes, expected: str, spec: Spec) -> FixedMaterial:
        if len(wire) > 4194304 or sha256(wire).hexdigest() != expected:
            raise ValueError("Wrong material digest.")
        saved = cls.model_validate_json(wire)
        if (
            saved.result.spec != spec
            or len(saved.result.steps) != len(SLOTS)
            or sha256(saved.canonical).hexdigest() != spec.original_sha256
            or tuple(digest(r.model_dump(mode="json")) for r in saved.baseline)
            != spec.baseline
        ):
            raise ValueError("Unbound experiment material.")
        audit = saved.result.audit
        if audit is None:
            legacy = saved.model_dump_json(exclude={"result": {"audit"}}).encode()
            if legacy != wire:
                raise ValueError("Unbound legacy projection.")
            return saved
        rebuilt = replay(
            saved.canonical,
            spec,
            audit.first,
            saved.baseline,
            spec.upstream,
            audit.finals,
            revised=audit.revised,
            adjudication=audit.ruling,
            corrections=audit.corrections,
        )
        if saved.model_dump_json().encode() != wire or rebuilt != saved.result:
            raise ValueError("Unbound review archive.")
        return saved


class FollowupRef(Frozen):
    """Two immutable custody objects, never a replacement of the first run."""

    first: Spec
    later: Spec
    first_sha256: Hash
    later_sha256: Hash
    trace_sha256: Hash

    def restore(
        self, original: bytes, repair: bytes
    ) -> tuple[FixedMaterial, FixedMaterial]:
        if self.first.study == self.later.study or self.first != self.later.model_copy(
            update={"study": self.first.study, "sample": self.first.sample}
        ):
            raise ValueError("Expected a separate experiment on the same inputs.")
        prior = FixedMaterial.restore(original, self.first_sha256, self.first)
        follow = FixedMaterial.restore(repair, self.later_sha256, self.later)
        if prior.result.audit is None or follow.result.audit is None:
            raise ValueError("Both review archives are required.")
        Followup(self.trace_sha256, follow.result.delivery).separate(
            prior.result.delivery
        )
        return prior, follow


def _validate_inputs(
    canonical: bytes,
    spec: Spec,
    first: SharedPass,
    baseline: tuple[StudyReading, ...],
    upstream: tuple[str, str, str],
) -> None:
    original = JointReportExport.model_validate_json(canonical)
    if (
        first.previous
        or first.graph.parent
        or spec.upstream != upstream
        or original.report.report_id != spec.report_id
        or sha256(canonical).hexdigest() != spec.original_sha256
        or spec.graph_sha256 != first.graph.sha256
        or digest(first.packet["evidence"]) != spec.evidence_sha256
        or tuple(b.language for b in baseline) != tuple(LOCALE)
        or tuple(digest(b.model_dump(mode="json")) for b in baseline) != spec.baseline
        or any(b.report_id != spec.report_id or b.arm != "baseline" for b in baseline)
    ):
        raise ValueError("Original, upstream receipts or paired baseline changed.")
    if (
        inspect_content(
            canonical,
            first.packet,
            tuple(c.link for c in first.graph.claims),
            first.ballot,
        )
        != first
    ):
        raise ValueError("First content pass was not reconstructed.")


def ruling_decision(
    shared: SharedPass,
    finals: tuple[Final, ...],
    delivery: FirstDelivery,
    ruling: SecondLook,
) -> Decision:
    allowed = repair_scope(shared, finals, delivery.raw, ruling)
    denied = claim_review.assess(
        shared.graph,
        shared.packet["evidence"],
        tuple(v.unit_id for v in ruling.review.decisions),
        ruling.review,
    )
    if not denied:
        return "usable"
    mask = sum(1 << i for i, lang in enumerate(LOCALE) if allowed[lang])
    if not mask and not any(i.route == "language" for i in delivery.raw.issues):
        return "returned"
    return REPAIRS[mask]


def replay(
    canonical: bytes,
    spec: Spec,
    first: SharedPass,
    baseline: tuple[StudyReading, ...],
    upstream: tuple[str, str, str],
    finals: tuple[Final, ...],
    *,
    revised: SharedPass | None = None,
    adjudication: SecondLook | None = None,
    corrections: tuple[Final, ...] = (),
) -> Replay:
    """Compile server-reconstructed material only. No prompts or catalog from a spec."""
    _validate_inputs(canonical, spec, first, baseline, upstream)
    entries: dict[tuple[Purpose, ReportLanguage | None], Result] = {}

    def record(
        purpose: Purpose,
        inputs: object,
        output: object,
        decision: Decision = "usable",
        language: ReportLanguage | None = None,
    ) -> None:
        key = (purpose, language)
        if key in entries:
            raise ValueError("A logical operation has already been recorded.")
        entries[key] = Result(
            digest([spec.root, purpose, language, inputs]), digest(output), decision
        )

    request = repair_request(first)
    record(
        "content_review",
        first.graph.sha256,
        first.ballot.model_dump(mode="json"),
        "returned" if request else "usable",
    )
    if bool(request) != bool(revised):
        raise ValueError("Content revision does not follow the shared ballot.")
    if revised and request:
        if (
            revised.previous != first.graph
            or revised.packet.get("request") != request["edition_sha256"]
            or revised.graph.parent != first.graph.sha256
            or inspect_content(
                canonical,
                revised.packet,
                tuple(c.link for c in revised.graph.claims),
                revised.ballot,
                previous=first.graph,
            )
            != revised
        ):
            raise ValueError("Unbound shared revision.")
        # Dependency versions can change transitively. Only directly returned
        # placements may change wording, never dependency edges or evidence.
        if (
            first.packet["evidence"] != revised.packet["evidence"]
            or any(
                c.link != first.graph.index[c.key].link for c in revised.graph.claims
            )
            or any(
                a != b and a["unit_id"] not in request["decisions"]
                for a, b in zip(
                    first.packet["units"], revised.packet["units"], strict=True
                )
            )
        ):
            raise ValueError("A shared edit changed unrelated content or evidence.")
        record("content_revision", request["edition_sha256"], revised.graph.sha256)
        record(
            "content_recheck",
            revised.graph.sha256,
            revised.ballot.model_dump(mode="json"),
            "returned" if revised.issues else "usable",
        )
    shared = revised or first
    delivery = finish(
        canonical, shared, finals, adjudication=adjudication, corrections=corrections
    )
    if not shared.retained:
        raise ValueError("No accepted content remains for language realization.")
    changed = {f.language: f for f in corrections}
    disputes = {
        issue.unit_id for issue in delivery.raw.issues if issue.route == "shared"
    } & set(shared.retained)
    if disputes and not adjudication:
        raise ValueError("Missing independent adjudication.")
    permitted = repair_scope(shared, finals, delivery.raw, adjudication)
    if adjudication:
        ruling = adjudication.review
        affected = tuple(k for k in shared.retained if k in disputes)
        decision = ruling_decision(shared, finals, delivery, adjudication)
        record(
            "adjudication",
            [delivery.raw.proof_sha256, affected],
            ruling.model_dump(mode="json"),
            decision,
        )
    for f in finals:
        lang = f.language
        rows = [r.model_dump(mode="json") for r in f.readings]
        record("language", [shared.graph.sha256, shared.retained], rows, language=lang)
        issues = claim_review.assess(
            shared.graph,
            shared.packet["evidence"],
            shared.retained,
            f.review,
            language=lang,
            readings=f.readings,
        )
        objections = {i.unit_id for i in issues if i.route == "shared"}
        record(
            "final_review",  # Preserve the independent raw verdict.
            f.review.material_sha256,
            f.review.model_dump(mode="json"),
            "disputed" if objections else "returned" if issues else "usable",
            lang,
        )
        if not permitted[lang]:
            if lang in changed:
                raise ValueError("No authorized revision for this language.")
            continue
        # A no-change proposal still needs an independent final. A failed
        # response with no review can never project a complete paid chain.
        if lang not in changed:
            raise ValueError("Missing recheck after a returned final.")
        after = changed[lang]
        patch = [r.model_dump(mode="json") for r in after.readings]
        record(
            "language_revision",
            [delivery.raw.proof_sha256, [i.decision_sha256 for i in issues]],
            patch,
            language=lang,
        )
        remaining = claim_review.assess(
            shared.graph,
            shared.packet["evidence"],
            shared.retained,
            after.review,
            language=lang,
            readings=after.readings,
        )
        record(
            "language_recheck",
            after.review.material_sha256,
            after.review.model_dump(mode="json"),
            "returned" if remaining else "usable",
            lang,
        )
    steps = tuple(entries.pop((slot.purpose, slot.language), None) for slot in SLOTS)
    if entries:
        raise ValueError("Unplanned operation.")
    editions: tuple[ReadingEdition, ...] = ()
    if delivery.first_visible:
        editions = tuple(
            ReadingEdition(
                language=r.language,
                arm=r.arm,
                version="first",
                digest=digest(r.model_dump(mode="json")),
            )
            for r in (*baseline, *delivery.first_visible.readings)
        )
    audit = ReviewArchive(
        first=first,
        revised=revised,
        finals=finals,
        ruling=adjudication,
        corrections=corrections,
    )
    return Replay(spec, delivery, steps, editions, audit)

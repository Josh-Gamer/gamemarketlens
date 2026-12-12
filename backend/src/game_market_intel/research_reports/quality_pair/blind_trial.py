"""Rebuild both first editions from the same licensed, already translated report."""

from collections.abc import Generator, Mapping
from datetime import datetime

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from ..report_language import JointReportPresentation, ReportLanguage
from ..strategy_agents import _prompt
from ..strategy_contract import StrategyBundle, fingerprint
from ..strategy_news_bundle import NewsStrategyBundle
from ..strategy_numeric_sources import build_numeric_catalog
from ..strategy_semantic_artifact import SemanticArtifact, review_draft, semantic_input
from ..strategy_semantic_units import (
    DraftReview,
    DraftSynthesis,
    PreparedSynthesis,
    prepare_review,
    prepare_synthesis,
)
from . import blind_manifest as batch
from . import cohort_trial, coverage_manifest, prepublication_manifest
from .content import Row, edition, input_packet, word_fields
from .core import Answer, encoded, wire
from .editions import LOCALE, base_readings, make_reading
from .saved_trial import _ask
from .workflow import Awaiting


def retained_input(
    artifact: SemanticArtifact,
    now: datetime,
    *,
    expected_findings: int = 6,
    omit_commercial: tuple[str, ...] = (),
) -> NewsStrategyBundle:
    """The old commercial grant does not authorize sending those metrics again."""
    saved = artifact.bundle
    if (
        not isinstance(saved, NewsStrategyBundle)
        or not 1 <= expected_findings <= 16
        or len(artifact.accepted) != expected_findings + len(omit_commercial)
    ):
        raise ValueError("Different saved review.")
    saved.require_retained(now)
    limited = NewsStrategyBundle.model_validate(
        dict(
            schema_version="strategy_evidence_v8"
            if saved.news_view.mixed
            else "strategy_evidence_v4",
            base=saved.base.model_dump(),
            news=saved.news.model_dump(),
        )
    )
    limited.require_retained(now)
    if (
        limited.commercial is not None
        or limited.base != saved.base
        or limited.news != saved.news
    ):
        raise ValueError("Original noncommercial material changed.")
    if omit_commercial:
        commercial = {
            row.evidence_id
            for group in saved.commercial_materials(
                now=saved.news.completed_at, check=lambda: None
            )
            for row in group.evidence
        }
        affected = sorted(
            item.finding_id
            for item in artifact.accepted
            if commercial.intersection((*item.supports, *item.counterevidence))
        )
        if tuple(affected) != omit_commercial:
            raise ValueError("The original commercial dependencies changed.")
    catalog = build_numeric_catalog(limited, now=now)
    for finding in artifact.accepted:
        if finding.finding_id in omit_commercial:
            continue
        bound = set(finding.supports + finding.counterevidence)
        for word in (
            finding.text,
            finding.rationale,
            finding.limitations,
            finding.condition,
            finding.validation_metric,
            finding.stop_condition,
        ):
            if word is not None:
                word.require_catalog(catalog)
                if any(n.evidence_id not in bound for n in word.numeric_facts.facts):
                    raise ValueError("Numeric source differs from the finding.")
    return limited


def _shared_draft(
    bundle: StrategyBundle, now: datetime
) -> Generator[
    Awaiting, Answer, tuple[PreparedSynthesis, set[str], list[list[object]]]
]:
    evidence = semantic_input(bundle, now=now)
    prompt = wire(
        _prompt("strategy_synthesis", "v2"),
        encoded(evidence),
        DraftSynthesis,
        batch.DRAFT.output_cap,
    )
    if prompt.fingerprint != batch.CITIES.first:
        raise ValueError("The shared draft input changed.")
    answer = yield from _ask(batch.DRAFT.ordinal, prompt)
    draft = prepare_synthesis(
        DraftSynthesis.model_validate_json(encoded(answer.value)), bundle, now=now
    )
    if not draft.findings:
        raise ValueError("No validated draft to compare.")
    packet = wire(
        _prompt("strategy_review", "v2"),
        encoded({**evidence, "draft": review_draft(draft)}),
        DraftReview,
        batch.BASELINE.output_cap,
    )
    baseline = yield from _ask(batch.BASELINE.ordinal, packet)
    reviewed = prepare_review(
        DraftReview.model_validate_json(encoded(baseline.value)), draft, bundle, now=now
    )
    return (
        draft,
        {d.finding_id for d in reviewed.decisions},
        [
            [
                batch.DRAFT.ordinal,
                answer.request_hash,
                answer.response_id,
                fingerprint(answer.value),
            ]
        ],
    )


def _material(
    spec: batch.Original,
    original: JointReportExport,
    baseline: Row,
    packet: Row,
    current: set[str],
) -> tuple[Row, Row, Row, Row]:
    common = []
    claims = {c.claim_id for c in original.report.report_claims}
    for item in packet["units"]:
        refs = item["support"] + item["contrary"]
        if not refs or set(item["support"]) & set(item["contrary"]):
            raise ValueError("Conflicting or absent source binding.")
        proof = {key: packet["evidence"][key] for key in refs}
        if item["unit_id"] in claims:
            if not set(refs) <= current:
                raise ValueError("A source is no longer available to both readers.")
        elif any(
            not (r["model_allowed"] and r["web_allowed"] and r["pdf_allowed"])
            or r["nature"] == "supplier_estimate"
            for r in proof.values()
        ):
            raise ValueError("Finding is outside this comparison.")
        common.append(dict(item, evidence=proof))
    return cohort_trial.common_material(
        spec.sample(len(common)),
        original,
        dict(subject=spec.title, units=common),
        baseline,
    )


def run(
    spec: batch.Original,
    original: JointReportExport,
    scope: StrategyBundle,
    versions: Mapping[ReportLanguage, JointReportPresentation],
    now: datetime,
    editions: Row,
    material: Row,
    artifact: SemanticArtifact | None,
    *,
    before_delivery: bool = False,
) -> cohort_trial.Flow:
    current = {
        e.original_fact_id
        for e in scope.evidence
        if e.model_allowed and e.web_allowed and e.pdf_allowed
    }
    claims = {c.claim_id for c in original.report.report_claims}
    if (
        original.report.report_id != spec.report
        or original.report.research_object.title != spec.title
        or len(claims) != len(original.report.report_claims)
        or len(claims) != spec.claims
        or set(versions) != set(LOCALE)
        or any(
            t.language != lang or t.untranslated_unit_ids
            for lang, t in versions.items()
        )
        or any(
            not c.fact_ids or not set(c.fact_ids) <= current
            for c in original.report.report_claims
        )
    ):
        raise ValueError("Incomplete or changed common inputs.")
    bundle: StrategyBundle | NewsStrategyBundle
    lineage: list[list[object]]
    if artifact is not None:
        if spec == batch.HIKE:
            bundle = retained_input(artifact, now)
        elif (
            isinstance(spec, coverage_manifest.CoverageOriginal)
            and spec in coverage_manifest.SAMPLES
        ):
            bundle = retained_input(
                artifact,
                now,
                expected_findings=spec.findings,
                omit_commercial=spec.omitted,
            )
        else:
            raise ValueError("Unregistered native analysis.")
        draft = artifact.synthesis
        accepted = {f.finding_id for f in artifact.accepted}
        if isinstance(spec, coverage_manifest.CoverageOriginal):
            accepted.difference_update(spec.omitted)
        lineage = [["bound", spec.analysis_seal]]
    elif spec == batch.CITIES:
        bundle = scope
        draft, accepted, lineage = yield from _shared_draft(scope, now)
    else:
        raise ValueError("Unexpected native strategy receipt.")
    packet, excluded = input_packet(
        original,
        bundle,
        draft,
        now,
        lineage,
        finding_ids=frozenset(accepted) if artifact is not None else None,
    )
    units = {u["unit_id"]: u for u in packet["units"]}
    prepared = review_draft(draft)["findings"]
    if (
        not isinstance(prepared, list)
        or not (claims | accepted) <= units.keys()
        or len(units) != len(packet["units"])
    ):
        raise ValueError("The common input lost approved material.")
    words = {
        f["finding_id"]: word_fields(f) for f in prepared if f["finding_id"] in units
    }
    if set(units) != claims | words.keys() or claims & words.keys():
        raise ValueError("Draft and report unit identities differ.")
    bases: Row = {
        lang: make_reading(
            original,
            units,
            words,
            lang,
            base_readings(original, t, lang),
            {},
            None,
            t.untranslated_unit_ids,
        )
        for lang, t in versions.items()
    }
    if any(r["reading"] is None for ed in bases.values() for r in ed["units"]):
        raise ValueError("Incomplete five-stage language input.")
    normalized, readings, credits, evidence = _material(
        spec, original, bases, packet, current
    )
    # The independent baseline vote must not decide which draft findings the
    # candidate can review. Filter only the reader's baseline after projection.
    if artifact is None:
        bases = {
            lang: edition(
                language=lang,
                units=[u for u in ed["units"] if u["unit_id"] in claims | accepted],
            )
            for lang, ed in bases.items()
        }
    editions["baseline"] = bases
    material.update(
        units={k: dict(u) for k, u in normalized.items()}, evidence=evidence
    )
    sample = (
        prepublication_manifest.sample(spec, len(normalized))
        if before_delivery
        else spec.sample(len(normalized))
    )
    stream = cohort_trial.review_passages(
        sample,
        original,
        packet["edition_sha256"],
        normalized,
        readings,
        credits,
        evidence,
        editions,
        capture=material.get("recover_language_finals"),
    )
    try:
        step = next(stream)
        if step.ordinal != spec.start or (
            artifact is not None and step.packet.fingerprint != spec.first
        ):
            raise ValueError("First review does not match the registered material.")
        while True:
            answer = yield step
            try:
                step = stream.send(answer)
            except StopIteration as result:
                output, proof = result.value
                proof["common_input"] = canonical_sha256(packet)
                proof["pre_review_exclusions"] = excluded
                proof["baseline_retained"] = sorted(accepted)
                return output, proof
    finally:
        stream.close()

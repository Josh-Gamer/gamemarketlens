"""Source-checked projection of three original quotations and nine saved readings."""

from dataclasses import dataclass, replace
from datetime import datetime

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from ..strategy_inputs import StrategySourceGrant
from . import saved_game_credit
from . import valley_quote_review_manifest as manifest
from .cohort_manifest import VALLEY
from .cohort_trial import Flow, review_passages
from .content import Row, claim_unit, source_record
from .editions import LOCALE
from .valley_quote_readings import READER_CREDITS_SHA256, READER_MATERIAL_SHA256

SAMPLE = replace(
    VALLEY,
    start=100,
    unit_count=3,
    review_localized_quotes=True,
    review_standalone_feedback=False,
)


@dataclass
class QuoteMaterial:
    original: JointReportExport
    units: Row
    readings: Row
    credits: Row
    evidence: Row

    def review(self, editions: Row) -> Flow:
        # The generator updates reviewed wordings and credits. Requests and any
        # replay must begin with fresh copies of the same nine originals.
        return review_passages(
            SAMPLE,
            self.original,
            manifest.ROOT,
            {
                key: {**unit, "source_credits": dict(unit["source_credits"])}
                for key, unit in self.units.items()
            },
            {key: dict(wordings) for key, wordings in self.readings.items()},
            {lang: dict(labels) for lang, labels in self.credits.items()},
            self.evidence,
            editions,
            corrected_only=True,
        )


def require_steam_use(
    original: JointReportExport, grants: tuple[StrategySourceGrant, ...], now: datetime
) -> None:
    scope = original.descriptor.scope
    (use,) = [u for u in scope.use_versions if u.stream == "steam_reviews"]
    (grant,) = [
        g
        for g in grants
        if g.stream == use.stream and g.original_use_version == use.version
    ]
    if (
        scope.base_for(use.stream) is not None
        or not (use.storage and use.model_text and use.display)
        or (use.retention_until is not None and now >= use.retention_until)
        or not (grant.storage and grant.model_text and grant.display)
        or grant.synthetic
        or now >= grant.expires_at
    ):
        raise ValueError("Current or original Steam review authority is unavailable.")


def project(original: JointReportExport, passages: Row) -> QuoteMaterial:
    if canonical_sha256(passages) != READER_MATERIAL_SHA256:
        raise ValueError("Saved reader wordings differ from the approved editions.")
    if set(passages) != {key for key, _ in manifest.CLAIMS}:
        raise ValueError("Different set of saved comments.")
    claims = {c.claim_id: c for c in original.report.report_claims}
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    units: Row = {}
    readings: Row = {}
    credits: Row = {lang: {} for lang in LOCALE}
    evidence: Row = {}
    for key, ref in manifest.CLAIMS:
        wordings = passages[key]
        if (
            not isinstance(wordings, dict)
            or set(wordings) != set(LOCALE)
            or not all(isinstance(t, str) and t.strip() for t in wordings.values())
        ):
            raise ValueError("The three reader languages are required.")
        fact = facts[ref]
        source = sources[fact.source_id]
        unit = claim_unit(claims[key])
        record = source_record(fact, source)
        if (
            unit["support"] != [ref]
            or source.stream != "steam_reviews"
            or source.synthetic
            or not saved_game_credit.bound_steam_quote(original, unit, {ref: record})
        ):
            raise ValueError(
                "The saved passage is not its bound original Steam review."
            )
        evidence[ref] = record
        readings[key] = {lang: wordings[lang] for lang in LOCALE}
        unit["source_credits"] = {}
        for lang in LOCALE:
            label = saved_game_credit.credit(
                unit,
                {ref: record},
                lang,
                {"reading": wordings[lang]},
                use_source_statement=True,
            )
            if not label:
                raise ValueError("The original Steam credit is missing.")
            credits[lang][key] = label
            unit["source_credits"][lang] = label
        units[key] = unit
    if (
        canonical_sha256({k: u["source_credits"] for k, u in units.items()})
        != READER_CREDITS_SHA256
    ):
        raise ValueError("Source credits do not match the saved editions.")
    return QuoteMaterial(original, units, readings, credits, evidence)

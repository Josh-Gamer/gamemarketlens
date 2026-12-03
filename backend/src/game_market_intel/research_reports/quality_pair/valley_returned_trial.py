"""Resume the normal wording review with the three translations excluded at finals."""

from dataclasses import replace

from ..joint_report import JointReportExport
from ..model_recovery import canonical_sha256
from . import saved_game_credit
from . import valley_returned_manifest as manifest
from .cohort_trial import Flow, review_after_content
from .content import Row, claim_unit, source_record
from .edition_review import decision_input
from .editions import LOCALE
from .localized_quote_review import QuoteEdit, ScopedRevisions
from .valley_quote_trial import SAMPLE, QuoteMaterial

# The first ballot established eligibility. The later language finals and the
# original-source audit narrowed their objections to these specific clauses.
RETURN_REASONS = {
    manifest.CRASH[0]: (
        "The English revision retained both symptoms but guessed the meaning of "
        "the last rhetorical question. Check each clause against this player."
    ),
    manifest.MODS[0]: (
        "The English estimate was already attributed, but the opening about other "
        "players was broader than the player's opinion. The Traditional Chinese "
        "revision narrowed using mods to installing them. Preserve the player's "
        "reliance on guides to continue playing."
    ),
}


def returned_material(
    original: JointReportExport, first: Row, revision: Row
) -> tuple[QuoteMaterial, Row]:
    if (
        canonical_sha256(first) != manifest.FIRST_REVIEW
        or canonical_sha256(revision) != manifest.OLD_REVISION
    ):
        raise ValueError("The closed content review or revision differs.")
    changes = ScopedRevisions.model_validate(revision)
    edits = {item.unit_id: item for item in changes.items}
    if len(edits) != len(changes.items) or edits.keys() != manifest.TARGETS.keys():
        raise ValueError("Different preceding review changes.")
    claims = {c.claim_id: c for c in original.report.report_claims}
    facts = {f.fact_id: f for f in original.report.structured_facts}
    sources = {s.source_id: s for s in original.report.source_records}
    units: Row = {}
    readings: Row = {}
    credits: Row = {lang: {} for lang in LOCALE}
    evidence: Row = {}
    votes: Row = {}
    for key, ref in (manifest.CRASH, manifest.MODS):
        fact = facts[ref]
        source = sources[fact.source_id]
        unit = claim_unit(claims[key])
        evidence[ref] = source_record(fact, source)
        first_vote = first["decisions"][key]
        languages = manifest.TARGETS[key]
        change = edits[key]
        if (
            unit["support"] != [ref]
            or source.synthetic
            or not saved_game_credit.bound_steam_quote(original, unit, evidence)
            or first_vote["verdict"] != "source_supported_revise_readings"
            or first_vote["e"] != [ref]
            or not set(languages) <= set(first_vote["returned_languages"])
            or not isinstance(change, QuoteEdit)
        ):
            raise ValueError("Different source or historical return.")
        amended = change.corrected.model_dump(by_alias=True)
        readings[key] = dict.fromkeys(LOCALE)
        unit["source_credits"] = {}
        for lang in languages:
            prior = amended[lang]
            if not prior or not prior.strip():
                raise ValueError("Missing previously reviewed translation.")
            label = saved_game_credit.credit(
                unit,
                evidence,
                lang,
                {"reading": prior},
                use_source_statement=True,
                paraphrased=True,
            )
            if not label:
                raise ValueError("Prior translation lacks its bound Steam credit.")
            readings[key][lang] = prior
            unit["source_credits"][lang] = label
            credits[lang][key] = label
        units[key] = unit
        votes[key] = {
            "action": "accept",
            "reason": "supported",
            "explanation": RETURN_REASONS[key],
            "evidence_ids": [ref],
            "duplicate_of": None,
            "returned_languages": list(languages),
        }
    return QuoteMaterial(original, units, readings, credits, evidence), votes


def review(material: QuoteMaterial, votes: Row, editions: Row) -> Flow:
    sample = replace(SAMPLE, start=105, unit_count=2, review_standalone_feedback=True)
    units = {
        k: {**u, "source_credits": dict(u["source_credits"])}
        for k, u in material.units.items()
    }
    seed = decision_input(
        sample.title, manifest.ROOT, list(units.values()), material.evidence
    )
    return review_after_content(
        sample,
        material.original,
        seed,
        units,
        {k: dict(r) for k, r in material.readings.items()},
        {lang: dict(labels) for lang, labels in material.credits.items()},
        material.evidence,
        editions,
        votes,
        {},
        corrected_only=True,
    )

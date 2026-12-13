"""Read two bound originals in memory. No presentation, model lookup or dispatch."""

from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from typing import LiteralString
from uuid import UUID

import psycopg

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair.blind_trial import retained_input
from game_market_intel.research_reports.quality_pair.coverage_manifest import (
    SAMPLES,
    CoverageOriginal,
)
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_review_manifest import OWNER_SHA256
from game_market_intel.research_reports.strategy_inputs import (
    StrategyRequest,
    StrategySelection,
    build_bundle,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import original_bundle
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.report_extension_snapshot import (
    StoredTranslationSnapshot,
)
from tools.database_archive import Inventory, checked
from tools.database_diagnostics import Denied, Role

# These observations never establish a new-purpose grant or provider custody.
ORIGIN_CHECKS = (
    "saved_bytes",
    "subject_and_claim_count",
    "three_original_bound_editions",
    "strategy_subject",
    "analysis_seal",
    "root_retention",
    "strategy_retention",
    "noncommercial_projection",
    "current_policy_enabled",
    "policy_covers_owner",
    "current_root_evidence",
    "all_cited_root_facts_eligible",
)

_ORIGINAL: LiteralString = """
SELECT r.owner_user_id,a.content,s.run_id,b.content,p.content,c.enabled,
       transaction_timestamp()
FROM gmi.automatic_reports r
JOIN gmi.automatic_report_artifacts a USING(owner_user_id,report_id)
JOIN gmi.strategy_attempts s USING(owner_user_id,report_id)
JOIN gmi.strategy_inputs i USING(owner_user_id,report_id,run_id)
JOIN gmi.strategy_artifacts b USING(owner_user_id,run_id)
CROSS JOIN gmi.uniform_research_control c
JOIN gmi.uniform_research_policies p ON p.revision=c.revision
WHERE encode(sha256(convert_to(r.owner_user_id::text,'UTF8')),'hex')=%s
  AND r.report_id=%s AND r.lifecycle_state='active'
  AND r.report_family='joint_game_evidence' AND a.artifact_kind='json'
  AND a.sha256=%s AND a.sha256=i.original_sha256
  AND octet_length(a.content) BETWEEN 1 AND 1048576
  AND s.state='completed' AND s.artifact_sha256=b.sha256
  AND b.sha256=%s AND octet_length(b.content) BETWEEN 1 AND 1048576
  AND c.singleton=1 AND p.sha256=encode(sha256(p.content),'hex')
LIMIT 2
"""
_EDITIONS: LiteralString = """
SELECT v.attempt_id,t.content,v.binding
FROM gmi.report_translation_attempts v
JOIN gmi.report_translation_artifacts t USING(owner_user_id,report_id,attempt_id)
WHERE v.owner_user_id=%s AND v.report_id=%s AND v.progress='completed'
  AND v.settled_usd_nano IS NOT NULL AND t.sha256=v.artifact_sha256
  AND t.sha256=ANY(%s::text[]) AND octet_length(t.content) BETWEEN 1 AND 1048576
LIMIT 4
"""


def _editions(
    spec: CoverageOriginal,
    owner: UUID,
    original: bytes,
    rows: list[tuple[object, ...]],
    now: datetime,
) -> dict[str, list[str]]:
    seals: dict[str, list[str]] = {}
    seen: set[UUID] = set()
    for attempt, payload, binding in rows:
        if (
            not isinstance(attempt, UUID)
            or attempt in seen
            or type(payload) is not bytes
        ):
            raise Denied
        seen.add(attempt)
        snap = StoredTranslationSnapshot.capture(
            payload, owner, spec.report, None, attempt
        )
        saved = snap.validate(original)
        lang = saved.binding.language
        checksum = sha256(payload).hexdigest()
        if (
            lang in seals
            or lang not in LOCALE
            or checksum != spec.translations[tuple(LOCALE).index(lang)]
            or saved.binding.model_dump(mode="json") != binding
            or saved.completed_at > now
            or saved.presentation.untranslated_unit_ids
        ):
            raise Denied
        seals[lang] = [str(attempt), checksum]
    if set(seals) != set(LOCALE):
        raise Denied
    return seals


def _source_flags(
    spec: CoverageOriginal,
    owner: UUID,
    raw: bytes,
    original: JointReportExport,
    policy: bytes,
    enabled: bool,
    now: datetime,
) -> tuple[bool, bool, bool]:
    if not enabled:
        return False, False, False
    try:
        current = UniformResearchPolicy.model_validate_json(policy)
        grants = current.model_plan(owner, now).source_grants
    except (ValueError, ResearchCostUnavailable):
        return False, False, False
    try:
        request = StrategyRequest(
            purpose="Paired first-edition comparison from the same saved report",
            platform="Windows",
            region="US",
            as_of=original.report.generated_at,
            selections=(
                StrategySelection(
                    report_id=spec.report,
                    original_sha256=spec.original,
                    role="target",
                    selection_reason=(
                        "Same saved game and source evidence for both workflows"
                    ),
                ),
            ),
        )
        scope = build_bundle(request, {spec.report: raw}, tuple(grants), now=now)
    except (ValueError, ResearchCostUnavailable):
        return True, False, False
    eligible = {
        e.original_fact_id
        for e in scope.evidence
        if e.model_allowed and e.web_allowed and e.pdf_allowed
    }
    claims = original.report.report_claims
    return (
        True,
        bool(eligible),
        bool(claims)
        and all(bool(c.fact_ids) and set(c.fact_ids) <= eligible for c in claims),
    )


def assess(
    spec: CoverageOriginal,
    data: tuple[object, ...],
    rows: list[tuple[object, ...]],
) -> tuple[bool, ...]:
    owner, raw, run, analysis, policy, enabled, now = data
    if (
        not isinstance(owner, UUID)
        or sha256(str(owner).encode()).hexdigest() != OWNER_SHA256
        or type(raw) is not bytes
        or sha256(raw).hexdigest() != spec.original
        or not isinstance(run, UUID)
        or type(analysis) is not bytes
        or sha256(analysis).hexdigest() != spec.analysis
        or type(policy) is not bytes
        or type(enabled) is not bool
        or not isinstance(now, datetime)
    ):
        raise Denied
    original = JointReportExport.model_validate_json(raw)
    report = original.report
    scope = original.descriptor.scope
    subject = (
        report.report_id == spec.report
        and report.research_object.title == spec.title
        and report.generated_at <= now
        and len(report.report_claims) == spec.claims
        and {
            b.provider_id
            for b in scope.bindings
            if b.stream in ("steam_store", "steam_reviews")
        }
        == {str(spec.app)}
    )
    root_retained = bool(scope.use_versions) and all(
        u.storage and (u.retention_until is None or u.retention_until > now)
        for u in scope.use_versions
    )
    saved = SavedSemanticResearch.model_validate_json(analysis)
    artifact = saved.artifact
    target = original_bundle(saved).scope.subjects[0]
    strategy = (
        UUID(hex=artifact.analysis_id.removeprefix("strategy-")) == run
        and target.original_report_id == spec.report
        and target.original_sha256 == spec.original
        and isinstance(artifact.bundle, NewsStrategyBundle)
        and artifact.bundle.news.context.owner_user_id == owner
    )
    try:
        saved.require_readable(now)
        retained = True
    except (ValueError, ResearchCostUnavailable):
        retained = False
    try:
        projected = (
            retained
            and retained_input(
                artifact,
                now,
                expected_findings=spec.findings,
                omit_commercial=spec.omitted,
            ).commercial
            is None
        )
    except (ValueError, ResearchCostUnavailable):
        projected = False
    try:
        seals = _editions(spec, owner, raw, rows, now)
    except (Denied, ValueError, ResearchCostUnavailable):
        seals = {}
    seal = (
        bool(seals)
        and canonical_sha256(
            dict(
                original=spec.original,
                strategy=spec.analysis,
                run=str(run),
                translations=seals,
            )
        )
        == spec.analysis_seal
    )
    return (
        True,
        subject,
        bool(seals),
        strategy,
        seal,
        root_retained,
        retained,
        projected,
        enabled,
        *_source_flags(spec, owner, raw, original, policy, enabled, now),
    )


async def inspect_origin(
    db: psycopg.AsyncConnection[tuple[object, ...]], role: Role
) -> Inventory:
    if role is not Role.OWNER:
        raise Denied
    results = []
    for spec in SAMPLES:
        root = await db.execute(
            _ORIGINAL, (OWNER_SHA256, spec.report, spec.original, spec.analysis)
        )
        data = await root.fetchall()
        if len(data) != 1:
            raise Denied
        editions = await db.execute(
            _EDITIONS, (data[0][0], spec.report, list(spec.translations))
        )
        results.append(assess(spec, data[0], await editions.fetchall()))
    return checked(tuple(results), "origin")

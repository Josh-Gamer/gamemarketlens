"""Versioned direct-subject evidence beside immutable saved strategic originals."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.competition_conflicts import (
    price_disagreements,
)
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.joint_contract import (
    utc,
)
from game_market_intel.research_reports.language_semantics import (
    LANGUAGE_LIMITATIONS,
    LanguageSemanticMaterial,
    language_semantics,
)
from game_market_intel.research_reports.play_semantics import (
    PLAY_LIMITATIONS,
    PlaySemanticMaterial,
    play_semantics,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyBundle,
    StrategyEvidence,
    StrategyMetric,
    StrategySubject,
    Text,
    fingerprint,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_news_identity import RetainedNewsIdentity
from game_market_intel.sources.itad_history_contract import HistorySnapshot
from game_market_intel.sources.itad_projection import Closed, ItadBinding


class CandidateDecision(Closed):
    igdb_id: int = Field(gt=0, le=2_147_483_647)
    role: (
        Literal["direct_competitor", "experience_reference", "commercial_reference"]
        | None
    )
    reason: Text


def automatic_candidate_decision(
    discovery: RetainedCompetitiveProfile, profile: RetainedCompetitiveProfile
) -> CandidateDecision:
    """Reuse the automatic B comparison rule; identity alone is insufficient.

    Callers still validate exact discovery membership, current use and custody.
    Explicit user choices are separate and do not use this automatic rule.
    """
    number = profile.content.profile.source_game_id
    if not all(
        source.use.model_text and source.use.display and source.use.export
        for source in (discovery, profile)
    ):
        return CandidateDecision(
            igdb_id=number,
            role=None,
            reason="Shared analysis and publication permissions are unavailable.",
        )
    target, fields = discovery.content.profile, profile.content.profile
    platform = set(fields.platforms) & set(target.platforms)
    genre = set(fields.genres) & set(target.genres)
    mode = set(fields.game_modes) & set(target.game_modes)
    if platform and (genre or mode):
        return CandidateDecision(
            igdb_id=number,
            role="experience_reference",
            reason=(
                "Provider candidate with a shared platform and at least "
                "one shared genre or play mode in exact profiles; selected "
                "in provider order. Commercial competition is unproven."
            ),
        )
    return CandidateDecision(
        igdb_id=number,
        role=None,
        reason=(
            "The retained profile does not establish a shared platform "
            "and genre or play mode; comparability remains unproven."
        ),
    )


class CollectedSubject(Closed):
    origin: Literal["direct_source_collection"] = "direct_source_collection"
    subject_id: Key
    title: str = Field(min_length=1, max_length=300)
    role: Literal["direct_competitor", "experience_reference", "commercial_reference"]
    identity: str = Field(pattern=r"^IGDB:[1-9][0-9]{0,9}$")
    selection_reason: Text
    discovery_sha256: Hash
    discovery_locator: str = Field(pattern=r"^/similar_games/[0-9]{1,2}$")


class CompetitionScope(Closed):
    purpose: str = Field(min_length=1, max_length=300)
    platform: str
    region: str
    as_of: datetime
    recent_days: int = Field(ge=1, le=365)
    history_days: int = Field(ge=1, le=730)
    subjects: tuple[StrategySubject | CollectedSubject, ...] = Field(
        min_length=1, max_length=6
    )
    _utc = field_validator("as_of")(utc)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if (
            self.subjects[0].role != "target"
            or any(row.role == "target" for row in self.subjects[1:])
            or len({row.subject_id for row in self.subjects}) != len(self.subjects)
            or len({row.identity for row in self.subjects}) != len(self.subjects)
        ):
            raise ValueError("Competitive subjects must remain distinct.")
        return self


class SubjectHistory(Closed):
    subject_id: Key
    snapshot: HistorySnapshot

    @property
    def evidence_id(self) -> str:
        return "e-history-" + self.subject_id


class CompetitionBundle(Closed):
    schema_version: Literal[
        "strategy_evidence_v2",
        "strategy_evidence_v3",
        "strategy_evidence_v6",
        "strategy_evidence_v7",
    ] = "strategy_evidence_v2"
    # Already owner-read and independently granted via build_bundle().
    base: StrategyBundle
    collected_at: datetime
    _utc = field_validator("collected_at")(utc)
    discovery: RetainedCompetitiveProfile | None
    decisions: tuple[CandidateDecision, ...] = Field(max_length=20)
    profiles: tuple[RetainedCompetitiveProfile, ...] = Field(max_length=5)
    histories: tuple[SubjectHistory, ...] = Field(max_length=6)
    collection_limitations: tuple[Text, ...] = Field(default=(), max_length=12)
    # Only C-aware collection carries these exact profile-bound identities.
    # Omission preserves historical v2 bytes rather than adding an empty field.
    news_identities: tuple[RetainedNewsIdentity, ...] | None = Field(
        default=None, max_length=6, exclude_if=lambda value: value is None
    )

    # V6 stores language coverage; V4/V5 belong to combined C evidence. Join
    # by hash to the existing identity rather than retaining a third profile copy.
    language_profiles: tuple[CompetitionLanguageProfile, ...] | None = Field(
        default=None, max_length=6, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_collection_graph(self) -> Self:
        if self.collected_at < self.base.scope.as_of:
            raise ValueError("New collection cannot precede its original cutoff.")
        if self.discovery is None:
            if self.decisions or self.profiles:
                raise ValueError("Candidate selection requires its discovery source.")
        else:
            content = self.discovery.content
            if self.base.scope.subjects[0].identity != (
                f"IGDB:{content.profile.source_game_id}"
            ):
                raise ValueError("Discovery does not identify the target original.")
            candidates = {row.igdb_id for row in content.candidates}
            decisions = {row.igdb_id: row for row in self.decisions}
            if len(decisions) != len(self.decisions) or set(decisions) != candidates:
                raise ValueError(
                    "Every visible candidate needs its selection decision."
                )
            selected = {row.igdb_id for row in self.decisions if row.role is not None}
            profile_ids = [row.content.profile.source_game_id for row in self.profiles]
            if (
                len(set(profile_ids)) != len(profile_ids)
                or not selected <= set(profile_ids)
                or not set(profile_ids) <= candidates
            ):
                raise ValueError("Each selected candidate needs its exact-ID profile.")
        if (
            self.schema_version
            in {"strategy_evidence_v3", "strategy_evidence_v6", "strategy_evidence_v7"}
        ) != (self.news_identities is not None):
            raise ValueError("News identity custody requires its exact bundle version.")
        if self.news_identities is not None:
            identities = {row.content.igdb_id: row for row in self.news_identities}
            profiles = {
                row.content.profile.source_game_id: row for row in self.all_profiles
            }
            if (
                len(identities) != len(self.news_identities)
                or set(identities) != set(profiles)
                or any(
                    identities[number].profile != source
                    for number, source in profiles.items()
                )
            ):
                raise ValueError(
                    "News identities must match every retained exact profile."
                )
        if (
            self.schema_version in {"strategy_evidence_v6", "strategy_evidence_v7"}
        ) != (self.language_profiles is not None):
            raise ValueError("Language custody requires its exact bundle version.")
        if self.language_profiles is not None:
            identities = {
                row.content.igdb_id: row for row in (self.news_identities or ())
            }
            numbers = [row.request.igdb_id for row in self.language_profiles]
            if len(set(numbers)) != len(numbers) or set(numbers) != set(identities):
                raise ValueError("Language coverage must match every saved identity.")
            for language in self.language_profiles:
                if language.request.includes_play_structure != (
                    self.schema_version == "strategy_evidence_v7"
                ):
                    raise ValueError("Profile query differs from its bundle version.")
                language.bind(identities[language.request.igdb_id])
        # This also checks total subjects and duplicate identities.
        scope = self.scope
        subjects = {row.subject_id: row for row in scope.subjects}
        for profile in self.all_profiles:
            profile.require_retained(scope.as_of)
            if profile.use.synthetic != self.synthetic:
                raise ValueError("Synthetic and real profile evidence cannot mix.")
        if len({row.subject_id for row in self.histories}) != len(self.histories):
            raise ValueError("Duplicate subject history.")
        for row in self.histories:
            subject = subjects.get(row.subject_id)
            source = row.snapshot
            binding = source.request.binding
            identity = (
                f"IGDB:{binding.igdb_id}"
                if isinstance(binding, ItadBinding)
                else f"Steam:{binding.steam_app_id}"
                if binding.native_identity == "steam"
                else f"ITAD:{binding.itad_id}"
            )
            if (
                subject is None
                or subject.identity != identity
                or source.use.synthetic != self.synthetic
                or source.retrieved_at > scope.as_of
                or (
                    source.use.retention_until is not None
                    and scope.as_of >= source.use.retention_until
                )
                or source.request.window_end > scope.as_of
                or source.request.window_end - source.request.window_start
                > timedelta(days=scope.history_days)
                or (source.request.platform, source.request.country)
                != (scope.platform, scope.region)
            ):
                raise ValueError("History subject, scope or custody mismatch.")
        evidence = self.evidence
        if (
            len(evidence) > 192
            or len({row.evidence_id for row in evidence}) != len(evidence)
            or any(row.retrieved_at > scope.as_of for row in evidence)
            or len(self.model_dump_json().encode()) > 1_048_576
        ):
            raise ValueError(
                "Competitive bundle exceeds its evidence or byte boundary."
            )
        return self

    @property
    def all_profiles(self) -> tuple[RetainedCompetitiveProfile, ...]:
        return (() if self.discovery is None else (self.discovery,)) + self.profiles

    @property
    def scope(self) -> CompetitionScope:
        subjects: list[StrategySubject | CollectedSubject] = list(
            self.base.scope.subjects
        )
        if self.discovery is not None:
            candidates = {row.igdb_id: row for row in self.discovery.content.candidates}
            decisions = {row.igdb_id: row for row in self.decisions}
            for source in self.profiles:
                profile = source.content.profile
                decision = decisions[profile.source_game_id]
                if decision.role is None:
                    continue  # Retain assessed exclusions without adding subjects.
                subjects.append(
                    CollectedSubject(
                        subject_id=f"igdb-{profile.source_game_id}",
                        title=profile.canonical_title,
                        role=decision.role,
                        identity=f"IGDB:{profile.source_game_id}",
                        selection_reason=decision.reason,
                        discovery_sha256=self.discovery.content_sha256,
                        discovery_locator=candidates[profile.source_game_id].locator,
                    )
                )
        return CompetitionScope(
            purpose=self.base.scope.purpose,
            platform=self.base.scope.platform,
            region=self.base.scope.region,
            as_of=self.collected_at,
            recent_days=self.base.scope.recent_days,
            history_days=self.base.scope.history_days,
            subjects=tuple(subjects),
        )

    @property
    def synthetic(self) -> bool:
        return self.base.synthetic

    @property
    def metrics(self) -> tuple[StrategyMetric, ...]:
        return self.base.metrics

    @property
    def limitations(self) -> tuple[str, ...]:
        retained = tuple(
            row
            for row in self.base.limitations
            if row
            != "A reuses selected saved evidence; no fresh collection was requested."
        )
        return (
            *retained,
            *self.collection_limitations,
            "Provider similarity is candidate discovery, not proof of competition.",
            "Selected profiles are independently collected; "
            "no comparator report or model rerun.",
            "Price change logs do not prove continuous availability "
            "or an average price.",
            *(LANGUAGE_LIMITATIONS if self.language_profiles is not None else ()),
            *(
                PLAY_LIMITATIONS
                if self.schema_version == "strategy_evidence_v7"
                else ()
            ),
        )

    def language_materials(self) -> tuple[LanguageSemanticMaterial, ...]:
        identities = {row.sha256: row for row in (self.news_identities or ())}
        subjects = {row.identity: row.subject_id for row in self.scope.subjects}
        return tuple(
            language_semantics(
                source.bind(identities[source.identity_sha256]),
                subjects[f"IGDB:{source.request.igdb_id}"],
                now=self.collected_at,
            )
            for source in (self.language_profiles or ())
            if f"IGDB:{source.request.igdb_id}" in subjects
        )

    def play_materials(self) -> tuple[PlaySemanticMaterial, ...]:
        identities = {row.sha256: row for row in (self.news_identities or ())}
        subjects = {row.identity: row.subject_id for row in self.scope.subjects}
        return tuple(
            play_semantics(
                source.bind(identities[source.identity_sha256]),
                subjects[f"IGDB:{source.request.igdb_id}"],
                now=self.collected_at,
            )
            for source in (self.language_profiles or ())
            if source.multiplayer is not None
            and f"IGDB:{source.request.igdb_id}" in subjects
        )

    @property
    def evidence(self) -> tuple[StrategyEvidence, ...]:
        rows = list(self.base.evidence)
        subjects = {row.identity: row.subject_id for row in self.scope.subjects}
        for source in self.all_profiles:
            subject_id = subjects.get(f"IGDB:{source.content.profile.source_game_id}")
            if subject_id is not None:
                rows.extend(profile_evidence(source, subject_id))
        rows.extend(history_evidence(row) for row in self.histories)
        rows.extend(
            item for material in self.language_materials() for item in material.evidence
        )
        rows.extend(
            item for material in self.play_materials() for item in material.evidence
        )
        return tuple(rows)

    def require_retained(self, now: datetime) -> None:
        utc(now)
        for source in self.all_profiles:
            source.require_retained(now)
        if any(
            row.snapshot.retrieved_at > now
            or (
                row.snapshot.use.retention_until is not None
                and now >= row.snapshot.use.retention_until
            )
            for row in self.histories
        ):
            raise ValueError("Competitive history retention is unavailable.")

    def scope_for(self, channel: Literal["model", "reader"]) -> CompetitionScope:
        scope = self.scope.model_dump(mode="json")

        def permitted(source: RetainedCompetitiveProfile) -> bool:
            return (
                source.use.model_text
                if channel == "model"
                else source.use.display and source.use.export
            )

        permissions = {
            f"IGDB:{row.content.profile.source_game_id}": permitted(row)
            for row in self.all_profiles
        }
        for subject in scope["subjects"]:
            if subject.get("origin") == "direct_source_collection":
                if not permissions[subject["identity"]]:
                    subject["title"] = subject["identity"]
                if self.discovery is not None and not permitted(self.discovery):
                    subject["selection_reason"] = "Discovery text is not permitted."
                elif not permissions[subject["identity"]]:
                    subject["selection_reason"] = "Profile text is not permitted."
        return CompetitionScope.model_validate_json(json.dumps(scope))

    def model_input(self) -> dict[str, object]:
        eligible = tuple(row for row in self.evidence if row.model_allowed)
        allowed = {row.evidence_id for row in eligible}
        visible: dict[str, object] = {
            "scope": self.scope_for("model").model_dump(mode="json"),
            "evidence": [row.model_dump(mode="json") for row in eligible],
            "metrics": [
                row.model_dump(mode="json")
                for row in self.metrics
                if row.evidence_id in allowed
            ],
            "conflicts": [
                row.model_dump(mode="json")
                for row in price_disagreements(self, "model")
            ],
            "limitations": tuple(self.limitations),
        }
        if self.language_profiles is not None:
            visible["language_coverage"] = [
                item.status("model") for item in self.language_materials()
            ]
        if self.schema_version == "strategy_evidence_v7":
            visible["play_coverage"] = [
                item.status("model") for item in self.play_materials()
            ]
        return visible

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))


def profile_evidence(
    source: RetainedCompetitiveProfile, subject_id: str
) -> tuple[StrategyEvidence, ...]:
    rows = []
    profile = source.content.profile
    for field, value in profile.model_dump(mode="json").items():
        if field in {"schema_version", "source_game_id", "canonical_url"}:
            continue
        if value is None or value == []:
            continue
        statement = (
            value
            if isinstance(value, str)
            else json.dumps(
                value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
        )
        rows.append(
            StrategyEvidence(
                evidence_id=f"e-profile-{subject_id}-{field}",
                subject_id=subject_id,
                source_id=f"s-profile-{subject_id}",
                source_url=profile.canonical_url,
                attribution="IGDB",
                original_fact_id="profile-" + field,
                locator="/profile/" + field,
                section="product_positioning"
                if field == "summary"
                else "core_experience_and_differentiation",
                statement=statement,
                observed_at=source.content.retrieved_at,
                retrieved_at=source.content.retrieved_at,
                time_basis="retrieved_snapshot",
                original_sha256=source.content_sha256,
                content_sha256=hashlib.sha256(statement.encode()).hexdigest(),
                nature="source_fact",
                reading_extent="retained_fact",
                model_allowed=source.use.model_text,
                web_allowed=source.use.display,
                pdf_allowed=source.use.export,
            )
        )
    return tuple(rows)


def history_evidence(row: SubjectHistory) -> StrategyEvidence:
    source = row.snapshot
    values = [
        (index, event)
        for index, event in enumerate(source.events)
        if source.request.window_start <= event.timestamp <= source.request.window_end
    ]
    known = [(i, event) for i, event in values if event.deal is not None]
    # A small deterministic summary is sufficient for synthesis; all original
    # event rows remain in the snapshot and in the accessible chart data.
    amounts = [event.deal.price.amount for _, event in known if event.deal is not None]
    summary = {
        "method": "observed-change-extrema-v1",
        "window_start": source.request.window_start.isoformat(),
        "window_end": source.request.window_end.isoformat(),
        "currency": source.request.currency,
        "shop": source.request.shop,
        "country": source.request.country,
        "platform": source.request.platform,
        "observation_count": len(values),
        "missing_count": len(values) - len(known),
        "minimum": str(min(amounts)) if amounts else None,
        "maximum": str(max(amounts)) if amounts else None,
        "extrema_locators": [
            f"/events/{i}"
            for i, event in known
            if event.deal is not None
            and event.deal.price.amount in (min(amounts), max(amounts))
        ][:12],
        "locator_limit": 12,
        "coverage": source.coverage,
    }
    statement = json.dumps(
        summary, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return StrategyEvidence(
        evidence_id=row.evidence_id,
        subject_id=row.subject_id,
        source_id="s-history-" + row.subject_id,
        source_url="https://api.isthereanydeal.com/games/history/v2",
        attribution="IsThereAnyDeal / Steam",
        original_fact_id="history-summary",
        locator="/events",
        section="pricing_and_promotions",
        statement=statement,
        observed_at=source.retrieved_at,
        retrieved_at=source.retrieved_at,
        time_basis="retrieved_snapshot",
        original_sha256=source.sha256,
        content_sha256=hashlib.sha256(statement.encode()).hexdigest(),
        nature="source_fact",
        reading_extent="retained_fact",
        model_allowed=source.use.model_metrics,
        web_allowed=source.use.display,
        pdf_allowed=source.use.export,
    )

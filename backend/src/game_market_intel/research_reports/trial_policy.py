"""A-only trial time and identity policy, independent of activation and IO."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import AnyHttpUrl, Field, field_validator, model_validator

from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.research_reports.critic_cross_id import wikidata_critic_cross_id
from game_market_intel.research_reports.edition_base import BASE_STREAMS, EditionBase
from game_market_intel.research_reports.edition_bindings import source_ids
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    BindingExclusion,
    JointBinding,
    JointScope,
    JointStop,
    SourceUseVersion,
    Stream,
    utc,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
)
from game_market_intel.research_reports.product_bundle import SingleGameBundleProof
from game_market_intel.research_reports.selected_game_scope import private_game_type
from game_market_intel.research_reports.steam_cross_id import wikidata_steam_cross_id
from game_market_intel.research_reports.steam_edition import (
    SteamEdition,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.source_title_aliases import retained_title_aliases

TRIAL_VERSION: Literal["a-only-research-trial-v1"] = "a-only-research-trial-v1"
TRIAL_DURATION = timedelta(hours=24)
TRIAL_RETENTION = timedelta(days=7)


class ResearchTrialConfiguration(Closed):
    """An explicit selector. Loading it neither starts nor renews the trial."""

    version: Literal["a-only-research-trial-v1", "private-research-v2"] = TRIAL_VERSION
    trial_id: UUID
    owner_user_id: UUID
    spend_policy: Literal["unlimited_total"] = "unlimited_total"

    @field_validator("trial_id", "owner_user_id")
    @classmethod
    def nonzero_identity(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Trial identity is unavailable.")
        return value


class ResearchTrialWindow(ResearchTrialConfiguration):
    """The immutable activation receipt read from the database, never a clock reset."""

    starts_at: datetime
    ends_at: datetime
    retention_until: datetime | None
    closed: bool = False

    @property
    def private_access(self) -> bool:
        return self.version == "private-research-v2"

    @field_validator("starts_at", "ends_at")
    @classmethod
    def canonical_utc(cls, value: datetime) -> datetime:
        return utc(value).astimezone(UTC)

    @field_validator("retention_until")
    @classmethod
    def retention_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value).astimezone(UTC) if value is not None else None

    @model_validator(mode="after")
    def exact_window(self) -> Self:
        # Private access has no user cutoff. Each returned execution receipt is
        # still finite; canonical report projections use explicit manual deletion.
        expected = None if self.private_access else self.ends_at + TRIAL_RETENTION
        if (
            self.ends_at != self.starts_at + TRIAL_DURATION
            or self.retention_until != expected
        ):
            raise ValueError("Trial deadlines differ from the approved policy.")
        return self

    def require_configuration(self, configuration: ResearchTrialConfiguration) -> None:
        if (
            self.version != configuration.version
            or self.trial_id != configuration.trial_id
            or not self.private_access
            and self.owner_user_id != configuration.owner_user_id
        ):
            raise JointStop("identity_admission")

    def require_active(self, owner: UUID, now: datetime) -> None:
        utc(now)
        if (
            owner != self.owner_user_id
            or self.closed
            or not self.starts_at <= now < self.ends_at
        ):
            raise JointStop("deadline")


class TrialSelectionUnsupported(JointStop):
    """A supported identity lookup can still describe an unsupported report scope."""

    def __init__(self, check: Literal["game_type", "edition_context"]) -> None:
        self.check = check
        super().__init__("identity_conflict")


class TrialSelection(Closed):
    """A preparation request; the server must independently resolve its exact ID."""

    igdb_id: int = Field(strict=True, gt=0, le=9_007_199_254_740_991)
    selected_title: str = Field(min_length=1, max_length=180)
    language: Literal["en", "zh-CN", "zh-TW"]
    wikidata_qid: str | None = Field(default=None, pattern=r"^Q[1-9][0-9]*$")
    exclude_ambiguous_wikidata: bool = Field(
        default=False, strict=True, exclude_if=lambda value: not value
    )

    def require_selection_scope(self, window: ResearchTrialWindow) -> None:
        if self.exclude_ambiguous_wikidata and (
            not window.private_access or self.wikidata_qid is not None
        ):
            raise JointStop("identity_admission")


def trial_scope(
    selection: TrialSelection,
    candidate: IdentityCandidate,
    *,
    revision: int,
    window: ResearchTrialWindow,
    now: datetime,
    use_versions: tuple[SourceUseVersion, ...],
    additional_bindings: tuple[JointBinding, ...] = (),
    binding_exclusions: tuple[BindingExclusion, ...] = (),
    bundle_proof: SingleGameBundleProof | None = None,
    steam_edition: SteamEdition | None = None,
    edition_base: EditionBase | None = None,
    base_candidate: IdentityCandidate | None = None,
) -> JointScope:
    """Project verified IDs only; similar names and client-supplied IDs grant nothing.

    Candidate comes from a fresh, server-owned exact-ID IGDB read. Optional price
    and critic bindings come from their existing strict official cross-ID readers.
    Their absence stays visible in requested-versus-bound source coverage.
    """
    window.require_active(window.owner_user_id, now)
    selection.require_selection_scope(window)
    context = candidate.version_or_parent_context
    url = candidate.identity_provenance.entity_url
    if (
        candidate.source_game_id != selection.igdb_id
        or candidate.identity_provenance.source_game_id != selection.igdb_id
        or candidate.canonical_title != selection.selected_title
        or url is None
    ):
        raise JointStop("identity_conflict")
    game_type = private_game_type(candidate)
    if bundle_proof is not None:
        steam_ids = {
            i.uid for i in candidate.external_ids if i.source.casefold() == "steam"
        }
        if (
            not window.private_access
            or candidate.entity_class != "bundle"
            or bundle_proof.bundle_id != selection.igdb_id
            or steam_ids != {str(bundle_proof.steam_id)}
        ):
            raise TrialSelectionUnsupported("game_type")
        game_type = "single_game_bundle"
    if edition_base is not None and edition_base.bundle_members:
        if (
            not window.private_access
            or bundle_proof is not None
            or not edition_base.matches_selected(candidate)
        ):
            raise TrialSelectionUnsupported("game_type")
        game_type = "version"
    if game_type is None or (
        not window.private_access and game_type not in {"base_game", "unknown"}
    ):
        raise TrialSelectionUnsupported("game_type")
    edition_context = (
        context.version_title is not None or context.version_parent is not None
    )
    if (edition_context and not window.private_access) or (
        context.parent_game is not None and game_type in {"base_game", "unknown"}
    ):
        raise TrialSelectionUnsupported("edition_context")
    if edition_base is not None and (
        not window.private_access
        or game_type != "version"
        or not edition_base.matches_selected(candidate)
        or steam_edition is not None
    ):
        raise JointStop("identity_conflict")
    exclusions = {e.stream: e for e in binding_exclusions}
    if exclusions and not window.private_access:
        raise JointStop("identity_admission")
    external: dict[str, set[str]] = {}
    for item in candidate.external_ids:
        external.setdefault(item.source.casefold(), set()).add(item.uid)
    bindings = [
        JointBinding(
            stream="igdb",
            provider_id=str(selection.igdb_id),
            method="canonical_igdb",
            evidence_references=bundle_proof.references
            if bundle_proof is not None
            else (f"igdb:{selection.igdb_id}",),
            game_type=game_type,
            edition="selected_edition"
            if edition_context or game_type in {"version", "single_game_bundle"}
            else "base_game",
            platform="provider_native",
            region="provider_native",
        )
    ]
    for source, streams in (
        ("steam", ("steam_store", "steam_reviews")),
        ("wikidata", ("wikidata",)),
    ):
        if source == "wikidata" and selection.exclude_ambiguous_wikidata:
            # The selected IGDB identity stands on its own. Neither it nor its
            # parent may silently reintroduce the disputed discovery edge.
            exclusions["wikidata"] = BindingExclusion(
                stream="wikidata", reason="binding_unverified"
            )
            continue
        ids, inherited = source_ids(candidate, base_candidate, edition_base, source)
        subject_id = (
            edition_base.igdb_id if inherited and edition_base else selection.igdb_id
        )
        if len(ids) > 1:
            if not window.private_access:
                raise JointStop("identity_conflict")
            for stream in streams:
                exclusion = BindingExclusion.model_validate(
                    {"stream": stream, "reason": "identity_conflict"}
                )
                exclusions[exclusion.stream] = exclusion
            continue
        if ids:
            identity = next(iter(ids))
            subject = base_candidate if inherited and base_candidate else candidate
            aliases = retained_title_aliases(
                (*subject.alternative_titles, *subject.localized_titles)
            )
            for stream in streams:
                bindings.append(
                    JointBinding.model_validate(
                        {
                            "stream": stream,
                            "provider_id": identity,
                            "selected_title": edition_base.title
                            if inherited and edition_base
                            else None,
                            "verified_title_aliases": aliases
                            if stream == "steam_store"
                            else (),
                            "method": "official_cross_id",
                            "evidence_references": (
                                edition_base.evidence_references
                                if inherited and edition_base
                                else ()
                            )
                            + (f"igdb:{subject_id}/{source}:{identity}",),
                            "game_type": "unknown",
                            "platform": "provider_native",
                            "region": "US" if source == "steam" else "provider_native",
                        }
                    )
                )
    if steam_edition is not None:
        if (
            not window.private_access
            or external.get("steam")
            or steam_edition.proof.base_id != selection.igdb_id
            or any(s in exclusions for s in ("steam_store", "steam_reviews"))
        ):
            raise JointStop("identity_conflict")
        bindings.extend(
            JointBinding.model_validate(
                {
                    "stream": stream,
                    "provider_id": str(steam_edition.steam_app_id),
                    "method": "official_cross_id",
                    "evidence_references": steam_edition.evidence_references,
                    "game_type": "unknown",
                    "platform": "Windows",
                    "region": "US",
                }
            )
            for stream in ("steam_store", "steam_reviews")
        )
    present = {binding.stream for binding in bindings}
    for binding in additional_bindings:
        binding_base = (
            edition_base
            if edition_base is not None
            and set(edition_base.evidence_references).issubset(
                binding.evidence_references
            )
            else None
        )
        if (
            binding.stream
            not in {"itad", "opencritic", "wikidata", "steam_store", "steam_reviews"}
            or (
                binding.stream in {"steam_store", "steam_reviews"}
                and (
                    not window.private_access
                    or steam_edition is not None
                    or binding.stream in exclusions
                    or not wikidata_steam_cross_id(
                        (*bindings, *additional_bindings),
                        str(
                            binding_base.igdb_id if binding_base else selection.igdb_id
                        ),
                        base=binding_base,
                    )
                )
            )
            or binding.stream in present
            or (binding.stream == "wikidata" and selection.exclude_ambiguous_wikidata)
            or binding.method != "official_cross_id"
            or (binding.stream == "wikidata" and not window.private_access)
            or (binding.stream == "itad" and "steam_store" not in present)
            or (
                binding.stream == "opencritic"
                and ("steam_store" not in present or steam_edition is not None)
                and not (
                    window.private_access
                    and wikidata_critic_cross_id(
                        (*bindings, binding),
                        str(
                            binding_base.igdb_id if binding_base else selection.igdb_id
                        ),
                        base=binding_base,
                    )
                )
            )
        ):
            raise JointStop("identity_conflict")
        present.add(binding.stream)
        bindings.append(binding)
    if edition_base is not None:
        edition_base = EditionBase.model_validate(
            {
                **edition_base.model_dump(),
                "inherited_streams": tuple(
                    stream
                    for stream in BASE_STREAMS
                    if any(
                        b.stream == stream
                        and set(edition_base.evidence_references).issubset(
                            b.evidence_references
                        )
                        for b in bindings
                    )
                ),
            }
        )
    versions: dict[Stream, SourceUseVersion] = {}
    for version in use_versions:
        if (
            version.stream in versions
            or version.retention_until != window.retention_until
        ):
            raise JointStop("use_policy")
        versions[version.stream] = version
    original = ResearchObjectInput(
        title=selection.selected_title,
        canonical_source="IGDB",
        canonical_source_id=str(selection.igdb_id),
        canonical_url=AnyHttpUrl(url),
        revision=revision,
    )
    return JointScope(
        research_object=ResearchObject(
            **original.model_dump(),
            research_object_id=create_research_object_id(original),
        ),
        requested_streams=STREAMS,
        bindings=tuple(
            binding
            for stream in STREAMS
            for binding in bindings
            if binding.stream == stream
        ),
        use_versions=tuple(
            versions[stream] for stream in STREAMS if stream in versions
        ),
        binding_exclusions=tuple(exclusions[s] for s in STREAMS if s in exclusions),
        steam_edition=steam_edition,
        edition_base=edition_base,
        locale=selection.language,
        review_strata="english_schinese_positive_negative_first20_keep4_web_api_v1",
    )

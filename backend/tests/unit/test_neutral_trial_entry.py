"""Private neutral preparation uses actual parsers, IDs and durable permits."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.api import bff_neutral_identity as neutral
from game_market_intel.api.bff_available_report import available_report_target
from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.api.bff_http_common import RejectedRequest
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
    JointMissing,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import (
    NeutralTrialSelection,
    SelectedNeutralResearchRequest,
    selection_matches_scope,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialConfiguration,
    ResearchTrialWindow,
)
from game_market_intel.services.joint_game_evidence import JointCollectorResources
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
)
from game_market_intel.storage.postgresql.research_trial import (
    ResearchTrialAdmission,
    TrialPermissions,
)
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_joint_neutral_identity import neutral_scope
    from test_private_research_identity import Wiki
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_joint_neutral_identity import neutral_scope
    from tests.unit.test_private_research_identity import Wiki
    from tests.unit.test_research_trial_transport import Admission


def selection(
    source: Literal["Wikidata", "Steam"] = "Wikidata",
) -> NeutralTrialSelection:
    return NeutralTrialSelection(
        canonical_source=source,
        canonical_source_id="Q42" if source == "Wikidata" else "123456",
        selected_title="Clockwork Orchard",
        language="zh-TW",
    )


class PreparedAdmission(Admission):
    def __init__(self) -> None:
        super().__init__()
        self.scopes: list[JointScope] = []
        self.allowed: tuple[str, ...] = ("IGDB", "Wikidata", "Steam")
        self.closed = False
        self.provider = "all"

    def window(self, owner: UUID) -> ResearchTrialWindow:
        assert owner == fixtures.OWNER
        return ResearchTrialWindow.model_validate(
            {
                **fixtures.window().model_dump(),
                "version": "private-research-v2",
                "retention_until": None,
                "closed": self.closed,
            }
        )

    def permissions(self, owner: UUID) -> TrialPermissions:
        return TrialPermissions.model_validate(
            {
                "outcome": "available",
                "retention_until": None,
                "providers": ("igdb", "wikidata", "steam", "opencritic", "itad")
                if self.provider == "all"
                else ("igdb",),
                "canonical_sources": self.allowed,
                "use_versions": tuple(
                    TrialSourceUse(
                        stream=stream,
                        version="synthetic-neutral",
                        storage=True,
                        model_text=True,
                        model_metrics=True,
                        display=True,
                        export=True,
                    )
                    for stream in STREAMS
                ),
            }
        )

    def revision(self, owner: UUID) -> int:
        return 7

    def prepare(self, owner: UUID, scope: JointScope) -> None:
        self.scopes.append(scope)

    def manifest_selection(
        self, owner: UUID, selected: SelectedNeutralResearchRequest
    ) -> JointIdentityManifest:
        assert selection_matches_scope(selected, self.scopes[-1])
        return JointIdentityManifest(
            manifest_id=UUID(int=77),
            scope=self.scopes[-1],
            verified_at=fixtures.NOW,
            expires_at=fixtures.NOW + timedelta(hours=24),
        )


def runtime(
    admission: PreparedAdmission,
    kind: str = "name_only",
    *,
    cross_failure: bool = False,
    auxiliary_timeout: bool = False,
    steam_conflict: bool = False,
    steam_age_gate: bool = False,
) -> BffTrialResearch:
    wiki = Wiki(kind)

    async def resolve(request: Any) -> Any:
        assert request.igdb_id == 1950
        if cross_failure:
            raise SessionAuthorizationRequired()
        if auxiliary_timeout:
            raise JointMissing("timeout")
        return SimpleNamespace(
            data=SimpleNamespace(
                candidates=(
                    fixtures.candidate(
                        external=(("Steam", "999" if steam_conflict else "123"),)
                    ),
                )
            )
        )

    @asynccontextmanager
    async def identity(
        owner: UUID,
    ) -> AsyncIterator[tuple[Any, TrialIdentityTransport]]:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission),
            owner,
            wiki,
            isolate_provider_failures=True,
        )
        await transport.begin()
        try:
            yield SimpleNamespace(resolve=resolve), transport
        finally:
            await transport.close()

    def store_wire(request: httpx.Request) -> httpx.Response:
        assert "cookie" not in request.headers
        assert request.url.path == "/app/123456/"
        return httpx.Response(
            302,
            headers={
                "location": "https://store.steampowered.com/agecheck/app/123456/",
                "content-encoding": "gzip",
            },
            content=b"",
        )

    resources = JointCollectorResources(
        configured_streams=STREAMS,
        synthetic=True,
        transport_factory=(lambda stream: httpx.MockTransport(store_wire))
        if steam_age_gate
        else JointFixtures().transport,
    )
    return cast(
        BffTrialResearch,
        SimpleNamespace(
            require_owner=lambda owner: None,
            configuration=ResearchTrialConfiguration(
                version="private-research-v2",
                trial_id=fixtures.TRIAL,
                owner_user_id=fixtures.OWNER,
            ),
            admission=admission,
            identity=identity,
            source_gate=SourceAcquisitionGate(),
            wikidata_identity=wiki,
            resources=resources,
            clock=lambda: fixtures.NOW,
            observation=None,
        ),
    )


def test_wikidata_only_prepares_real_game_without_fabricating_igdb() -> None:
    admission = PreparedAdmission()
    result = asyncio.run(
        neutral.prepare_neutral(runtime(admission), fixtures.OWNER, selection())
    )
    assert result.bound_streams == ("wikidata",)
    assert result.report_generated is False
    assert isinstance(result.selection, SelectedNeutralResearchRequest)
    assert result.selection.canonical_source == "Wikidata"
    assert result.selection.canonical_source_id == "Q42"
    assert result.fresh_source_requests == 1
    scope = admission.scopes[0]
    assert scope.review_strata == (
        "english_schinese_positive_negative_first20_keep4_web_api_v1"
    )
    assert scope.canonical_stream == "wikidata"
    assert scope.locale == "zh-TW"
    assert scope.research_object.revision == 7
    assert all(u.retention_until is None for u in scope.use_versions)
    assert [call[0] for call in admission.calls] == [
        "begin",
        "permit",
        "observe",
        "close",
    ]
    assert admission.calls[1][1]["key"] == "wikidata:match_enrichment"


@pytest.mark.parametrize("kind", ["non_game", "missing"])
def test_non_game_or_missing_exact_entity_never_prepares(kind: str) -> None:
    admission = PreparedAdmission()
    with pytest.raises((JointStop, ValueError)):
        asyncio.run(
            neutral.prepare_neutral(
                runtime(admission, kind), fixtures.OWNER, selection()
            )
        )
    assert admission.scopes == []


def test_similar_unverified_title_cannot_prepare_wikidata_game() -> None:
    admission = PreparedAdmission()
    forged = selection().model_copy(update={"selected_title": "Clockwork Orchard II"})
    with pytest.raises(JointStop, match="identity_conflict"):
        asyncio.run(neutral.prepare_neutral(runtime(admission), fixtures.OWNER, forged))
    assert admission.scopes == []


@pytest.mark.parametrize("block", ["old_database", "closed", "source_permission"])
def test_admission_refuses_before_any_source_request(block: str) -> None:
    admission = PreparedAdmission()
    if block == "old_database":
        admission.allowed = ("IGDB",)
    elif block == "closed":
        admission.closed = True
    else:
        admission.provider = "igdb"
    with pytest.raises(JointStop):
        asyncio.run(
            neutral.prepare_neutral(runtime(admission), fixtures.OWNER, selection())
        )
    assert admission.calls == []
    assert admission.scopes == []


def test_conflicting_steam_cross_ids_are_excluded_without_losing_wikidata() -> None:
    admission = PreparedAdmission()
    result = asyncio.run(
        neutral.prepare_neutral(
            runtime(admission, "both_conflict", steam_conflict=True),
            fixtures.OWNER,
            selection(),
        )
    )
    assert result.bound_streams == ("igdb", "wikidata")
    assert [(e.stream, e.reason) for e in result.binding_exclusions] == [
        ("steam_store", "identity_conflict"),
        ("steam_reviews", "identity_conflict"),
    ]
    assert result.steam_candidate is None


def test_security_stop_on_auxiliary_lookup_still_stops_preparation() -> None:
    admission = PreparedAdmission()
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(
            neutral.prepare_neutral(
                runtime(admission, "igdb", cross_failure=True),
                fixtures.OWNER,
                selection(),
            )
        )
    assert admission.scopes == []


def test_auxiliary_timeout_preserves_verified_wikidata() -> None:
    admission = PreparedAdmission()
    result = asyncio.run(
        neutral.prepare_neutral(
            runtime(admission, "igdb", auxiliary_timeout=True),
            fixtures.OWNER,
            selection(),
        )
    )
    assert result.bound_streams == ("wikidata",)
    assert [(e.stream, e.reason) for e in result.binding_exclusions] == [
        ("igdb", "timeout")
    ]
    assert len(admission.scopes) == 1


def test_steam_only_verifies_exact_page_and_keeps_real_app_id() -> None:
    admission = PreparedAdmission()
    result = asyncio.run(
        neutral.prepare_neutral(runtime(admission), fixtures.OWNER, selection("Steam"))
    )
    assert result.bound_streams == ("steam_store", "steam_reviews")
    assert admission.scopes[0].canonical_binding.method == "canonical_steam"
    assert admission.scopes[0].review_strata == (
        "english_schinese_positive_negative_first20_keep4_web_api_v1"
    )
    assert result.fresh_source_requests == 1
    assert result.steam_candidate is not None
    assert result.steam_candidate.source_url.endswith("/app/123456/")
    assert admission.calls[1][1]["key"] == "steam:store"
    assert admission.calls[1][1]["maximum_bytes"] == 1_048_576


def test_steam_age_gate_is_not_followed_or_silently_admitted() -> None:
    admission = PreparedAdmission()
    with pytest.raises(SteamStoreProductPageError) as caught:
        asyncio.run(
            neutral.prepare_neutral(
                runtime(admission, steam_age_gate=True),
                fixtures.OWNER,
                selection("Steam"),
            )
        )
    assert caught.value.category == "source_age_gate_required"
    assert admission.scopes == []
    assert [c[0] for c in admission.calls] == ["begin", "permit", "observe", "close"]
    assert admission.calls[2][1]["maximum_bytes"] == 0


@pytest.mark.parametrize(
    "source,identity",
    [("Wikidata", "42"), ("Wikidata", "Q0"), ("Steam", "012"), ("Steam", "4294967296")],
)
def test_neutral_ids_are_native_bounded_and_never_coerced(
    source: str, identity: str
) -> None:
    with pytest.raises(ValidationError):
        NeutralTrialSelection.model_validate(
            {
                **selection().model_dump(),
                "canonical_source": source,
                "canonical_source_id": identity,
            }
        )


def test_http_neutral_shape_is_explicit_and_old_igdb_shape_survives() -> None:
    raw = selection().model_dump()
    prepared = validate_json_body(json.dumps(raw).encode(), "prepare_trial")
    assert type(prepared) is NeutralTrialSelection
    raw.pop("language")
    raw["research_object_revision"] = 1
    body = json.dumps(raw).encode()
    assert type(validate_json_body(body, "joint_game_evidence")) is (
        SelectedNeutralResearchRequest
    )
    available = validate_json_body(json.dumps({"selection": raw}).encode(), "available")
    assert available_report_target(available, None)[0] == "joint_game_evidence"
    for operation in ("igdb", "wikidata", "igdb_itad_price_snapshot"):
        with pytest.raises(RejectedRequest):
            validate_json_body(body, cast(Any, operation))
    raw["igdb_id"] = 42
    with pytest.raises(RejectedRequest):
        validate_json_body(json.dumps(raw).encode(), "joint_game_evidence")
    old = {
        "igdb_id": 1950,
        "selected_title": "Clockwork Orchard",
        "research_object_revision": 1,
    }
    assert (
        validate_json_body(json.dumps(old).encode(), "joint_game_evidence").model_dump()
        == old
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("canonical_source", "Steam"),
        ("canonical_source_id", "Q43"),
        ("selected_title", "Other Game"),
        ("research_object_revision", 2),
    ],
)
def test_manifest_selection_binding_rejects_changes(field: str, value: object) -> None:
    selected = SelectedNeutralResearchRequest(
        canonical_source="Wikidata",
        canonical_source_id="Q42",
        selected_title="Clockwork Orchard",
        research_object_revision=1,
    )
    scope = neutral_scope("Wikidata")
    assert selection_matches_scope(selected, scope)
    assert not selection_matches_scope(
        selected.model_copy(update={field: value}), scope
    )

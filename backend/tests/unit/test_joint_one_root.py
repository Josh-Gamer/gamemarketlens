"""Approved one-root compatibility over real collectors; all observations synthetic."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import SecretStr, ValidationError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_configuration import (
    ONE_ROOT_CRITIC_GRANT,
    ONE_ROOT_MANIFEST,
    ONE_ROOT_OPERATION,
    JointConfiguration,
)
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_one_root_fixtures import (
    CriticMethod,
    HollowKnightFixtures,
    hk_configuration,
    hk_scope,
)
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        NOW,
        OWNER,
        Model,
        SyntheticAdmission,
        proof,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        NOW,
        OWNER,
        Model,
        SyntheticAdmission,
        proof,
    )


class OneRootAdmission(SyntheticAdmission):
    def permit(
        self,
        run: JointRun,
        grant: UUID,
        stream: Stream,
        key: str,
        maximum_bytes: int,
    ) -> tuple[UUID, int]:
        assert grant == (ONE_ROOT_CRITIC_GRANT if stream == "opencritic" else GRANT)
        return super().permit(run, GRANT, stream, key, maximum_bytes)


class Case:
    def __init__(
        self,
        method: CriticMethod = "author_confirmed_candidate",
        *,
        authorized: bool = True,
    ) -> None:
        self.scope = hk_scope(method)
        self.config = hk_configuration(self.scope)
        self.fixture = HollowKnightFixtures(
            cross_id="367520" if method == "official_cross_id" else None
        )
        self.admission = OneRootAdmission(self.scope)
        self.model = Model()
        self.keys: list[str] = []
        self.resources = JointCollectorResources(
            STREAMS,
            igdb_credentials=lambda: IdentityCredentials(
                "synthetic-client", "synthetic"
            ),
            critic_key=self.critic_key,
            itad_key=lambda: SecretStr(ITAD_KEY),
            synthetic=True,
            transport_factory=self.fixture.transport,
        )
        self.service = JointGameEvidenceService(
            self.admission,
            self.resources,
            clock=lambda: NOW,
            one_root=self.config.one_root if authorized else None,
        )
        self.manifest = JointIdentityManifest(
            manifest_id=ONE_ROOT_MANIFEST,
            scope=self.scope,
            verified_at=NOW - timedelta(minutes=1),
            expires_at=NOW + timedelta(hours=1),
        )
        self.run = JointRun(
            OWNER, ONE_ROOT_OPERATION, ONE_ROOT_MANIFEST, self.scope.sha256
        )
        self.grants = {
            provider: GRANT for provider in ("igdb", "wikidata", "steam", "itad")
        }
        self.grants["opencritic"] = ONE_ROOT_CRITIC_GRANT

    def critic_key(self) -> SecretStr:
        self.keys.append("opencritic")
        assert "source" in self.admission.actions
        return SecretStr(CRITIC_KEY)

    def generate(self) -> JointReportExport | JointInsufficientResult:
        with authorization_scope(proof()):
            result = asyncio.run(
                self.service.generate(
                    self.run, self.manifest, self.grants, self.model, "synthetic-model"
                )
            )
        assert isinstance(result, (JointReportExport, JointInsufficientResult))
        return result


@pytest.mark.parametrize("method", ["author_confirmed_candidate", "official_cross_id"])
@pytest.mark.parametrize("game_type", ["absent", "null", "BASE"])
def test_exact_new_root_accepts_both_methods_and_preserves_unknown(
    method: CriticMethod, game_type: str
) -> None:
    case = Case(method)
    if game_type == "absent":
        case.fixture.critic.detail.pop("type")
    elif game_type == "BASE":
        case.fixture.critic.detail["type"] = "BASE"
    result = case.generate()
    assert isinstance(result, JointReportExport)
    assert {
        row.stream for row in result.outcomes if row.disposition == "acquired"
    } == set(STREAMS)
    assert len(case.model.calls) == 2 and len(case.fixture.requests) <= 17
    assert len(result.report.sections) == 14
    assert case.admission.actions[-1] == "close"
    assert result.critic_evidence is not None
    if game_type != "BASE":
        assert result.critic_evidence.projection.coverage == "partial"
        assert "opencritic_game_type_not_supplied" in (
            result.critic_evidence.projection.limitation or ""
        )
    assert (
        next(
            b for b in result.descriptor.scope.bindings if b.stream == "opencritic"
        ).game_type
        == "unknown"
    )
    original = result.model_dump_json()
    assert JointReportExport.model_validate_json(original).model_dump_json() == original
    assert "EXCLUDED_CRITIC_RAW_SENTINEL" not in original


@pytest.mark.parametrize("method", ["author_confirmed_candidate", "official_cross_id"])
def test_baseline_still_refuses_without_the_new_authorization(
    method: CriticMethod,
) -> None:
    case = Case(method, authorized=False)
    with pytest.raises(JointStop, match="identity_conflict"):
        case.generate()
    assert not case.model.calls
    assert len(case.fixture.critic.requests) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", 4003),
        ("name", "Hollow Knight: Silksong"),
        ("name", "Hollow Knight Deluxe"),
        ("type", "DLC"),
        ("steamId", "123456"),
        ("steamId", "367520"),
    ],
)
def test_conflicts_and_candidate_method_change_stop_before_reviews(
    field: str, value: object
) -> None:
    case = Case()
    case.fixture.critic.detail[field] = value
    with pytest.raises(JointStop, match="identity_conflict"):
        case.generate()
    assert len(case.fixture.critic.requests) == 1 and not case.model.calls


def test_official_method_cannot_silently_become_candidate() -> None:
    case = Case("official_cross_id")
    case.fixture.critic.detail.pop("steamId")
    with pytest.raises(JointStop, match="identity_conflict"):
        case.generate()
    assert len(case.fixture.critic.requests) == 1 and not case.model.calls


@pytest.mark.parametrize(
    "boundary",
    [
        "grant",
        "absent_grant",
        "operation",
        "manifest",
        "scope",
        "revoked",
        "future",
        "expired",
    ],
)
def test_run_authority_rejected_before_keys_or_transport(boundary: str) -> None:
    case = Case()
    if boundary == "grant":
        case.grants["opencritic"] = UUID(int=999)
    elif boundary == "absent_grant":
        case.grants.pop("opencritic")
    elif boundary == "operation":
        case.run = replace(case.run, run_id=UUID(int=999))
    elif boundary == "manifest":
        case.run = replace(case.run, manifest_id=UUID(int=999))
    elif boundary == "scope":
        case.run = replace(case.run, scope_sha256="0" * 64)
    elif boundary == "revoked":
        case.manifest = case.manifest.model_copy(update={"revoked": True})
    elif boundary == "future":
        case.manifest = case.manifest.model_copy(
            update={"verified_at": NOW + timedelta(seconds=1)}
        )
    else:
        case.manifest = case.manifest.model_copy(update={"expires_at": NOW})
    with pytest.raises(JointStop, match="identity_admission"):
        case.generate()
    assert not case.fixture.requests and not case.keys and not case.model.calls
    assert not case.admission.actions


@pytest.mark.parametrize(
    "field,value",
    [
        ("author_confirmed", False),
        ("allow_missing_game_type", False),
        ("approval_reference", "future-root"),
        ("operation_id", str(UUID(int=999))),
        ("opencritic_grant_id", str(UUID(int=999))),
        ("scope_sha256", "0" * 64),
        ("unknown_flag", True),
    ],
)
def test_closed_configuration_rejects_missing_or_changed_approval(
    field: str, value: object
) -> None:
    raw = hk_configuration(hk_scope()).model_dump(mode="json")
    raw["one_root"][field] = value
    with pytest.raises((ValidationError, JointStop)):
        JointConfiguration.model_validate_json(json.dumps(raw), strict=True)


@pytest.mark.parametrize(
    "stream,field,value",
    [
        ("opencritic", "provider_id", "4003"),
        ("opencritic", "game_type", "base_game"),
        ("opencritic", "evidence_references", ["unapproved:initial"]),
        ("steam_store", "provider_id", "123456"),
    ],
)
def test_signed_hash_alone_does_not_authorize_another_binding(
    stream: str, field: str, value: object
) -> None:
    raw: dict[str, Any] = hk_configuration(hk_scope()).model_dump(mode="json")
    for binding in raw["scope"]["bindings"]:
        if binding["stream"] == stream or (
            stream == "steam_store" and binding["stream"] == "steam_reviews"
        ):
            binding[field] = value
    selected = JointScope.model_validate_json(json.dumps(raw["scope"]), strict=True)
    raw["one_root"]["scope_sha256"] = selected.sha256
    with pytest.raises(JointStop, match="identity_admission"):
        JointConfiguration.model_validate_json(json.dumps(raw), strict=True)

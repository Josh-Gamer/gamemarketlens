"""An actual age gate pauses private report creation before model or publication."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Literal

import pytest
from pydantic import ValidationError

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_available_report import AvailableReportRequest
from game_market_intel.api.bff_report_continuation_models import (
    BffRegenerationRunRequest,
    continuation_request,
)
from game_market_intel.api.report_regeneration import RegenerationIntentRunRequest
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_access import JointSteamAccessRequired
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_selection import selection_for_scope
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
    JointInsufficientResult,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun

if TYPE_CHECKING:
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        manifest,
        proof,
        scope,
    )
    from test_joint_neutral_identity import (
        JointFixtures,
        NeutralAdmission,
        neutral_scope,
    )
else:
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        manifest,
        proof,
        scope,
    )
    from tests.unit.test_joint_neutral_identity import (
        JointFixtures,
        NeutralAdmission,
        neutral_scope,
    )


def selected_scope(source: Literal["IGDB", "Wikidata", "Steam"]) -> JointScope:
    if source == "IGDB":
        return scope(("igdb", "steam_store", "steam_reviews"))
    selected = neutral_scope(source)
    if source == "Wikidata":
        return JointScope(
            **{
                **selected.model_dump(),
                "bindings": selected.bindings
                + tuple(
                    binding
                    for binding in scope().bindings
                    if binding.stream in {"steam_store", "steam_reviews"}
                ),
            }
        )
    return selected


def attempt(
    selected: JointScope,
    fixtures: JointFixtures,
    *,
    ask: bool = True,
    private: bool = True,
) -> tuple[
    JointReportExport | JointInsufficientResult | JointSteamAccessRequired,
    NeutralAdmission,
    Model,
]:
    admission = NeutralAdmission(selected)
    model = Model()
    service = JointGameEvidenceService(
        admission,
        JointCollectorResources(
            configured_streams=STREAMS,
            igdb_credentials=lambda: IdentityCredentials(
                "synthetic-client", "synthetic-secret"
            ),
            synthetic=True,
            transport_factory=fixtures.transport,
        ),
        clock=lambda: NOW,
        auxiliary_conflicts=private,
    )
    with authorization_scope(proof()):
        value = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {provider: GRANT for provider in ("igdb", "wikidata", "steam")},
                model,
                "synthetic-model",
                require_steam_access_choice=ask,
            )
        )
    return value, admission, model


@pytest.mark.parametrize("source", ["IGDB", "Wikidata", "Steam"])
def test_age_gate_returns_exact_choice_then_fresh_explicit_continuation(
    source: Literal["IGDB", "Wikidata", "Steam"],
) -> None:
    selected = selected_scope(source)
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    value, admission, model = attempt(selected, fixtures)
    assert isinstance(value, JointSteamAccessRequired)
    assert value.selection == selection_for_scope(selected)
    assert value.steam_app_id == 123456
    assert value.report_generated is False and value.provider_call_count == 0
    assert not model.calls and "model" not in admission.actions
    assert admission.actions[-1] == "close"
    streams = [stream for stream, _, _ in fixtures.requests]
    assert streams.count("steam_store") == 1
    assert set(streams) == {selected.canonical_stream, "steam_store"}
    before = len(fixtures.requests)

    report, continued, paid_model = attempt(selected, fixtures, ask=False)
    assert isinstance(report, JointReportExport)
    assert report.outcomes[2].reason == "age_gate"
    assert report.outcomes[3].disposition == "acquired"
    assert len(paid_model.calls) == 2 and continued.actions[-1] == "close"
    assert fixtures.requests[before:][0][0] == selected.canonical_stream
    assert sum(s == "steam_store" for s, _, _ in fixtures.requests[before:]) == 1


@pytest.mark.parametrize("case", ["ok", "503"])
def test_accessible_or_non_age_failure_does_not_offer_an_age_choice(case: str) -> None:
    fixtures = JointFixtures()
    fixtures.store.case = case
    value, admission, model = attempt(selected_scope("IGDB"), fixtures)
    assert isinstance(value, JointReportExport)
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert (value.outcomes[2].disposition == "acquired") == (case == "ok")


def test_unrequested_store_is_not_fetched_for_a_choice() -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    value, _, model = attempt(scope(("igdb",)), fixtures)
    assert isinstance(value, JointReportExport) and len(model.calls) == 2
    assert all(stream == "igdb" for stream, _, _ in fixtures.requests)


def test_historical_profile_keeps_existing_missing_store_behavior() -> None:
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    value, _, model = attempt(selected_scope("IGDB"), fixtures, private=False)
    assert isinstance(value, JointReportExport)
    assert value.outcomes[2].reason == "age_gate" and len(model.calls) == 2


def test_explicit_continue_cannot_override_fresh_identity_conflict() -> None:
    selected = selected_scope("IGDB")
    fixtures = JointFixtures()
    fixtures.store.case = "age"
    first, _, _ = attempt(selected, fixtures)
    assert isinstance(first, JointSteamAccessRequired)
    fixtures.itad.title = "Different synthetic game"
    with pytest.raises(JointStop, match="identity_conflict"):
        attempt(selected, fixtures, ask=False)


@pytest.mark.parametrize("bad", ["skip", True, {}, 1])
def test_decision_is_closed_in_both_protected_requests(bad: object) -> None:
    with pytest.raises(ValidationError):
        AvailableReportRequest.model_validate(
            {
                "selection": selection_for_scope(scope()).model_dump(),
                "steam_access_decision": bad,
            }
        )
    with pytest.raises(common.RejectedRequest):
        continuation_request(
            json.dumps(
                {
                    "regeneration_intent_id": "r" * 43,
                    "steam_access_decision": bad,
                }
            ).encode("utf-8"),
            "run",
        )


def test_protected_decision_does_not_widen_legacy_request() -> None:
    body = json.dumps(
        {
            "regeneration_intent_id": "r" * 43,
            "steam_access_decision": "continue_without_store",
        }
    ).encode("utf-8")
    value = continuation_request(body, "run")
    assert isinstance(value, BffRegenerationRunRequest)
    assert value.steam_access_decision == "continue_without_store"
    with pytest.raises(ValidationError):
        RegenerationIntentRunRequest.model_validate_json(body)

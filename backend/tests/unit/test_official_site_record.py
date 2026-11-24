"""Reopen a generated joint report with websites from independently admitted sources."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.official_web_identity import (
    select_saved_official_sites,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformOfficialWebPolicy,
)
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_automatic_official_web_planning import web_policy
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
    from test_verified_official_sites import page_use, verification
else:
    from tests.unit.test_automatic_official_web_planning import web_policy
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        Model,
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
    from tests.unit.test_verified_official_sites import page_use, verification


@pytest.mark.parametrize(
    ("capture", "http_candidate"), [(False, False), (True, False), (True, True)]
)
def test_root_preserves_only_admitted_website_records(
    monkeypatch: pytest.MonkeyPatch, capture: bool, http_candidate: bool
) -> None:
    requested: tuple[Stream, ...] = ("igdb", "steam_store")
    selected = scope(requested)
    fixtures = JointFixtures()
    # The service, grants and provider observations must share the fixture clock.
    for offset, module in enumerate(("igdb_game_profile", "steam_store_product_page")):
        provider_clock = Mock(wraps=datetime)
        provider_clock.now.return_value = NOW + timedelta(seconds=offset)
        monkeypatch.setattr(
            f"game_market_intel.sources.{module}.datetime", provider_clock
        )
    after_acquisition = NOW + timedelta(seconds=1)
    admission = SyntheticAdmission(selected)
    command = admission.command
    website = (
        "http://www.stardewvalley.net"
        if http_candidate
        else "https://clockwork.example.org/"
    )
    payload = fixtures.itad.bound_payload()
    if capture:
        payload[0]["websites"] = [
            {"game": 999, "type": {"type": "Official Website"}, "url": website},
            {"game": 1950, "type": {"type": "Official Website"}, "url": website},
        ]
    monkeypatch.setattr(fixtures.itad, "bound_payload", lambda: payload)
    fixtures.store.html = fixtures.store.html.replace(
        "</body>",
        '<div id="appDetailsUnderlinedLinks" class="game_details">'
        f'<div class="details_block"><a class="linkbar" href="{website}">'
        "Visit the website</a></div></div></body>",
    )

    def admitted(run: JointRun, action: str, **kwargs: Any) -> dict[str, Any]:
        response = command(run, action, **kwargs)
        if action == "source" and capture:
            response["official_site_metadata"] = True
            if http_candidate:
                response["official_site_http_candidates"] = True
        return response

    monkeypatch.setattr(admission, "command", admitted)
    resources = JointCollectorResources(
        configured_streams=requested,
        synthetic=True,
        igdb_credentials=lambda: IdentityCredentials("synthetic-client", "fixture"),
        transport_factory=fixtures.transport,
    )
    service = JointGameEvidenceService(admission, resources, clock=lambda: NOW)
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {"igdb": GRANT, "steam": GRANT},
                Model(),
                "synthetic-model",
            )
        )
    assert isinstance(result, JointReportExport)
    raw = result.model_dump_json()
    assert JointReportExport.model_validate_json(raw) == result
    assert {s.stream for s in result.report.source_records} == set(requested)
    if not capture:
        assert "official_site_records" not in json.loads(raw)
        assert select_saved_official_sites(result, now=NOW).request is None
        return

    policy = None
    expected_host = "clockwork.example.org"
    if http_candidate:
        assert (
            select_saved_official_sites(result, now=after_acquisition).request is None
        )
        existing = web_policy().official_web
        assert existing is not None
        origin_check = verification(
            identity_stream="steam_store",
            provider_source_id=str(fixtures.store.app_id),
            checked_at=NOW - timedelta(hours=1),
            valid_until=NOW + timedelta(days=1),
            certificate_not_after=NOW + timedelta(days=2),
        )
        policy = UniformOfficialWebPolicy.model_validate(
            {
                **existing.model_dump(),
                "host_sources": "verified-official-sites-v3",
                "page_permission": page_use(),
                "origin_verifications": (origin_check,),
            }
        )
        expected_host = "www.stardewvalley.net"
    earlier = select_saved_official_sites(result, now=NOW, web_policy=policy)
    assert earlier.request is not None and earlier.duplicate_hosts == 0
    selection = select_saved_official_sites(
        result, now=after_acquisition, web_policy=policy
    )
    assert selection.request is not None
    expired = select_saved_official_sites(result, now=NOW + timedelta(days=5))
    assert expired.request is None
    assert selection.request.scope.official_hosts == (expected_host,)
    assert selection.duplicate_hosts == 1
    records = result.official_site_records
    for single in records:
        subset = json.loads(raw)
        subset["official_site_records"] = [single.model_dump(mode="json")]
        reopened = JointReportExport.model_validate_json(json.dumps(subset))
        independent = select_saved_official_sites(
            reopened, now=after_acquisition, web_policy=policy
        )
        assert independent.request is not None
        assert (
            independent.request.scope.official_hosts
            == selection.request.scope.official_hosts
        )
        assert (
            independent.request.scope.host_binding_sha256
            != selection.request.scope.host_binding_sha256
        )
    assert tuple(s.stream for s in records) == requested
    assert records[0].provider_source_id == "1950"
    assert records[0].values[0].locator == "/websites/1/url"
    assert records[1].provider_source_id == str(fixtures.store.app_id)
    assert all(len(s.values) == 1 and s.values[0].url == website for s in records)
    for key, wrong in (
        ("provider_source_id", "999"),
        ("source_id", records[1].source_id),
        ("values", [{"locator": "/summary", "url": website}]),
    ):
        altered = json.loads(raw)
        altered["official_site_records"][0][key] = wrong
        with pytest.raises(ValueError):
            JointReportExport.model_validate_json(json.dumps(altered))

"""Six real collectors over invented HTTP, retaining no supplier-private fields."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import STREAMS
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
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
        SyntheticAdmission,
        manifest,
        proof,
        scope,
    )
else:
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

from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY


def test_all_six_actual_collectors_form_one_joint_report() -> None:
    selected = scope(STREAMS)
    fixtures = JointFixtures()
    admission = SyntheticAdmission(selected)
    model = Model()
    resources = JointCollectorResources(
        STREAMS,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client",
            "synthetic-secret",
        ),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=fixtures.transport,
    )
    service = JointGameEvidenceService(admission, resources, clock=lambda: NOW)
    with authorization_scope(proof()):
        result = asyncio.run(
            service.generate(
                JointRun(OWNER, RUN, MANIFEST, selected.sha256),
                manifest(selected),
                {
                    key: GRANT
                    for key in (
                        "igdb",
                        "wikidata",
                        "steam",
                        "opencritic",
                        "itad",
                    )
                },
                model,
                "synthetic-model",
            )
        )
    assert isinstance(result, JointReportExport)
    assert {
        row.stream for row in result.outcomes if row.disposition == "acquired"
    } == set(STREAMS)
    assert len(result.report.sections) == 14
    assert len(model.calls) == 2
    assert result.igdb_projection is not None and result.wikidata_projection is not None
    assert result.critic_evidence is not None and result.pricing is not None
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    raw = result.model_dump_json()
    assert "PRIVATE-REVIEW-AUTHOR" not in raw
    assert "EXCLUDED_CRITIC_RAW_SENTINEL" not in raw

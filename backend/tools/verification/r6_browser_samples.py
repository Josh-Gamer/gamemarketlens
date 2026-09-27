"""Three invented game scopes and explicit exact-original visual admission.

This module is only used by the offline, labelled task-PG browser verifier.
The visual trigger consumes a JSON original actually downloaded from that BFF.
It does not seed reports, alter saved content or expose an admission HTTP route.
"""

from __future__ import annotations

import hashlib
import json
import threading
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import httpx

from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.publication.assets import IgdbPresentationAssets, VisualAdmission
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.ids import create_research_object_id
from game_market_intel.research_reports.joint_contract import STREAMS, JointScope
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.models import ResearchObjectInput
from tests.unit.test_joint_game_evidence import scope
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import CriticFixture
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import BASIS
from tools.verification.steam_store_fixtures import StoreFixture

CASES = ("orchard-artwork", "harbour-cover", "bilingual-no-image")


class GameFixtures(JointFixtures):
    def __init__(self, case):
        super().__init__()
        if case == "harbour-cover":
            self.critic = CriticFixture(partial=True)
            self.failures["wikidata"] = 503
        elif case == "bilingual-no-image":
            self.critic.title = (
                "星海档案：失落航路与机械花园 / "
                "The Archive of Uncharted Stars and Mechanical Gardens"
            )
            self.critic.igdb_id = 1952
            self.critic.app_id = 123458
            self.critic.game_id = 44
            self.critic.detail.update(
                id=44,
                name=self.critic.title,
                steamId="123458",
                url="https://opencritic.com/game/44/synthetic",
            )
            for row in self.critic.high + self.critic.low:
                row["game"]["id"] = 44
            self.itad.prices[0]["deals"] = []
        self.itad.title = self.critic.title
        self.itad.igdb_id = self.critic.igdb_id
        self.itad.app_id = self.critic.app_id
        self.itad.lookup["game"]["title"] = self.critic.title
        self.itad.info.update(title=self.critic.title, appid=self.critic.app_id)
        self.store = StoreFixture(
            self.critic.title, self.critic.igdb_id, self.critic.app_id
        )

    def transport(self, stream):
        original = super().transport(stream)
        if stream != "igdb":
            return original

        async def wire(request):
            if request.url.host != "api.igdb.com":
                return await original.handle_async_request(request)
            self.requests.append((stream, request.method, request.url.path))
            assert "cookie" not in request.headers
            assert request.method == "POST" and request.url.path == "/v4/games"
            assert f"where id = {self.critic.igdb_id};" in request.content.decode(
                "utf-8"
            )
            return httpx.Response(200, json=self.itad.bound_payload())

        return httpx.MockTransport(wire)


class Sample:
    def __init__(self, case):
        assert case in CASES
        self.case = case
        self.fixture = GameFixtures(case)
        self.runtime = None
        self.visual_calls = []
        self.admitted = False
        selected = scope(STREAMS).model_dump(mode="json")
        game = self.fixture.critic
        original = ResearchObjectInput(
            title=game.title,
            canonical_source="IGDB",
            canonical_source_id=str(game.igdb_id),
            canonical_url=f"https://www.igdb.com/games/synthetic-{game.igdb_id}",
            revision=1,
        )
        selected["research_object"] = {
            **original.model_dump(mode="json"),
            "research_object_id": create_research_object_id(original),
        }
        ids = {
            "igdb": str(game.igdb_id),
            "steam_store": str(game.app_id),
            "steam_reviews": str(game.app_id),
            "opencritic": str(game.game_id),
        }
        for binding in selected["bindings"]:
            if binding["stream"] in ids:
                binding["provider_id"] = ids[binding["stream"]]
        self.scope = JointScope.model_validate_json(json.dumps(selected), strict=True)

    @contextmanager
    def capture_runtime(self):
        original = BffApplicationResources.history
        sample = self

        @asynccontextmanager
        async def observe(resources):
            async with original(resources) as runtime:
                assert sample.runtime is None
                sample.runtime = runtime
                try:
                    yield runtime
                finally:
                    sample.runtime = None

        with patch.object(BffApplicationResources, "history", observe):
            yield

    def admit_visual(self, output, owner):
        trigger = output / "admit-visual.json"
        if self.admitted or not trigger.exists():
            return
        assert self.case != "bilingual-no-image" and self.runtime is not None
        request = json.loads(trigger.read_text(encoding="utf-8"))
        assert set(request) == {"report_id", "canonical_sha256"}
        raw = (output / "owned-original.json").read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        assert digest == request["canonical_sha256"]
        report = JointReportExport.model_validate_json(raw, strict=True)
        assert report.report.report_id == request["report_id"]
        assert report.report.research_object == self.scope.research_object
        now = datetime.now(UTC)
        grant = VisualAdmission(
            self.fixture.critic.igdb_id,
            digest,
            now - timedelta(seconds=1),
            now + timedelta(minutes=30),
            BASIS,
            True,
            True,
            True,
            owner,
        )
        scenario = VisualScenario(game_id=self.fixture.critic.igdb_id)
        self.visual_calls = scenario.calls
        kind = "cover" if self.case == "harbour-cover" else "artwork"

        def wire(message):
            response = scenario.wire(message)
            if message.url.host == "api.igdb.com":
                value = response.json()[0]
                chosen = {"id": value["id"]}
                field = "cover" if kind == "cover" else "artworks"
                chosen[field] = value[field]
                return httpx.Response(200, json=[chosen])
            return response

        provider = IgdbPresentationAssets(
            grant,
            lambda: ("synthetic-client", "synthetic-secret"),
            httpx.MockTransport(wire),
            lambda: datetime.now(UTC),
        )
        bundle = provider.prepare(
            grant.game_id, digest, threading.Event(), owner_user_id=owner
        )
        assert len(bundle.images) == 1 and bundle.images[0].provenance.kind == kind
        # Explicit verifier-only injection, using the existing resource seams.
        # Real release still rechecks exact owner, session, bytes and grant window.
        object.__setattr__(
            self.runtime,
            "web_presentation",
            WebPresentation(grant, bundle, synthetic=True),
        )
        # PDF has its own single preparation; the web preparation was consumed.
        # Both are exact-owner/original grants with at most five synthetic calls.
        self.runtime.pdf.assets = IgdbPresentationAssets(
            grant,
            lambda: ("synthetic-client", "synthetic-secret"),
            httpx.MockTransport(wire),
            lambda: datetime.now(UTC),
        )
        self.admitted = True
        (output / "visual-admission-receipt.json").write_text(
            json.dumps(
                {
                    "case": self.case,
                    "report_id": request["report_id"],
                    "canonical_sha256": digest,
                    "kind": kind,
                    "synthetic_transport_calls": scenario.calls,
                    "real_provider_calls": 0,
                    "expires_at": grant.ends_at.isoformat(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

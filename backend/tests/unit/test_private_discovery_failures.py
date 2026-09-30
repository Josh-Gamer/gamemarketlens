"""Private discovery keeps ordinary failures local and uncertain cleanup terminal."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Literal, cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_private_identity import selected_wikidata_binding
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_wikidata import TrialWikidataIdentityClient
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
)
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransportTimeoutError,
)
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import (
    WikidataHttpResponse,
    WikidataTransportTimeoutError,
)
from game_market_intel.research_reports.joint_contract import JointMissing, JointStop
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    from test_private_research_identity import Wiki, scope
    from test_research_trial_transport import Admission
else:
    from tests.unit.test_private_research_identity import Wiki, scope
    from tests.unit.test_research_trial_transport import Admission


class Failing(Wiki):
    def __init__(self, provider: str, failure: int | str) -> None:
        super().__init__("igdb")
        self.provider, self.problem = provider, failure

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        if self.provider == "igdb":
            if self.problem == "timeout":
                raise IdentityTransportTimeoutError
            return IdentityHttpResponse(
                cast(int, self.problem), "application/json", "2", b"{}"
            )
        return self.response(
            [
                {
                    "id": self.igdb_id,
                    "name": self.title,
                    "slug": "clockwork-orchard",
                    "game_type": {"type": "Main Game"},
                }
            ]
        )

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        if self.provider == "wikidata":
            return self.broken()
        return await super().search_entities(
            game_name, language, timeout_seconds=timeout_seconds
        )

    async def get_match_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        if self.provider == "wikidata":
            return self.broken()
        return await super().get_match_entities(
            qids, language, timeout_seconds=timeout_seconds
        )

    def broken(self) -> WikidataHttpResponse:
        if self.problem == "timeout":
            raise WikidataTransportTimeoutError
        if self.problem == "invalid":
            return WikidataHttpResponse(200, "application/json", "1", False, b"{")
        return WikidataHttpResponse(
            cast(int, self.problem), "application/json", "2", False, b"{}"
        )


@pytest.mark.parametrize("provider", ["igdb", "wikidata"])
@pytest.mark.parametrize("failure", [401, 403, 429, 503, "timeout"])
def test_search_preserves_other_provider_and_closes_without_poison(
    provider: Literal["igdb", "wikidata"], failure: int | str
) -> None:
    admission = Admission()

    async def check() -> None:
        raw = Failing(provider, failure)
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission),
            UUID(int=1),
            raw,
            isolate_provider_failures=True,
        )
        await transport.begin()
        result = await GameIdentityMatchService(
            IdentityResolverService(
                transport, IdentityCredentials("synthetic-client", "synthetic-secret")
            ),
            WikidataIdentityService(TrialWikidataIdentityClient(transport, raw)),
        ).resolve(
            GameIdentityMatchResolveRequest(
                game_name="Clockwork Orchard", language="en"
            )
        )
        await transport.close()
        assert transport.failure is None
        statuses = {row.provider: row.status for row in result.data.provider_statuses}
        assert statuses[provider] == "failed"
        assert statuses["wikidata" if provider == "igdb" else "igdb"] == "completed"
        assert result.data.matches
        assert admission.calls[-1] == ("close", {"failed": False})

    asyncio.run(check())


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (401, "provider_permission"),
        (403, "provider_permission"),
        (429, "transient_rate_limit"),
        (503, "upstream_unavailable"),
        ("timeout", "timeout"),
        ("invalid", "invalid_upstream_response"),
    ],
)
def test_optional_wikidata_failure_is_explicit_exclusion(
    failure: int | str, reason: str
) -> None:
    admission = Admission()

    async def check() -> None:
        raw = Failing("wikidata", failure)
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission),
            UUID(int=1),
            raw,
            isolate_provider_failures=True,
        )
        await transport.begin()
        with pytest.raises(JointMissing, match=reason):
            await selected_wikidata_binding(
                transport, raw, scope(), "Q42", auxiliary_conflicts=True
            )
        await transport.close()
        assert transport.failure is None
        assert admission.calls[-1] == ("close", {"failed": False})

    asyncio.run(check())


def test_uncertain_token_cleanup_remains_terminal() -> None:
    admission = Admission()

    async def check() -> None:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission),
            UUID(int=1),
            Wiki("igdb"),
            isolate_provider_failures=True,
        )
        await transport.begin()
        await transport.acquire_app_token(
            "synthetic-client", "synthetic-secret", timeout_seconds=2
        )
        with pytest.raises(JointStop, match="dispatch_unknown"):
            await transport.close()
        assert admission.calls[-1] == ("close", {"failed": True})

    asyncio.run(check())

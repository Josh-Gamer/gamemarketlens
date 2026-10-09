"""Raw source transport errors retain combined partial publication semantics."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.responses import Response

from game_market_intel.api import bff_direct_research_http
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileSourceService,
)
from tools.verification.metadata_research_sources import MetadataTransport

if TYPE_CHECKING:
    from test_bff_report_continuation_api import key as key
    from test_metadata_research_api import metadata_client
else:
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_metadata_research_api import metadata_client


@pytest.mark.parametrize(
    "failure,expected",
    [("igdb_timeout", "wikidata_partial"), ("wikidata_timeout", "igdb_partial")],
)
def test_raw_partial(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, failure: str, expected: str
) -> None:
    async def run() -> None:
        async with metadata_client(key, monkeypatch) as values:
            client, memory, _, model, _, headers, _, now, _ = values
            t = MetadataTransport("Synthetic Quest", 1942, "Q42")
            t.failure = failure
            object.__setattr__(
                memory.direct,
                "_igdb",
                IgdbGameProfileSourceService(
                    t,
                    IdentityCredentials("synthetic-client", "synthetic-secret"),
                    utc_clock=lambda: now[0],
                ),
            )
            object.__setattr__(
                memory.direct,
                "_wikidata",
                WikidataGameProfileSourceService(t, clock=lambda: now[0]),
            )
            errors = []
            original = bff_direct_research_http._service_failure

            def observed(
                error: Exception,
                *,
                operation: bff_direct_research_http.ResearchOperation | None = None,
            ) -> Response:
                errors.append(error)
                return original(error, operation=operation)

            monkeypatch.setattr(bff_direct_research_http, "_service_failure", observed)
            response = await client.post(
                "/api/v1/research-reports/igdb-wikidata-game-profile",
                headers=headers,
                json=t.selected("combined"),
            )
            if errors:
                raise errors[0]
            assert response.status_code == 200, response.text
            assert (
                response.json()["data"]["result"]["json_export"]["source_coverage"][
                    "publication_mode"
                ]
                == expected
            )
            assert model.requests

    asyncio.run(run())

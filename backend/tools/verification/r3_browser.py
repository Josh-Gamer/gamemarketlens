"""Task-only local browser fixture for the R3 UI; all providers are synthetic."""

from __future__ import annotations

import argparse
from dataclasses import replace
from typing import Any, cast

import uvicorn
from fastapi import Request
from starlette.responses import Response

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.wikidata import WikidataIdentityService
from tools.verification.offline_isolation import installed_offline_cli_guards


def main(port: int) -> None:
    from tests.integration.test_backend_game_identity_matches_api import (
        _FakeIgdb,
        _FakeWikidata,
        _igdb_result,
        _wikidata_result,
    )
    from tests.integration.test_backend_selected_igdb_report_api import (
        FakeSource,
        _service,
    )

    igdb = _igdb_result()
    igdb = replace(
        igdb,
        data=igdb.data.model_copy(
            update={
                "candidates": tuple(
                    candidate.model_copy(update={"canonical_title": "Hades"})
                    for candidate in igdb.data.candidates
                )
            }
        ),
    )
    wikidata = _wikidata_result(requested_language="en")
    wikidata = replace(
        wikidata,
        data=wikidata.data.model_copy(
            update={
                "candidates": tuple(
                    candidate.model_copy(update={"display_title": "Hades"})
                    for candidate in wikidata.data.candidates
                )
            }
        ),
    )
    source = FakeSource(title="Hades")
    service, _, _ = _service(source)
    with installed_offline_cli_guards():
        app = create_app(
            settings=AppSettings(_env_file=None),
            identity_service=cast(IdentityResolverService, _FakeIgdb(igdb)),
            wikidata_identity_service=cast(
                WikidataIdentityService, _FakeWikidata(wikidata)
            ),
            selected_igdb_report_service=service,
        )

        @app.middleware("http")
        async def finite_ui_fixture(request: Request, call_next: Any) -> Response:
            if (request.method, request.url.path) not in {
                ("GET", "/api/health"),
                ("POST", "/api/game-identities/matches/resolve"),
                ("POST", "/api/research-reports/igdb-game-profile"),
            }:
                return Response(status_code=503)
            return cast(Response, await call_next(request))

        print(
            "R3 synthetic UI fixture; no real sources, model, account or database.",
            flush=True,
        )
        uvicorn.run(
            app, host="127.0.0.1", port=port, access_log=False, log_level="warning"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()
    main(args.port)

"""A closed standard application must span the exact visual-catalog upgrade."""

import json

import httpx

from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.publication.visual_configuration import VISUAL_KEY
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_identity import Identity
from tools.verification.saved_visual_pg import app_inputs, transports


async def verify_legacy_entry(resources, document):
    for value in (None, "disabled"):
        values = app_inputs(resources)
        if value is not None:
            values[VISUAL_KEY] = value
        identity, scenario = Identity(), VisualScenario(game_id=14593)
        with transports(identity, scenario):
            app = create_protected_app(values)
            identity.attach(app)
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as client:
                    response = await client.get(
                        "/api/v1/session",
                        headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"},
                    )
            assert response.status_code == 200
            assert values.image_reads == 0 and not scenario.calls
    values = app_inputs(resources)
    values[VISUAL_KEY] = json.dumps(document)
    identity, scenario = Identity(), VisualScenario(game_id=14593)
    with transports(identity, scenario):
        app = create_protected_app(values)
        identity.attach(app)
        started = False
        try:
            async with app.router.lifespan_context(app):
                started = True
        except RuntimeError as error:
            assert str(error) == "BFF report resource lifecycle failed."
        assert not started, "Legacy catalog cannot activate image access"
        assert values.image_reads == 0 and not scenario.calls
    print(
        "Legacy closed startup PASS; configured legacy denied; image key/HTTP zero",
        flush=True,
    )

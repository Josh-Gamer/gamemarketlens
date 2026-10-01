"""Library thumbnails reuse admitted bytes and never change research originals."""

from __future__ import annotations

import asyncio
import threading
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.publication.assets import (
    AssetBundle,
    AssetKind,
    select_candidates,
)
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.joint_report import JointReportExport
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from test_bff_report_history_api import key as key
    from test_bff_report_pdf import joint_original as joint_original
    from test_bff_report_pdf import saved_joint
    from test_bff_report_presentation import admitted
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        BASE,
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.integration.test_bff_report_pdf import joint_original as joint_original
    from tests.integration.test_bff_report_pdf import saved_joint
    from tests.integration.test_bff_report_presentation import admitted


@pytest.mark.parametrize(
    "kinds,expected",
    [
        (("artwork", "cover", "screenshot"), "cover"),
        (("artwork", "screenshot"), "artwork"),
        (("cover",), "cover"),
        (("screenshot",), None),
        ((), None),
    ],
)
def test_thumbnail_priority_and_owner_boundary(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    kinds: tuple[AssetKind, ...],
    expected: AssetKind | None,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved_joint(owner, joint_original))
            _, grant, _ = admitted(memory, owner, original, joint_original)
            images = tuple(
                admitted(memory, owner, original, joint_original, kind)[2]
                for kind in kinds
            )
            web = WebPresentation(grant, AssetBundle(images), synthetic=True)
            object.__setattr__(memory.report_runtime, "web_presentation", web)
            path = f"{BASE}/{original.report.report_id}/presentation"
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            response = await client.post(
                path + "?view=thumbnail", headers=headers, json={}
            )
            assert response.status_code == (200 if expected else 404)
            if expected:
                assert response.headers["x-gml-image-kind"] == expected
                assert response.headers["cache-control"] == "no-store"
            if "artwork" in kinds:
                hero = await client.post(path, headers=headers, json={})
                assert hero.headers["x-gml-image-kind"] == "artwork"
            for suffix in (
                "?view=thumbnail&view=thumbnail",
                "?view=cover",
                "?view=thumbnail&url=x",
            ):
                assert (
                    await client.post(path + suffix, headers=headers, json={})
                ).status_code == 400
            assert (
                await client.get(BASE + "?view=thumbnail", headers=SAME_ORIGIN)
            ).status_code == 400
            assert (
                await client.post(
                    path + "?view=thumbnail", headers=SAME_ORIGIN, json={}
                )
            ).status_code == 403
            assert memory.saved[(owner, original.report.report_id)] == original
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            assert (
                await client.post(
                    path + "?view=thumbnail",
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                    json={},
                )
            ).status_code == 404
            assert memory.active == 0
            web.close()

    asyncio.run(run())


def test_web_acquisition_reserves_cover_within_existing_three_image_bound() -> None:
    scenario = VisualScenario(screenshot_count=5)
    adapter = scenario.provider("a" * 64, UUID(int=1))
    adapter.prefer_cover = True
    bundle = adapter.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert [item.provenance.kind for item in bundle.images] == [
        "cover",
        "artwork",
        "screenshot",
    ]
    assert scenario.calls.count("metadata") == 1
    assert scenario.calls.count("cdn") == 3
    assert scenario.calls[-1] == "revoke"
    assert not adapter.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    ).images


def test_cover_selection_uses_available_artwork_and_deduplicates() -> None:
    art = {"id": 1, "image_id": "same", "width": 1600, "height": 900}
    selected = select_candidates(
        [
            {
                "id": 14593,
                "artworks": [art],
                "screenshots": [art, {**art, "id": 2, "image_id": "other"}],
            }
        ],
        14593,
        prefer_cover=True,
    )
    assert [(item.kind, item.image_id) for item in selected] == [
        ("artwork", "same"),
        ("screenshot", "other"),
    ]

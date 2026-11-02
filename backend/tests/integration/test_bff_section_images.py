"""Real HTTP saved-section reads keep owner, session and no-acquisition boundaries."""

from __future__ import annotations

import asyncio
import io
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image

from game_market_intel.publication.assets import SIZES, AssetBundle, safe_image
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.joint_report import JointReportExport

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


@pytest.mark.parametrize("missing", [False, True])
@pytest.mark.parametrize("revoked", [False, True])
def test_section_read_is_saved_only_and_rechecks_permission(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    missing: bool,
    revoked: bool,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, joint_original))
            unused, grant, hero = admitted(memory, owner, detail, joint_original)
            unused.close()
            shots = []
            for number in range(1 if missing else 2):
                raw = io.BytesIO()
                Image.new("RGB", (800, 450), (120 + 40 * number, 40, 30)).save(
                    raw, "PNG"
                )
                shots.append(
                    safe_image(
                        raw.getvalue(),
                        game_id=grant.game_id,
                        kind="screenshot",
                        asset_id=number + 2,
                        image_id=f"shot-{number}",
                        size=SIZES["screenshot"],
                        fetched_at=memory.now,
                        use_basis=grant.use_basis,
                    )
                )
            bundle = AssetBundle((hero, *shots))
            delivery = MagicMock(spec=PrivateSavedVisualDelivery)
            delivery.durable_artwork = True
            delivery.lease.side_effect = AssertionError("No acquisition")
            reader = delivery.read_saved.return_value
            reader.load.return_value = "available"
            reader.recheck.return_value = "denied" if revoked else "available"
            reader.configuration = grant
            reader.bundle = bundle
            reader.use = "web"
            reader.presentation.side_effect = lambda: WebPresentation(grant, bundle)
            assert memory.report_runtime is not None
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            calls = len(provider.calls)
            path = f"{BASE}/{detail.report.report_id}/presentation?read=saved&view="
            for slot in ("positioning", "experience"):
                response = await client.post(
                    path + slot, headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf}, json={}
                )
                expected = (
                    409 if revoked else 404 if missing and slot == "experience" else 200
                )
                assert response.status_code == expected
                assert response.headers["cache-control"] == "no-store"
                if expected == 200:
                    assert response.headers["x-gml-image-kind"] == "screenshot"
                else:
                    assert "x-gml-visual-receipt" not in response.headers
            assert reader.recheck.call_count == 2
            assert reader.close.call_count == 2
            delivery.lease.assert_not_called()
            assert all(
                call.args[0] == "web" for call in delivery.read_saved.call_args_list
            )
            assert len(provider.calls) == calls
            assert memory.saved[(owner, detail.report.report_id)] == detail
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            denied = await client.post(
                path + "positioning",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                json={},
            )
            assert denied.status_code == 404
            assert delivery.read_saved.call_count == 2
            assert memory.active == 0

    asyncio.run(run())

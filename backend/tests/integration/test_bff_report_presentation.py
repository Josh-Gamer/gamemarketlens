"""No-network Web image capability and real HTTP owner/release boundaries."""

from __future__ import annotations

import asyncio
import hashlib
import io
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image

from game_market_intel.publication.assets import (
    SIZES,
    AssetBundle,
    AssetKind,
    SafeImage,
    VisualAdmission,
    safe_image,
)
from game_market_intel.publication.image_layout import BodyImageSlot
from game_market_intel.publication.private_saved_visual import (
    PrivateSavedVisualDelivery,
)
from game_market_intel.publication.web_images import WebImage, WebPresentation
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail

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


def admitted(
    memory: ReportMemory,
    owner: UUID,
    detail: OwnedAutomaticReportDetail,
    value: JointReportExport,
    kind: AssetKind = "artwork",
) -> tuple[WebPresentation, VisualAdmission, SafeImage]:
    game_id = int(value.report.research_object.canonical_source_id)
    digest = hashlib.sha256(detail.report_json_bytes).hexdigest()
    basis = "synthetic:r6-web-display-independent-capability"
    pixels = Image.new("RGB", (300, 450) if kind == "cover" else (800, 450), "#194a51")
    out = io.BytesIO()
    pixels.save(out, format="PNG")
    image = safe_image(
        out.getvalue(),
        game_id=game_id,
        kind=kind,
        asset_id=1,
        image_id="r6synthetic",
        size=SIZES[kind],
        fetched_at=memory.now,
        use_basis=basis,
    )
    grant = VisualAdmission(
        game_id,
        digest,
        memory.now - timedelta(seconds=1),
        memory.now + timedelta(minutes=10),
        basis,
        True,
        True,
        True,
        owner,
    )
    return WebPresentation(grant, AssetBundle((image,)), synthetic=True), grant, image


@pytest.mark.parametrize(
    "query",
    [
        "?read=saved",
        "?read=saved&view=thumbnail",
        "?read=saved&view=positioning",
        "?read=saved&view=experience",
    ],
)
def test_saved_read_cannot_fall_back_to_first_acquisition(
    key: rsa.RSAPrivateKey, joint_original: JointReportExport, query: str
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved_joint(owner, joint_original))
            path = f"{BASE}/{original.report.report_id}/presentation"
            web, _, _ = admitted(memory, owner, original, joint_original)
            assert memory.report_runtime is not None
            object.__setattr__(memory.report_runtime, "web_presentation", web)
            calls = len(provider.calls)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            assert (
                await client.get(path + query, headers=SAME_ORIGIN)
            ).status_code == 405
            assert (
                await client.post(path + query, headers=SAME_ORIGIN, json={})
            ).status_code == 403
            response = await client.post(path + query, headers=headers, json={})
            assert response.status_code == 404
            assert response.json()["errors"][0]["code"] == "image_not_saved"
            for invalid in (
                "?read=saved&read=saved",
                "?read=saved&owner=other",
                "?read=initial",
                "?read=saved&view=other",
                "?view=positioning",
                "?view=experience",
                "?read=initial&view=positioning",
            ):
                assert (
                    await client.post(path + invalid, headers=headers, json={})
                ).status_code == 400
            assert len(provider.calls) == calls
            assert memory.saved[(owner, original.report.report_id)] == original
            web.close()

    asyncio.run(run())


@pytest.mark.parametrize("query", ["", "?view=thumbnail", "?read=saved"])
def test_sc42_initial_browser_flags_cannot_acquire_artwork(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    query: str,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            original = memory.add(owner, saved_joint(owner, joint_original))
            web, grant, _ = admitted(memory, owner, original, joint_original)
            delivery = MagicMock(spec=PrivateSavedVisualDelivery)
            delivery.durable_artwork = True
            delivery.lease.side_effect = AssertionError("No first acquisition")
            delivery.credentials = Mock(side_effect=AssertionError("No credentials"))
            reader = delivery.read_saved.return_value
            reader.load.return_value = "not_saved"
            assert memory.report_runtime is not None
            object.__setattr__(memory.report_runtime, "saved_visual", delivery)
            object.__setattr__(memory.report_runtime, "web_presentation", web)
            calls = len(provider.calls)
            response = await client.post(
                f"{BASE}/{original.report.report_id}/presentation{query}",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert response.status_code == 404
            assert response.json()["errors"][0]["code"] == "image_not_saved"
            assert response.headers["cache-control"] == "no-store"
            delivery.read_saved.assert_called_once_with(
                "web",
                original.report.report_id,
                grant.canonical_sha256,
                grant.game_id,
                owner,
            )
            reader.load.assert_called_once_with()
            reader.close.assert_called_once_with()
            delivery.lease.assert_not_called()
            delivery.credentials.assert_not_called()
            assert len(provider.calls) == calls
            assert memory.saved[(owner, original.report.report_id)] == original
            assert memory.active == 0
            web.close()

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["artwork", "cover", "screenshot"])
def test_private_image_requires_separate_capability_and_preserves_originals(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    kind: AssetKind,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_client(*args: object, **kwargs: object) -> None:
        raise AssertionError("Web display must never construct a provider client")

    monkeypatch.setattr(httpx, "Client", no_client)

    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            original = memory.add(owner, saved_joint(owner, joint_original))
            path = f"{BASE}/{original.report.report_id}/presentation"
            calls = len(provider.calls)
            assert (await client.get(path, headers=SAME_ORIGIN)).status_code == 405
            assert (
                await client.post(path, headers=SAME_ORIGIN, json={})
            ).status_code == 403
            assert (
                await client.post(path, headers=headers, json={})
            ).status_code == 404
            web, grant, _ = admitted(memory, owner, original, joint_original, kind)
            assert memory.report_runtime is not None
            object.__setattr__(memory.report_runtime, "web_presentation", web)
            response = await client.post(path, headers=headers, json={})
            assert response.status_code == 200
            assert response.headers["content-type"] == "image/jpeg"
            assert response.headers["content-length"] == str(len(response.content))
            assert response.headers["x-gml-image-kind"] == kind
            assert response.headers["x-gml-image-synthetic"] == "true"
            assert response.headers["x-content-type-options"] == "nosniff"
            for name in (
                "cache-control",
                "cdn-cache-control",
                "cloudflare-cdn-cache-control",
            ):
                assert response.headers[name] == "no-store"
            with Image.open(io.BytesIO(response.content)) as decoded:
                assert decoded.format == "JPEG" and not decoded.getexif()
            assert len(provider.calls) == calls
            assert memory.saved[(owner, original.report.report_id)] == original
            assert memory.active == 0
            for suffix in ("?url=https://example.invalid/a.jpg", "?refresh=true"):
                assert (
                    await client.post(path + suffix, headers=headers, json={})
                ).status_code == 400
            assert (
                await client.post(
                    path,
                    headers={**headers, "Range": "bytes=0-5"},
                    json={},
                )
            ).status_code == 400
            other, other_csrf = await signed_in(client, provider, "synthetic-b")
            assert other != owner
            assert (
                await client.post(
                    path,
                    headers={**SAME_ORIGIN, "X-GMI-CSRF": other_csrf},
                    json={},
                )
            ).status_code == 404
            assert (
                web.select(grant.game_id, grant.canonical_sha256, memory.now, other)
                is None
            )
            web.close()
            assert (
                web.select(grant.game_id, grant.canonical_sha256, memory.now, owner)
                is None
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    "invalid",
    [
        "owner",
        "hash",
        "game",
        "expired",
        "window",
        "display",
        "embedding",
        "distribution",
        "bytes",
        "low_resolution",
    ],
)
def test_invalid_admission_or_image_never_releases_bytes(
    joint_original: JointReportExport, invalid: str
) -> None:
    memory = ReportMemory()
    owner = UUID(int=4)
    detail = saved_joint(owner, joint_original)
    _, grant, image = admitted(memory, owner, detail, joint_original)
    invalid_grants: dict[str, VisualAdmission] = {
        "owner": replace(grant, owner_user_id=UUID(int=5)),
        "hash": replace(grant, canonical_sha256="0" * 64),
        "game": replace(grant, game_id=grant.game_id + 1),
        "expired": replace(grant, ends_at=memory.now),
        "window": replace(grant, ends_at=memory.now + timedelta(hours=2)),
        "display": replace(grant, display=False),
        "embedding": replace(grant, pdf_embedding=False),
        "distribution": replace(grant, distribution=False),
    }
    selected = invalid_grants.get(invalid, grant)
    if invalid in ("bytes", "low_resolution"):
        output = io.BytesIO()
        Image.new("RGB", (20, 20)).save(output, format="JPEG")
        data = b"not-an-image" if invalid == "bytes" else output.getvalue()
        image = replace(
            image,
            data=data,
            provenance=replace(
                image.provenance, safe_sha256=hashlib.sha256(data).hexdigest()
            ),
        )
    web = WebPresentation(selected, AssetBundle((image,)))
    assert web.select(grant.game_id, grant.canonical_sha256, memory.now, owner) is None


@pytest.mark.parametrize("action", ["revoke", "delete", "credential", "expire"])
@pytest.mark.parametrize("empty", [False, True])
def test_image_release_rechecks_authority_after_preparation(
    key: rsa.RSAPrivateKey,
    joint_original: JointReportExport,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    empty: bool,
) -> None:
    async def run() -> None:
        memory = ReportMemory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            detail = memory.add(owner, saved_joint(owner, joint_original))
            web, _, _ = admitted(memory, owner, detail, joint_original)
            object.__setattr__(memory.report_runtime, "web_presentation", web)
            original_select = WebPresentation.select

            def select_then_change(
                self: WebPresentation,
                game_id: int,
                canonical_sha256: str,
                now: datetime,
                owner_user_id: UUID,
                *,
                thumbnail: bool = False,
                section: BodyImageSlot | None = None,
            ) -> WebImage | None:
                result = original_select(
                    self,
                    game_id,
                    canonical_sha256,
                    now,
                    owner_user_id,
                    thumbnail=thumbnail,
                    section=section,
                )
                assert result is not None and memory.active == 0
                if action == "delete":
                    memory.retired.add((owner, detail.report.report_id))
                elif action == "expire":
                    self.close()
                else:
                    for row in memory.rows.values():
                        if action == "revoke":
                            row.projection = replace(
                                row.projection, revoked_at=memory.now
                            )
                        else:
                            row.digest = b"n" * 32
                return None if empty else result

            monkeypatch.setattr(WebPresentation, "select", select_then_change)
            response = await client.post(
                f"{BASE}/{detail.report.report_id}/presentation",
                headers={**SAME_ORIGIN, "X-GMI-CSRF": csrf},
                json={},
            )
            assert response.status_code in (401, 404)
            if action in {"revoke", "credential"}:
                assert response.status_code == 401
            assert "x-gml-visual-receipt" not in response.headers
            assert response.headers["content-type"] == "application/json"
            assert memory.active == 0

    asyncio.run(run())

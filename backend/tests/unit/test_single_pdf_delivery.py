"""One fixed edition can survive a duplicate transport without another claim."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from threading import Event
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from pypdf import PdfReader
from starlette.requests import Request
from starlette.responses import Response

from game_market_intel.api import bff_quality_study as route
from game_market_intel.api import bff_study_reading as delivery
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.study_reading import project_reading
from game_market_intel.research_reports.quality_pair import (
    saved_manifest,
    valley_review_manifest,
)
from game_market_intel.services.paired_followup_study import PairedFollowupStudy
from game_market_intel.services.single_pdf_delivery import (
    DeliveryFile,
    PdfDeliveryUnavailable,
    SinglePdfDelivery,
)
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    from test_valley_reading_delivery import material
else:
    from tests.unit.test_valley_reading_delivery import material


@pytest.mark.parametrize("disconnect_first", [False, True])
def test_replayed_request_shares_one_finished_download(
    disconnect_first: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original, sample = material()
    owner, session = uuid4(), uuid4()
    request_id = str(uuid4())
    expiry = datetime.now(UTC) + timedelta(minutes=15)
    digest = sha256(sample.canonical).hexdigest()
    edition = project_reading(
        original,
        digest,
        "baseline",
        "zh-CN",
        sample.editions,
        sample.proof,
        sample.units,
        sample.evidence,
    ).edition_sha256
    monkeypatch.setattr(delivery, "REPORT_ID", original.report.report_id)
    monkeypatch.setattr(saved_manifest, "ORIGINAL", digest)
    monkeypatch.setattr(valley_review_manifest, "REDELIVERY_EDITION", edition)
    monkeypatch.setattr(route, "OWNER_SHA256", sha256(str(owner).encode()).hexdigest())
    context = SimpleNamespace(
        user_id=owner,
        session_id=session,
        idle_expires_at=expiry,
        absolute_expires_at=expiry,
        credential_digest=b"1" * 32,
        policy_version="fixed",
    )
    monkeypatch.setattr(route, "authorize_strategy", lambda *a, **kw: context)
    reader = PairedFollowupStudy(Mock(), Mock())
    runtime = SimpleNamespace(
        strategy=SimpleNamespace(
            valley_review=True, valley_pdf_delivery=True, paired_followup=reader
        ),
        pdf=PdfEngine(),
        pdf_clock=lambda: NOW,
    )
    budget = {"claimed": False}
    started, resume = Event(), Event()
    original_lookup = Mock(return_value=sample)

    def reconstruct(*args: Any, **kwargs: Any) -> Any:
        assert kwargs["pdf_request"] == request_id
        if budget["claimed"]:
            raise PdfDeliveryUnavailable()
        budget["claimed"] = True
        started.set()
        assert resume.wait(timeout=5)
        return original_lookup()

    authorized = Mock(return_value=expiry)
    finalize = Mock(return_value=expiry)
    monkeypatch.setattr(reader.valley_reader, "redeliver", reconstruct)
    monkeypatch.setattr(reader.valley_reader, "pdf_release_deadline", authorized)
    monkeypatch.setattr(reader.valley_reader, "pdf_permit", finalize)
    generated: list[bytes] = []

    def create_file(publication: Publication, *_: Any, **options: Any) -> bytes:
        assert options["prepare_assets"] is AssetBundle
        generated.append(render_pdf(publication, AssetBundle()))
        return generated[-1]

    render = Mock(side_effect=create_file)
    monkeypatch.setattr(runtime.pdf, "render", render)
    payload = json.dumps(
        {
            "view": "redelivery_pdf_only",
            "arm": "baseline",
            "language": "zh-CN",
            "edition_sha256": edition,
        }
    ).encode()

    async def post(label: str = request_id) -> Response:
        events = iter([{"type": "http.request", "body": payload}])

        async def receive() -> dict[str, Any]:
            # The first caller can disappear while its accepted file is prepared.
            return next(events, {"type": "http.disconnect"})

        req = Request(
            {"type": "http", "headers": [(b"x-gml-request-id", label.encode())]},
            receive,
        )
        return await route.quality_study_request(
            req, cast(Any, runtime), cast(Any, None), len(payload)
        )

    async def check() -> None:
        with runtime.pdf.lease(Event()):
            assert (await post()).status_code == 409
        assert not budget["claimed"]
        first = asyncio.create_task(post())
        assert await asyncio.to_thread(started.wait, 3)
        second = asyncio.create_task(post())
        if disconnect_first:
            first.cancel()
        resume.set()
        if disconnect_first:
            with pytest.raises(asyncio.CancelledError):
                await first
        actual = await second
        (rendered,) = generated
        if not disconnect_first:
            earlier = await first
            assert earlier.status_code == 200 and earlier.body == actual.body
        assert actual.status_code == 200 and actual.body == rendered
        pages = PdfReader(BytesIO(rendered)).pages
        assert any(
            "关于节奏的评论。" in "".join(page.extract_text().split()) for page in pages
        )
        assert actual.headers["X-GML-PDF-SHA256"] == sha256(rendered).hexdigest()
        assert actual.headers["Content-Length"] == str(len(rendered))
        assert actual.headers["X-GML-Reviewed-Edition"] == edition
        assert (await post(str(uuid4()))).status_code == 409
        context.session_id = uuid4()
        assert (await post()).status_code == 409
        context.session_id = session
        assert (await post()).body == rendered
        authorized.side_effect = PdfDeliveryUnavailable
        assert (await post()).status_code == 409
        authorized.side_effect = None
        reader.valley_reader.pdf_delivery = SinglePdfDelivery()
        assert (await post()).status_code == 409

    asyncio.run(check())
    original_lookup.assert_called_once_with()
    render.assert_called_once()
    finalize.assert_called_once()
    args, kwargs = finalize.call_args
    (rendered,) = generated
    assert args[:3] == (owner, "finalize", request_id)
    assert kwargs == {
        "file_sha256": sha256(rendered).hexdigest(),
        "size": len(rendered),
    }


def test_file_cannot_outlive_permission_or_replay_expiry() -> None:
    now = datetime.now(UTC)
    key = (UUID(int=1), UUID(int=2), str(uuid4()))
    cache = SinglePdfDelivery()
    item = DeliveryFile(b"test", sha256(b"test").hexdigest(), "download", now)
    with pytest.raises(PdfDeliveryUnavailable):
        cache.obtain(key, lambda: item, lambda: now + timedelta(hours=1))
    assert cache._file is None
    future = now + timedelta(seconds=60)
    available = DeliveryFile(item.body, item.sha256, item.disposition, future)
    with pytest.raises(PdfDeliveryUnavailable):
        cache.obtain(key, lambda: available, lambda: now)
    assert cache._file is None and cache._timer is None

    short = datetime.now(UTC) + timedelta(milliseconds=150)
    assert cache.obtain(key, lambda: available, lambda: short) is available
    timer = cache._timer
    assert timer is not None
    timer.join(timeout=3)
    assert cache._file is None and not timer.is_alive()
    cache.close()
    with pytest.raises(PdfDeliveryUnavailable):
        cache.obtain(key, lambda: available, lambda: future)

"""One immediate render lease per server process; no queue or research work."""

from __future__ import annotations

import base64
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import UUID

from game_market_intel.publication.assets import AssetBundle, IgdbPresentationAssets
from game_market_intel.publication.model import MAX_PDF_BYTES, Publication
from game_market_intel.publication.worker import EncodedImage, RenderInput

_SINGLE_RENDER = threading.Lock()
RENDER_SECONDS = 12.0
MAX_RENDER_SECONDS = 16.0
PREPARATION_SECONDS = 24.0


class PdfBusy(RuntimeError):
    pass


class PdfUnavailable(RuntimeError):
    pass


class PdfCancelled(PdfUnavailable):
    pass


class PdfEngine:
    def __init__(
        self,
        assets: IgdbPresentationAssets | None = None,
        *,
        render_seconds: int = 12,
    ) -> None:
        if type(render_seconds) is not int or render_seconds not in (12, 16):
            raise ValueError("PDF render deadline is invalid.")
        self.render_seconds = render_seconds
        self.assets = assets
        self._closed = threading.Event()
        self._guard = threading.Lock()
        self._active: set[threading.Event] = set()

    def close(self) -> None:
        self._closed.set()
        with self._guard:
            for event in self._active:
                event.set()

    @contextmanager
    def lease(self, cancelled: threading.Event) -> Iterator[None]:
        if self._closed.is_set() or cancelled.is_set():
            raise PdfCancelled()
        if not _SINGLE_RENDER.acquire(blocking=False):
            raise PdfBusy()
        try:
            with self._guard:
                self._active.add(cancelled)
            if self._closed.is_set():
                raise PdfCancelled()
            yield
        finally:
            with self._guard:
                self._active.discard(cancelled)
            _SINGLE_RENDER.release()

    def render(
        self,
        publication: Publication,
        cancelled: threading.Event,
        *,
        owner_user_id: UUID,
        prepare_assets: Callable[[], AssetBundle] | None = None,
    ) -> bytes:
        deadline = time.monotonic() + PREPARATION_SECONDS
        assets = AssetBundle()
        if prepare_assets is not None:
            assets = prepare_assets()
        elif self.assets is not None and publication.igdb_id is not None:
            assets = self.assets.prepare(
                publication.igdb_id,
                publication.canonical_sha256,
                cancelled,
                owner_user_id=owner_user_id,
            )
        if cancelled.is_set() or self._closed.is_set():
            raise PdfCancelled()
        remaining = min(self.render_seconds, deadline - time.monotonic())
        if remaining <= 0:
            raise PdfUnavailable()
        return isolated_render(publication, assets, cancelled, timeout=remaining)


def isolated_render(
    publication: Publication,
    assets: AssetBundle,
    cancelled: threading.Event,
    *,
    timeout: float = RENDER_SECONDS,
) -> bytes:
    if (
        type(timeout) not in (int, float)
        or not 0 < timeout <= MAX_RENDER_SECONDS
        or cancelled.is_set()
    ):
        raise PdfCancelled()
    value = RenderInput(
        publication=publication,
        images=tuple(
            EncodedImage(
                data=base64.b64encode(image.data).decode("ascii"),
                provenance=image.provenance,
            )
            for image in assets.images
        ),
        asset_status=assets.status,
    )
    payload = value.model_dump_json().encode("utf-8")
    # No ambient API keys, credentials, provider configuration or Python paths.
    environment = {
        key: os.environ[key]
        for key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")
        if key in os.environ
    }
    creation_flags = 0
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW
    process = subprocess.Popen(
        [sys.executable, "-I", "-m", "game_market_intel.publication.worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=environment,
        close_fds=True,
        creationflags=creation_flags,
    )
    deadline = time.monotonic() + timeout
    sent = False
    try:
        while True:
            if cancelled.is_set():
                raise PdfCancelled()
            if time.monotonic() >= deadline:
                raise PdfUnavailable()
            try:
                output, _ = process.communicate(
                    input=None if sent else payload,
                    timeout=0.05,
                )
                break
            except subprocess.TimeoutExpired:
                sent = True
        if cancelled.is_set():
            raise PdfCancelled()
        if process.returncode == 20:
            from game_market_intel.publication.model import PublicationLimit

            raise PublicationLimit()
        if process.returncode or not output.startswith(b"%PDF-"):
            raise PdfUnavailable()
        if len(output) > MAX_PDF_BYTES:
            raise PdfUnavailable()
        return output
    finally:
        if process.poll() is None:
            if sys.platform == "win32":
                # Windows venv python.exe is a launcher with a worker descendant.
                # Kill only this owned PID tree, never processes by image name.
                from pathlib import Path

                killer = Path(os.environ["SYSTEMROOT"]) / "System32" / "taskkill.exe"
                stopped = subprocess.run(
                    [str(killer), "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=environment,
                    timeout=2,
                    check=False,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                if stopped.returncode and process.poll() is None:
                    raise PdfUnavailable()
            else:
                process.kill()
        process.communicate(timeout=2)
        for stream in (process.stdin, process.stdout):
            if stream is not None:
                stream.close()

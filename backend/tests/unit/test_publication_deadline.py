"""Finite PDF deadline configuration keeps preparation, cancellation and limits."""

import subprocess
import time
from threading import Event
from typing import Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.publication import engine
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication


@pytest.mark.parametrize("value", [0, -1, 13, 17, True, 16.0, "16", None])
def test_deadline_rejects_unsupported_engine_configuration(value: Any) -> None:
    with pytest.raises(ValueError, match="PDF render deadline"):
        engine.PdfEngine(render_seconds=value)


@pytest.mark.parametrize("seconds", [12, 16])
@pytest.mark.parametrize("preparation_seconds", [0.0, 10.0, 23.0, 24.0])
def test_configured_render_keeps_original_whole_engine_budget(
    seconds: int, preparation_seconds: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    render = Mock(return_value=b"%PDF-synthetic")
    monkeypatch.setattr(engine, "isolated_render", render)
    publication = cast(Publication, object())
    assets = AssetBundle()
    cancelled = Event()

    def prepare() -> AssetBundle:
        now[0] += preparation_seconds
        return assets

    pdf = engine.PdfEngine(render_seconds=seconds)
    with pdf.lease(cancelled):
        if preparation_seconds >= 24:
            with pytest.raises(engine.PdfUnavailable):
                pdf.render(
                    publication,
                    cancelled,
                    owner_user_id=UUID(int=1),
                    prepare_assets=prepare,
                )
            render.assert_not_called()
        else:
            assert (
                pdf.render(
                    publication,
                    cancelled,
                    owner_user_id=UUID(int=1),
                    prepare_assets=prepare,
                )
                == b"%PDF-synthetic"
            )
            render.assert_called_once_with(
                publication,
                assets,
                cancelled,
                timeout=min(seconds, 24.0 - preparation_seconds),
            )


def test_longer_deadline_does_not_ignore_preparation_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    render = Mock()
    monkeypatch.setattr(engine, "isolated_render", render)
    cancelled = Event()

    def prepare() -> AssetBundle:
        cancelled.set()
        return AssetBundle()

    pdf = engine.PdfEngine(render_seconds=16)
    with pdf.lease(cancelled):
        with pytest.raises(engine.PdfCancelled):
            pdf.render(
                cast(Publication, object()),
                cancelled,
                owner_user_id=UUID(int=1),
                prepare_assets=prepare,
            )
    render.assert_not_called()
    with pdf.lease(Event()):
        pass


@pytest.mark.parametrize("timeout", [0, -1, 16.001, float("inf"), float("nan"), True])
def test_child_refuses_invalid_deadline_before_start(
    timeout: float,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    with pytest.raises(engine.PdfCancelled):
        engine.isolated_render(
            cast(Publication, object()),
            AssetBundle(),
            Event(),
            timeout=timeout,
        )
    spawn.assert_not_called()

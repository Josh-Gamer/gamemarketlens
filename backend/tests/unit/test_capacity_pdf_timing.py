"""Deadline telemetry follows the real render loop, including failed attempts."""

import subprocess
import sys
import time
from threading import Event
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import pytest

from game_market_intel.publication import engine
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication
from tools.verification.capacity_pdf_timing import PdfTiming


@pytest.mark.parametrize("outcome", ["returned", "deadline", "worker", "cancelled"])
def test_deadline_scope_excludes_setup_and_cleanup(outcome: str) -> None:
    clock = SimpleNamespace(value=0.0)
    timing = PdfTiming(lambda: clock.value, timeout=12.0)
    cancelled = Event()
    calls = 0
    process = SimpleNamespace(returncode=None)
    process.stdin = process.stdout = SimpleNamespace(close=lambda: None)

    def serialize() -> str:
        clock.value += 2.0
        return "{}"

    def popen(*args: Any, **kwargs: Any) -> Any:
        clock.value += 3.0
        return process

    def kill() -> None:
        process.returncode = -9

    def communicate(*args: Any, **kwargs: Any) -> tuple[bytes, None]:
        nonlocal calls
        calls += 1
        if calls == 1:
            if outcome in ("deadline", "cancelled"):
                clock.value += 12.01 if outcome == "deadline" else 1.0
                if outcome == "cancelled":
                    cancelled.set()
                raise subprocess.TimeoutExpired("synthetic", 0.05)
            clock.value += 10.94
            process.returncode = 1 if outcome == "worker" else 0
        else:
            clock.value += 0.2
        return b"%PDF-synthetic", None

    process.kill = kill
    process.communicate = communicate
    process.poll = lambda: process.returncode
    publication = cast(Publication, SimpleNamespace())
    original_time, original_process = time, subprocess
    with (
        patch.object(
            engine,
            "RenderInput",
            return_value=SimpleNamespace(model_dump_json=serialize),
        ),
        patch.object(timing.subprocess, "Popen", popen),
        patch.object(sys, "platform", "linux"),
    ):
        with timing.installed():
            if outcome == "returned":
                assert (
                    engine.isolated_render(publication, AssetBundle(), cancelled)
                    == b"%PDF-synthetic"
                )
            else:
                expected = (
                    engine.PdfCancelled
                    if outcome == "cancelled"
                    else engine.PdfUnavailable
                )
                with pytest.raises(expected):
                    engine.isolated_render(publication, AssetBundle(), cancelled)
    assert getattr(engine, "time") is original_time
    assert getattr(engine, "subprocess") is original_process
    result = timing.result(12.0, failed=outcome != "returned")
    assert result["setup_seconds"] == 5.0
    assert result["deadline_exceeded"] is (outcome == "deadline")
    assert result["timed_out_observation_is_censored"] is (outcome == "deadline")
    if outcome == "cancelled":
        assert result["guarded_wait_seconds"] is None
        assert process.returncode == -9
    else:
        assert result["guarded_wait_seconds"] == pytest.approx(
            12.01 if outcome == "deadline" else 10.94
        )
        assert result["post_wait_seconds"] == pytest.approx(0.2)
    assert calls == 2


def test_missing_deadline_clock_stays_unknown() -> None:
    timing = PdfTiming(lambda: 2.0)
    with timing.installed():
        pass
    result = timing.result(12.0, failed=True)
    assert result["setup_seconds"] is None
    assert result["guarded_wait_seconds"] is None
    assert result["child_returncode"] is None
    assert result["deadline_exceeded"] is False

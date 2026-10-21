"""PDF telemetry cannot turn failure into success or retain document contents."""

from threading import Event
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import pytest

from game_market_intel.publication import engine
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication
from tools.verification.capacity_pdf_observation import RenderSamples, observe_pdf


def test_child_samples_preserve_exited_cpu_and_distinguish_missing_io() -> None:
    children: list[SimpleNamespace] = []
    parent = SimpleNamespace(children=lambda: children)
    with patch("psutil.Process", return_value=parent):
        samples = RenderSamples()
    child = SimpleNamespace(
        pid=7,
        cpu_times=lambda: SimpleNamespace(user=2.0, system=0.5),
        memory_info=lambda: SimpleNamespace(rss=128, vms=256),
        status=lambda: "running",
    )
    children.append(child)
    samples.sample()
    children.clear()
    samples.sample()
    result = samples.result()
    assert result["read_errors"] == 0
    row = result["children"][0]
    assert row["io_unavailable_samples"] == 1
    assert row["cpu_seconds"] == 2.5 and row["peak_rss"] == 128
    assert "read_bytes" not in row and row["states"] == {"running": 1}


@pytest.mark.parametrize("failure", [False, True])
def test_observer_preserves_result_error_timeout_and_excludes_document(
    failure: bool,
) -> None:
    rows: list[dict[str, Any]] = []
    publication = cast(
        Publication,
        SimpleNamespace(
            report_language="en", model_dump_json=lambda: "private synthetic text"
        ),
    )
    assets = AssetBundle()
    cancelled = Event()
    error = engine.PdfUnavailable("private failure detail")

    def render(
        actual_publication: Publication,
        actual_assets: AssetBundle,
        actual_cancelled: Event,
        *,
        timeout: float,
    ) -> bytes:
        assert (actual_publication, actual_assets, actual_cancelled) == (
            publication,
            assets,
            cancelled,
        )
        assert timeout == 7.5
        if failure:
            raise error
        return b"%PDF-synthetic"

    with patch.object(engine, "isolated_render", render):
        with observe_pdf(
            lambda event, **fields: rows.append(dict(event=event, **fields))
        ):
            if failure:
                with pytest.raises(engine.PdfUnavailable) as caught:
                    engine.isolated_render(publication, assets, cancelled, timeout=7.5)
                assert caught.value is error
            else:
                assert (
                    engine.isolated_render(publication, assets, cancelled, timeout=7.5)
                    == b"%PDF-synthetic"
                )
        assert engine.isolated_render is render
    assert len(rows) == 1 and rows[0]["timeout_seconds"] == 7.5
    assert rows[0]["outcome"] == ("failed" if failure else "returned")
    assert "private" not in repr(rows)

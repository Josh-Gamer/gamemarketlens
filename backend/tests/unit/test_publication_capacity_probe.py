"""Measurement integrity: missing counters, simultaneous peaks and exited CPU."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import psutil  # type: ignore[import-untyped]
import pytest

from tools.verification.publication_capacity_probe import (
    CGROUP_FILES,
    ProcessSamples,
    cgroup_snapshot,
    workload,
)


def test_missing_cgroup_counters_are_unknown(tmp_path: Path) -> None:
    values = cgroup_snapshot(tmp_path)
    assert set(values) == set(CGROUP_FILES)
    assert all(value is None for value in values.values())
    (tmp_path / "memory.current").write_text("12345\n", encoding="ascii")
    (tmp_path / "memory.max").write_text("max\n", encoding="ascii")
    assert cgroup_snapshot(tmp_path)["memory.current"] == "12345"
    assert cgroup_snapshot(tmp_path)["memory.max"] == "max"
    assert cgroup_snapshot(tmp_path)["memory.peak"] is None


def test_process_peaks_are_simultaneous_and_exited_cpu_is_retained() -> None:
    state = {"parent_rss": 100, "child_rss": 200, "parent_cpu": 10.0, "child_cpu": 2.0}
    children: list[psutil.Process] = []
    child = cast(
        psutil.Process,
        SimpleNamespace(
            pid=2,
            create_time=lambda: 20.0,
            memory_info=lambda: SimpleNamespace(rss=state["child_rss"]),
            cpu_times=lambda: SimpleNamespace(user=state["child_cpu"], system=0.0),
            is_running=lambda: False,
        ),
    )
    parent = cast(
        psutil.Process,
        SimpleNamespace(
            pid=1,
            create_time=lambda: 10.0,
            memory_info=lambda: SimpleNamespace(rss=state["parent_rss"]),
            cpu_times=lambda: SimpleNamespace(user=state["parent_cpu"], system=0.0),
            children=lambda recursive: children,
        ),
    )
    probe = ProcessSamples(parent=parent)
    probe.sample()
    children.append(child)
    state["parent_cpu"] = 11.0
    probe.sample()
    children.clear()
    state["parent_rss"] = 250
    state["parent_cpu"] = 12.0
    probe.sample()
    result = probe.result()
    assert result["parent_peak_rss_bytes"] == 250
    assert result["descendants_peak_rss_bytes"] == 200
    assert result["simultaneous_tree_peak_rss_bytes"] == 300  # Not 250 + 200.
    assert result["sampled_cpu_seconds_lower_bound"] == 4.0
    assert result["observed_descendants_still_running"] == 0


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_large_language_projections_stay_bounded_and_synthetic(language: str) -> None:
    publication, assets = workload("large-" + language)
    assert publication.report_language == language
    assert len(publication.outcomes) >= 16
    assert all(len(block.text) == 4000 for block in publication.outcomes[-16:])
    assert len(assets.images) == 3
    assert all(
        item.provenance.width * item.provenance.height == 2_100_000
        for item in assets.images
    )
    assert sum(len(item.data) for item in assets.images) <= 8 * 1024 * 1024

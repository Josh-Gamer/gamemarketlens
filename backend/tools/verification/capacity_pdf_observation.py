"""Synthetic-only child resource timing; no document bytes or process arguments."""

from __future__ import annotations

import hashlib
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from threading import Event, Thread
from typing import Any
from unittest.mock import patch

import psutil  # type: ignore[import-untyped]

from game_market_intel.publication import engine
from tools.verification.capacity_pdf_timing import PdfTiming
from tools.verification.publication_capacity_probe import cgroup_snapshot


class RenderSamples:
    """Lower-bound child CPU/IO and sampled peaks; missing data stays unknown."""

    def __init__(self) -> None:
        self.parent = psutil.Process()
        self.initial = {child.pid for child in self.parent.children()}
        self.rows: dict[int, dict[str, Any]] = {}
        self.errors = 0
        self.samples = 0

    def sample(self) -> None:
        self.samples += 1
        try:
            children = self.parent.children()
        except psutil.Error:
            self.errors += 1
            return
        for child in children:
            if child.pid in self.initial:
                continue
            try:
                # This fixture starts no other children during a render. Never
                # inspect cmdline/environment or copy report input to a log.
                cpu, memory = child.cpu_times(), child.memory_info()
                row = self.rows.setdefault(
                    child.pid,
                    dict(cpu_seconds=0.0, peak_rss=0, peak_vms=0, states=Counter()),
                )
                row["cpu_seconds"] = max(row["cpu_seconds"], cpu.user + cpu.system)
                row["peak_rss"] = max(row["peak_rss"], memory.rss)
                row["peak_vms"] = max(row["peak_vms"], memory.vms)
                row["states"][child.status()] += 1
                try:
                    io = child.io_counters()
                    row["read_bytes"] = io.read_bytes
                    row["write_bytes"] = io.write_bytes
                    row["read_count"] = io.read_count
                    row["write_count"] = io.write_count
                except (psutil.Error, AttributeError):
                    row["io_unavailable_samples"] = (
                        row.get("io_unavailable_samples", 0) + 1
                    )
            except psutil.Error:
                self.errors += 1

    def result(self) -> dict[str, Any]:
        return dict(
            samples=self.samples,
            read_errors=self.errors,
            children=list(self.rows.values()),
            attribution="new children during one PDF; sampled CPU/IO lower bounds",
        )


@contextmanager
def observe_pdf(emit: Callable[..., None]) -> Iterator[None]:
    original = engine.isolated_render

    def measured(publication: Any, assets: Any, cancelled: Any, **kwargs: Any) -> Any:
        samples, stop = RenderSamples(), Event()
        samples.sample()
        before = cgroup_snapshot()
        digest = hashlib.sha256(publication.model_dump_json().encode()).hexdigest()

        def watch() -> None:
            for _ in range(600):
                if stop.wait(0.05):
                    return
                samples.sample()

        watcher = Thread(target=watch, daemon=True)
        watcher.start()
        started, outcome = time.perf_counter(), "failed"
        timing = PdfTiming(timeout=kwargs.get("timeout", engine.RENDER_SECONDS))
        error_type = None
        try:
            with timing.installed():
                result = original(publication, assets, cancelled, **kwargs)
            outcome = "returned"
            return result
        except BaseException as error:
            error_type = type(error).__name__
            raise
        finally:
            elapsed = time.perf_counter() - started
            stop.set()
            watcher.join(timeout=2)
            samples.sample()
            emit(
                "capacity_pdf_resources",
                elapsed=elapsed,
                outcome=outcome,
                error_type=error_type,
                timing=timing.result(
                    kwargs.get("timeout", engine.RENDER_SECONDS),
                    failed=outcome == "failed",
                ),
                language=publication.report_language,
                publication_sha256=digest,
                image_count=len(assets.images),
                timeout_seconds=kwargs.get("timeout", engine.RENDER_SECONDS),
                child_resources=samples.result(),
                cgroup_before=before,
                cgroup_after=cgroup_snapshot(),
            )

    with patch.object(engine, "isolated_render", measured):
        yield

"""Synthetic-only PDF resource probe; local results are not hosted capacity."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID

import psutil  # type: ignore[import-untyped]
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.model import Publication, TextBlock, from_joint
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.publication_fixtures import NOW, canonical
from tools.verification.publication_limits import large_assets, legal_maximum
from tools.verification.publication_samples import characters

CGROUP_FILES = (
    "cpu.max",
    "cpu.stat",
    "memory.max",
    "memory.current",
    "memory.peak",
    "memory.events",
)


def cgroup_snapshot(root: Path = Path("/sys/fs/cgroup")) -> dict[str, str | None]:
    """Container-root cgroup v2 counters; missing values stay unknown."""
    result: dict[str, str | None] = {}
    for name in CGROUP_FILES:
        try:
            result[name] = (root / name).read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            result[name] = None
    return result


@dataclass
class ProcessSamples:
    """Sampled RSS and CPU lower bounds, including exited observed descendants."""

    parent: psutil.Process = field(default_factory=psutil.Process)
    samples: int = 0
    errors: int = 0
    parent_peak_rss_bytes: int = 0
    descendants_peak_rss_bytes: int = 0
    simultaneous_tree_peak_rss_bytes: int = 0
    cpu_initial: dict[tuple[int, float], float] = field(default_factory=dict)
    cpu_last: dict[tuple[int, float], float] = field(default_factory=dict)
    descendants: dict[tuple[int, float], psutil.Process] = field(default_factory=dict)

    def sample(self) -> None:
        self.samples += 1
        try:
            processes = [self.parent, *self.parent.children(recursive=True)]
        except psutil.Error:
            self.errors += 1
            return
        parent_rss, children_rss = 0, 0
        for process in processes:
            try:
                key = (process.pid, process.create_time())
                rss = process.memory_info().rss
                cpu = process.cpu_times()
                value = cpu.user + cpu.system
                # The first snapshot is the baseline, even for existing children.
                self.cpu_initial.setdefault(key, value if self.samples == 1 else 0.0)
                self.cpu_last[key] = max(value, self.cpu_last.get(key, 0.0))
                if process.pid == self.parent.pid:
                    parent_rss = rss
                else:
                    children_rss += rss
                    self.descendants[key] = process
            except psutil.Error:
                self.errors += 1
        self.parent_peak_rss_bytes = max(self.parent_peak_rss_bytes, parent_rss)
        self.descendants_peak_rss_bytes = max(
            self.descendants_peak_rss_bytes, children_rss
        )
        self.simultaneous_tree_peak_rss_bytes = max(
            self.simultaneous_tree_peak_rss_bytes, parent_rss + children_rss
        )

    def result(self) -> dict[str, int | float]:
        return {
            "samples": self.samples,
            "process_read_errors": self.errors,
            "parent_peak_rss_bytes": self.parent_peak_rss_bytes,
            "descendants_peak_rss_bytes": self.descendants_peak_rss_bytes,
            "simultaneous_tree_peak_rss_bytes": self.simultaneous_tree_peak_rss_bytes,
            "sampled_cpu_seconds_lower_bound": sum(
                max(0.0, value - self.cpu_initial[key])
                for key, value in self.cpu_last.items()
            ),
            "observed_descendants": len(self.descendants),
            "observed_descendants_still_running": sum(
                process.is_running() for process in self.descendants.values()
            ),
        }


def workload(case: str) -> tuple[Publication, AssetBundle]:
    """Reuse original synthetic fixtures, never load saved reports or credentials."""
    if case == "canonical-limit":
        publication = legal_maximum()
    else:
        publication = from_joint(canonical("rich-artwork"), exported_at=NOW)
        if case != "representative":
            language = case.removeprefix("large-")
            units = {
                "en": "Synthetic measurement text. This is not research evidence. ",
                "zh-CN": "合成资源测量文本，仅用于排版负载，不是研究证据。",
                "zh-TW": "合成資源測量文字，僅用於排版負載，並非研究證據。",
            }
            unit = units[language]
            block = (unit * (4000 // len(unit) + 1))[:4000]
            value = publication.model_dump()
            value["report_language"] = language
            value["outcomes"] = (
                *publication.outcomes,
                *(TextBlock(text=block) for _ in range(16)),
            )
            publication = Publication.model_validate(value, strict=True)
    assert publication.igdb_id is not None
    return publication, large_assets(publication.igdb_id)


def run_case(
    case: str, *, cancel_after: float | None = None
) -> tuple[bytes, dict[str, Any]]:
    publication, assets = workload(case)
    cancelled, stop = threading.Event(), threading.Event()
    engine = PdfEngine()
    samples = ProcessSamples()
    samples.sample()
    before = cgroup_snapshot()
    timer = (
        threading.Timer(cancel_after, cancelled.set)
        if cancel_after is not None
        else None
    )

    def observe() -> None:
        while not stop.wait(0.01):
            samples.sample()

    watcher = threading.Thread(target=observe, daemon=True)
    watcher.start()
    started = time.perf_counter()
    data, failure = b"", None
    try:
        if timer is not None:
            timer.start()
        with engine.lease(cancelled):
            data = engine.render(
                publication,
                cancelled,
                owner_user_id=UUID(int=1),
                prepare_assets=lambda: assets,
            )
    except Exception as error:
        # Retain a safe failure receipt; no raw input or exception message.
        failure = type(error).__name__
    finally:
        engine.close()
        if timer is not None:
            timer.cancel()
            timer.join(timeout=2)
        stop.set()
        watcher.join(timeout=2)
        samples.sample()
    elapsed = time.perf_counter() - started
    result = {
        "case": case,
        "status": "failed" if failure else "rendered",
        "error_type": failure,
        "cancel_after_seconds": cancel_after,
        "elapsed_seconds": elapsed,
        "publication_characters": characters(publication.model_dump()),
        "input_sha256": hashlib.sha256(
            publication.model_dump_json().encode()
        ).hexdigest(),
        "image_bytes": [len(item.data) for item in assets.images],
        "image_pixels": [
            item.provenance.width * item.provenance.height for item in assets.images
        ],
        "resources": samples.result(),
        "cgroup_before": before,
        "cgroup_after": cgroup_snapshot(),
        "pdf_bytes": len(data),
        "pdf_sha256": hashlib.sha256(data).hexdigest() if data else None,
        "pages": len(PdfReader(io.BytesIO(data)).pages) if data else None,
    }
    return data, result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--case",
        required=True,
        choices=(
            "representative",
            "large-en",
            "large-zh-CN",
            "large-zh-TW",
            "canonical-limit",
        ),
    )
    parser.add_argument("--cancel-after", type=float)
    args = parser.parse_args()
    if not args.output.is_absolute() or args.output.exists():
        parser.error("output must be a new absolute directory")
    if args.cancel_after is not None and not 0 < args.cancel_after < 12:
        parser.error(
            "cancel-after must be > 0 and < the unchanged 12-second render budget"
        )
    backend = Path(__file__).resolve().parents[2]
    assert_canonical_offline_child_environment(os.environ, backend)
    args.output.mkdir()
    try:
        with installed_offline_cli_guards():
            attest_offline_cli_guards()
            data, result = run_case(args.case, cancel_after=args.cancel_after)
    except Exception as error:
        data = b""
        result = {
            "case": args.case,
            "status": "failed",
            "phase": "preparation_or_result_decoding",
            "error_type": type(error).__name__,
        }
    result["environment"] = {
        "system": platform.system(),
        "release": platform.release(),
        "python": platform.python_version(),
    }
    result["scope"] = (
        "Synthetic PDF rendering only; inputs prepared before timing. No HTTP, "
        "database, model latency or hosted capacity measurement. CJK cases are "
        "stress projections, "
        "not saved-report or translation acceptance. RSS samples can miss short peaks; "
        "cgroup memory.peak is lifetime, not attributable to this operation."
    )
    (args.output / "measurement.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    if data:
        (args.output / "synthetic.pdf").write_bytes(data)
    print(json.dumps(result), flush=True)
    return 1 if result["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())

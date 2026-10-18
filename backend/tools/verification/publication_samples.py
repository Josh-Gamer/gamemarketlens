"""Generate original synthetic PDFs and measure the actual isolated renderer."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import threading
import time
from pathlib import Path
from typing import Any

import psutil  # type: ignore[import-untyped]
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.engine import isolated_render
from game_market_intel.publication.model import (
    MAX_PUBLICATION_CHARACTERS,
    Publication,
    TextBlock,
)
from tools.verification.publication_fixtures import prepared


def characters(value: object) -> int:
    if isinstance(value, str):
        return len(value)
    if isinstance(value, dict):
        return sum(characters(v) for v in value.values())
    if isinstance(value, (tuple, list)):
        return sum(characters(v) for v in value)
    return 0


def maximum_projection(publication: Publication) -> Publication:
    # Saturate the renderer's independently validated complete-text budget.
    # This is a stress projection, not a claim that these are saved research facts.
    value = publication.model_dump()
    remaining = MAX_PUBLICATION_CHARACTERS - characters(value)
    blocks = list(publication.outcomes)
    unit = "Synthetic resource-limit prose with complete qualifications. "
    while remaining:
        size = min(12000, remaining)
        blocks.append(TextBlock(text=(unit * (size // len(unit) + 1))[:size]))
        remaining -= size
    value["outcomes"] = tuple(blocks)
    result = Publication.model_validate(value, strict=True)
    assert characters(result.model_dump()) == MAX_PUBLICATION_CHARACTERS
    return result


def measured(
    publication: Publication, assets: AssetBundle
) -> tuple[bytes, dict[str, Any]]:
    stop = threading.Event()
    parent = psutil.Process()
    baseline = parent.memory_info().rss
    samples: dict[str, Any] = {
        "child_peak_rss_bytes": 0,
        "parent_peak_rss_bytes": baseline,
    }

    def observe() -> None:
        while not stop.wait(0.01):
            samples["parent_peak_rss_bytes"] = max(
                samples["parent_peak_rss_bytes"], parent.memory_info().rss
            )
            resident = 0
            for child in parent.children(recursive=True):
                try:
                    resident += child.memory_info().rss
                except psutil.Error:
                    pass
            samples["child_peak_rss_bytes"] = max(
                samples["child_peak_rss_bytes"], resident
            )

    watcher = threading.Thread(target=observe, daemon=True)
    watcher.start()
    started = time.perf_counter()
    try:
        data = isolated_render(publication, assets, threading.Event())
    finally:
        stop.set()
        watcher.join(timeout=2)
    samples.update(
        elapsed_seconds=round(time.perf_counter() - started, 4),
        pdf_bytes=len(data),
        pages=len(PdfReader(io.BytesIO(data)).pages),
        sha256=hashlib.sha256(data).hexdigest(),
        publication_characters=characters(publication.model_dump()),
        parent_increment_rss_bytes=samples["parent_peak_rss_bytes"] - baseline,
    )
    return data, samples


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    assert args.output.is_absolute() and not args.output.exists()
    args.output.mkdir(parents=True)
    results: dict[str, Any] = {
        "environment": "Windows local; 10ms sampled RSS, not Linux Render SLA",
        "samples": {},
    }
    for case in ("rich-artwork", "partial-cover", "bilingual-no-image"):
        publication, assets = prepared(case)
        data, measurement = measured(publication, assets)
        (args.output / ("GameMarketLens-synthetic-" + case + ".pdf")).write_bytes(data)
        results["samples"][case] = measurement
        print(case, json.dumps(measurement), flush=True)
    publication, _ = prepared("bilingual-no-image")
    data, measurement = measured(maximum_projection(publication), AssetBundle())
    (args.output / "GameMarketLens-synthetic-full-character-budget.pdf").write_bytes(
        data
    )
    results["samples"]["full-character-budget"] = measurement
    print("full-character-budget", json.dumps(measurement), flush=True)
    (args.output / "measurements.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

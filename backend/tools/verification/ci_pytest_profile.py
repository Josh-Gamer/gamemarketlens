"""Run the ordinary pytest suite once and report where its wall time went."""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from heapq import heappush, heappushpop
from operator import itemgetter
from time import perf_counter
from typing import TYPE_CHECKING

from tools.verification.ci_pytest_cases import fingerprint

if TYPE_CHECKING:
    import pytest


class SuiteTiming:
    def __init__(self) -> None:
        self.started = perf_counter()
        self.session_started: float | None = None
        self.collection_finished: float | None = None
        self.modules: defaultdict[str, float] = defaultdict(float)
        self.slowest: list[tuple[float, str, str]] = []
        self.phases: defaultdict[str, float] = defaultdict(float)

    def pytest_sessionstart(self) -> None:
        self.session_started = perf_counter()

    def pytest_collection_finish(self) -> None:
        self.collection_finished = perf_counter()

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        module = report.nodeid.partition("::")[0]
        self.modules[module] += report.duration
        self.phases[report.when] += report.duration
        entry = (report.duration, report.when, report.nodeid)
        if len(self.slowest) < 25:
            heappush(self.slowest, entry)
        else:
            heappushpop(self.slowest, entry)

    def summary(self) -> dict[str, object]:
        ranked = sorted(self.modules.items(), key=itemgetter(1), reverse=True)
        return {
            "startup_to_session_s": interval(self.started, self.session_started),
            "session_through_collection_s": interval(
                self.session_started, self.collection_finished
            ),
            "total_s": round(perf_counter() - self.started, 3),
            "test_phases_s": {
                key: round(value, 3) for key, value in self.phases.items()
            },
            "slowest_phases_s": [
                [fingerprint(node), phase, round(duration, 3)]
                for duration, phase, node in sorted(self.slowest, reverse=True)
            ],
            "slowest_modules_s": [
                [fingerprint(module), round(seconds, 3)]
                for module, seconds in ranked[:20]
            ],
        }


def interval(start: float | None, end: float | None) -> float | None:
    return None if start is None or end is None else round(end - start, 3)


def main() -> int:
    timing = SuiteTiming()
    import pytest

    from tools.verification.ci_pytest_partition import Coverage

    plugins: list[object] = [timing]
    coverage = None
    if sha := os.environ.get("GMI_CI_SUITE_SHA"):
        coverage = Coverage(
            sha,
            os.environ.get("GMI_CI_PARTITION", ""),
            int(os.environ.get("GMI_CI_GROUP", "0")),
            current=os.environ.get("GMI_CI_CURRENT") == "true",
            push=os.environ["GITHUB_EVENT_NAME"] == "push",
        )
        plugins.append(coverage)
    result = pytest.main(sys.argv[1:], plugins=plugins)
    if result == pytest.ExitCode.OK and coverage is not None:
        coverage.finish(timing.modules)
    print("GMI pytest timing " + json.dumps(timing.summary(), sort_keys=True))
    return int(result)


if __name__ == "__main__":
    raise SystemExit(main())

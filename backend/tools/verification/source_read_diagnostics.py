"""Bounded offline timing only; no SQL parameters, bodies or persistent cache."""

from contextlib import ExitStack, contextmanager
from functools import wraps
from pathlib import Path
from sys import _getframe
from time import monotonic, thread_time
from unittest.mock import patch

from sqlalchemy.engine import Connection, Engine

from game_market_intel.api.request_diagnostics import request_reference
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.storage.postgresql.visual_admission import SavedVisualAdmission
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


@contextmanager
def observe(costs):
    def timed(label, original):
        @wraps(original)
        def call(*args, **kwargs):
            reference = request_reference()
            started, cpu = monotonic(), thread_time()
            try:
                return original(*args, **kwargs)
            finally:
                if reference and len(costs) < 5000:
                    finished, cpu_finished = monotonic(), thread_time()
                    # Frame metadata only: never load source lines or retain frames.
                    frame = _getframe(1)
                    frames = []
                    while frame is not None and len(frames) < 11:
                        frames.append(
                            (
                                frame.f_code.co_filename,
                                frame.f_lineno,
                                frame.f_code.co_name,
                            )
                        )
                        frame = frame.f_back
                    pid = None
                    if label == "sql":
                        try:
                            driver = args[0].connection.driver_connection
                            pid = driver.pgconn.backend_pid
                        except Exception:
                            pass  # Diagnostics must not change an operation outcome.
                    costs.append(
                        {
                            **reference,
                            "component": label,
                            "database_pid": pid,
                            "site": next(
                                (
                                    f"{Path(filename).name}:{line}"
                                    for filename, line, _name in frames
                                    if "site-packages" not in filename
                                ),
                                None,
                            ),
                            "started": started,
                            "wall_ms": round((finished - started) * 1000, 3),
                            "thread_cpu_ms": round((cpu_finished - cpu) * 1000, 3),
                            "callers": [
                                f"{Path(filename).name}:{line}:{name}"
                                for filename, line, name in reversed(frames)
                            ]
                            if finished - started > 0.1
                            else [],
                            "observer_ms": round((monotonic() - finished) * 1000, 3),
                        }
                    )

        return call

    with ExitStack() as scope:
        for target, name, label in (
            (Connection, "execute", "sql"),
            (Engine, "connect", "connection"),
            (StoredAutomaticReportSnapshot, "validate", "original_validation"),
            (SavedVisualAdmission, "_original", "image_original"),
            (WebPresentation, "select", "image_selection"),
        ):
            scope.enter_context(
                patch.object(target, name, timed(label, getattr(target, name)))
            )
        yield

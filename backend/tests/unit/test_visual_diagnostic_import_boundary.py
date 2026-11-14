"""Observing a failure must not load database or identity resource graphs."""

from __future__ import annotations

import os
import subprocess
import sys


def test_visual_diagnostics_do_not_load_optional_resource_modules() -> None:
    environment = {
        name: os.environ[name]
        for name in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH")
        if name in os.environ
    }
    script = """
import sys
from game_market_intel.publication.visual_diagnostics import (
    reset_visual_observer, set_visual_observer, visual_event,
)
from game_market_intel.publication.worker import RenderInput

optional = ("psycopg", "game_market_intel.authentication.password_revalidation")
assert not any(name in sys.modules for name in optional)
rows = []
token = set_visual_observer(rows.append)
try:
    visual_event("artwork_status", "failed", error=RuntimeError("PRIVATE"))
finally:
    reset_visual_observer(token)
assert rows == [{"visual_stage": "artwork_status", "visual_outcome": "failed",
                 "failure_kind": "internal"}]
assert not any(name in sys.modules for name in optional)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", script],
        env=environment,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr

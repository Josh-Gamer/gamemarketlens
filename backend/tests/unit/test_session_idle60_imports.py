"""Cold import regression for the session policy/storage dependency boundary."""

import subprocess
import sys
from pathlib import Path

import pytest

from tools.verification.offline_isolation import build_offline_child_environment

BACKEND = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    "module",
    [
        "game_market_intel.storage.auth",
        "game_market_intel.storage.postgresql.session_idle60_upgrade",
        "game_market_intel.api.bff_auth_runtime",
    ],
)
def test_cold_session_policy_imports(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", f"import {module}"],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=30,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr

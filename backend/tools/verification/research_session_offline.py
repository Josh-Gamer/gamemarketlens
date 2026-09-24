"""Canonical isolated launcher for the one task-owned R5 PostgreSQL acceptance."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import traceback
from pathlib import Path
from typing import Any

from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)

BACKEND = Path(__file__).resolve().parents[2]


def child(container: str, output: Path) -> None:
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    # Capture only the constructor needed by the explicit SDK MockTransport fixture.
    # No client is constructed before guards; public SDK/network guards stay active.
    from openai import OpenAI as InstalledSDK

    with installed_offline_cli_guards():
        attest_offline_cli_guards()
        import httpx

        from tools.verification import joint_fixtures

        def mock_only_sdk(**options: Any) -> Any:
            client = options["http_client"]
            assert isinstance(client, httpx.Client)
            assert type(client._transport) is httpx.MockTransport
            assert client.trust_env is False and not client.follow_redirects
            assert options["api_key"] == "synthetic-joint-model-key"
            assert options["max_retries"] == 0
            return InstalledSDK(**options)

        joint_fixtures.OpenAI = mock_only_sdk
        from tools.verification.research_session_postgresql import verify

        verify(container, output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        try:
            child(args.container, args.output)
        except Exception as error:
            # Preserve failure classes and repository locations, never SQL parameters.
            while error is not None:
                print("FAIL: " + type(error).__name__, flush=True)
                for frame in traceback.extract_tb(error.__traceback__):
                    path = Path(frame.filename)
                    if path.is_relative_to(BACKEND):
                        print(
                            f"{path.relative_to(BACKEND)}:{frame.lineno} {frame.name}",
                            flush=True,
                        )
                error = error.__context__
            raise SystemExit(1) from None
        return
    if not args.output.is_absolute() or args.output.exists():
        parser.error("Use a fresh absolute task-owned output directory.")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.verification.research_session_offline",
            "--child",
            "--container",
            args.container,
            "--output",
            str(args.output),
        ],
        cwd=BACKEND,
        env=build_offline_child_environment(BACKEND),
        timeout=240,
        check=False,
    )
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()

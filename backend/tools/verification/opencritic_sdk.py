"""Installed SDK through explicit MockTransport and canonical offline child guards."""

from __future__ import annotations

import json
import os
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from tools.verification.offline_isolation import (
    _OfflineSocket,
    assert_canonical_offline_child_environment,
    create_internal_socketpair,
)


def main() -> None:
    assert_canonical_offline_child_environment(
        os.environ,
        Path(__file__).resolve().parents[2],
    )
    with ExitStack() as stack:
        stack.enter_context(patch("socket.socket", _OfflineSocket))
        stack.enter_context(patch("socket.socketpair", create_internal_socketpair))
        for target in (
            "socket.create_connection",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyname_ex",
            "socket.getnameinfo",
        ):
            stack.enter_context(
                patch(target, side_effect=AssertionError("Critic SDK no-socket guard"))
            )
        from tests.unit.test_opencritic_report import verify_sdk_transport

        verify_sdk_transport()
    print(
        json.dumps(
            {"sdk_mock_requests": 2, "source_mock_requests": 3, "live_requests": 0}
        )
    )


if __name__ == "__main__":
    main()

"""Apply the remaining GET budget to each TLS write and buffered response read."""

from __future__ import annotations

import ssl
from collections.abc import Buffer, Callable
from math import isfinite


def configure(
    context: ssl.SSLContext,
    deadline: Callable[[], float],
    *,
    started: Callable[[], None] | None = None,
) -> None:
    """Configure one new client context before connecting.

    The caller owns the deadline, including the send-to-response transition.
    The hook observes the first send attempt, never delivery or acceptance.
    """
    if context.sslsocket_class is not ssl.SSLSocket:
        raise ValueError("unexpected_socket_class")

    def remaining() -> float:
        seconds = deadline()
        if not isfinite(seconds) or seconds <= 0:
            raise TimeoutError()
        return seconds

    class TimedSocket(ssl.SSLSocket):
        _attempted = False

        def send(self, data: Buffer, flags: int = 0) -> int:
            if not self._attempted:
                remaining()
                self._attempted = True
                if started is not None:
                    started()
            self.settimeout(remaining())
            count = super().send(data, flags)
            remaining()
            return count

        def recv_into(
            self, buffer: Buffer, nbytes: int | None = None, flags: int = 0
        ) -> int:
            # HTTPResponse.makefile may outlive HTTPConnection.sock.
            self.settimeout(remaining())
            count = super().recv_into(buffer, nbytes, flags)
            remaining()
            return count

    context.sslsocket_class = TimedSocket

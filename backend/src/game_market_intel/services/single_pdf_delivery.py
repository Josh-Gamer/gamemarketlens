"""Keep one confirmed file briefly for transport retries of the same submission."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock, Timer
from uuid import UUID

REPLAY_SECONDS = 30


class PdfDeliveryUnavailable(Exception):
    """This logical delivery cannot be claimed or its result has been lost."""


@dataclass(frozen=True, slots=True, repr=False)
class DeliveryFile:
    body: bytes
    sha256: str
    disposition: str
    expires: datetime


class SinglePdfDelivery:
    def __init__(self) -> None:
        self._lock = Lock()
        self._key: tuple[UUID, UUID, str] | None = None
        self._file: DeliveryFile | None = None
        self._timer: Timer | None = None
        self._expires: datetime | None = None
        self._closed = False

    def _clear(self) -> None:
        self._file = self._key = self._expires = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _expire(self, deadline: datetime) -> None:
        with self._lock:
            if self._expires == deadline:
                self._clear()

    def _limit_retention(self, deadline: datetime) -> None:
        delay = (deadline - datetime.now(UTC)).total_seconds()
        if delay <= 0:
            raise PdfDeliveryUnavailable()
        if self._expires is None or deadline < self._expires:
            if self._timer is not None:
                self._timer.cancel()
            self._expires = deadline
            self._timer = Timer(delay, self._expire, args=(deadline,))
            self._timer.daemon = True
            self._timer.start()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._clear()

    def obtain(
        self,
        key: tuple[UUID, UUID, str],
        prepare: Callable[[], DeliveryFile],
        authorize_release: Callable[[], datetime],
    ) -> DeliveryFile:
        # The database claim fences other instances, restarts and failed prepares.
        # Only the winning process can replay its actual finalized bytes.
        with self._lock:
            if self._closed or (self._file is not None and self._key != key):
                raise PdfDeliveryUnavailable()
            try:
                if self._file is None:
                    self._file = prepare()
                    self._key = key
                    self._limit_retention(self._file.expires)
                result = self._file
            except Exception:
                self._clear()
                raise

        # Revalidation can hit the database. The timer may expire independently.
        try:
            deadline = authorize_release()
            with self._lock:
                if self._file is not result or self._expires is None:
                    raise PdfDeliveryUnavailable()
                self._limit_retention(min(deadline, self._expires))
            return result
        except Exception:
            with self._lock:
                if self._file is result:
                    self._clear()
            raise

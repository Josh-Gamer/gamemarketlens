"""Closed, transport-free browser metadata for session services."""

from dataclasses import dataclass

from game_market_intel.storage.account_records import (
    ApplicationSessionBrowserFamily,
    ApplicationSessionOperatingSystemFamily,
)

_METADATA_ERROR = "Safe browser client metadata is invalid."
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)


@dataclass(frozen=True, slots=True)
class SafeBrowserClientMetadata:
    browser_family: ApplicationSessionBrowserFamily | None
    operating_system_family: ApplicationSessionOperatingSystemFamily | None

    def __post_init__(self) -> None:
        if self.browser_family is not None and (
            type(self.browser_family) is not str
            or self.browser_family not in _BROWSER_FAMILIES
        ):
            raise ValueError(_METADATA_ERROR)
        if self.operating_system_family is not None and (
            type(self.operating_system_family) is not str
            or self.operating_system_family not in _OPERATING_SYSTEM_FAMILIES
        ):
            raise ValueError(_METADATA_ERROR)

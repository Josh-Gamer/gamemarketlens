"""Bind the exact runtime identity before a standing inventory sample."""

import re

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

SERVICE_ID = "RENDER_SERVICE_ID"
INSTANCE_ID = "RENDER_INSTANCE_ID"


class InvalidIdentity(ValueError):
    """Only fixed labels may identify a rejected input."""

    def __init__(self, field: str, missing: bool) -> None:
        super().__init__("instance_binding")
        self.field = field
        self.reason = "missing" if missing else "format"


def instance_pin(service: object, build: str, boot: str, instance: object) -> str:
    """Commit to the entire identifier. A dashboard label is a separate witness."""
    for field, value, pattern in (
        ("service", service, "srv-[a-z0-9]{10,60}"),
        ("build", build, "[0-9a-f]{40}"),
        ("boot", boot, "[0-9a-f]{64}"),
        ("instance", instance, "[A-Za-z0-9_-]{3,128}"),
    ):
        if type(value) is not str or not re.fullmatch(pattern, value):
            missing = value is None or (type(value) is str and not value)
            raise InvalidIdentity(field, missing)
    return digest(["standing-instance-id-v1", service, build, boot, instance])

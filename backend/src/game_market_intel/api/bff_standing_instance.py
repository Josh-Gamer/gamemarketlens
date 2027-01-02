"""Bind the exact runtime identity before a standing inventory sample."""

import re

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest


def instance_pin(service: str, build: str, boot: str, instance: object) -> str:
    """Commit to the entire identifier. A dashboard label is a separate witness."""
    if (
        type(service) is not str
        or not re.fullmatch("srv-[a-z0-9]{10,60}", service)
        or type(build) is not str
        or not re.fullmatch("[0-9a-f]{40}", build)
        or type(boot) is not str
        or not re.fullmatch("[0-9a-f]{64}", boot)
        or type(instance) is not str
        or not re.fullmatch("[A-Za-z0-9_-]{3,128}", instance)
    ):
        raise ValueError("instance_binding")
    return digest(["standing-instance-id-v1", service, build, boot, instance])

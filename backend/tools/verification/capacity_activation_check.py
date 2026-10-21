"""Validate bounded, independently collected application activation evidence.

No network, credentials, writes or paid dispatch. Database controls/catalog ACLs
have their own readback; a tasks listing alone also works with the queue disabled.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

_FIELDS = {"GMI_BFF_PRODUCT_QUEUE_ENABLED", "GMI_BFF_PDF_RENDER_SECONDS"}


def verify_application_activation(
    value: Mapping[str, Any], *, expected_sha: str, earliest_start: datetime
) -> None:
    """Refuse incomplete/stale evidence before the operator starts a paid sample."""
    if not re.fullmatch(r"[a-f0-9]{40}", expected_sha):
        raise ValueError("An exact deployed commit is required.")
    environment = value.get("environment")
    if (
        not isinstance(environment, dict)
        or set(environment) != _FIELDS
        or environment["GMI_BFF_PRODUCT_QUEUE_ENABLED"] != "true"
        or environment["GMI_BFF_PDF_RENDER_SECONDS"] != "16"
        or type(value.get("effective_pdf_seconds")) not in {int, float}
        or value["effective_pdf_seconds"] != 16
        or value.get("code_sha") != expected_sha
        or value.get("runtime_sha") != expected_sha
        or value.get("catalog_revision") != "r6pq0070"
        or type(value.get("ready_status")) is not int
        or value["ready_status"] != 204
    ):
        raise ValueError("Application activation configuration is not verified.")
    startup, queue, tasks = (
        value.get("startup"),
        value.get("queue_start"),
        value.get("tasks"),
    )
    if not all(isinstance(row, dict) for row in (startup, queue, tasks)):
        raise ValueError("Application activation observations are missing.")
    assert isinstance(startup, dict) and isinstance(queue, dict)
    assert isinstance(tasks, dict)
    if (
        startup.get("receipt") != "r3-research-v1"
        or startup.get("event") != "startup"
        or startup.get("mode") != "joint_trial"
        or not isinstance(startup.get("boot"), str)
        or not re.fullmatch(r"[a-f0-9]{32}", startup["boot"])
        or queue.get("receipt") != "r3-research-v1"
        or queue.get("event") != "product_queue_started"
        or queue.get("boot") != startup["boot"]
        or queue.get("durable_submission") is not True
        or queue.get("worker_started") is not True
        or type(startup.get("sequence")) is not int
        or type(queue.get("sequence")) is not int
        or not 0 < startup["sequence"] < queue["sequence"]
        or tasks.get("operation") != "research_job_list"
        or tasks.get("available") is not True
        or not isinstance(tasks.get("jobs"), list)
    ):
        raise ValueError("Queue bootstrap and owned task route are not verified.")
    times = [startup.get("utc"), queue.get("utc"), value.get("observed_at")]
    if any(not isinstance(stamp, str) for stamp in times):
        raise ValueError("Activation timestamps are missing.")
    try:
        started, wired, observed = (
            datetime.fromisoformat(str(stamp)) for stamp in times
        )
        if (
            any(
                stamp.utcoffset() is None
                for stamp in (earliest_start, started, wired, observed)
            )
            or not earliest_start <= started <= wired <= observed
        ):
            raise ValueError("Activation evidence is stale or unordered.")
    except (TypeError, ValueError) as error:
        raise ValueError("Activation evidence is stale or unordered.") from error

"""Coordinate an actual Library read with a cached image in isolated PostgreSQL."""

from __future__ import annotations

import asyncio
from threading import Event, local
from typing import Any
from unittest.mock import patch

from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)


async def probe_library(
    client: Any, post: Any, headers: Any, path: str, *, candidate: bool
) -> dict[str, Any]:
    entered, release = Event(), Event()
    context = local()
    original_page = OwnedAutomaticReportHistoryService.page
    validations = 0

    def page(*args: Any, **kwargs: Any) -> Any:
        context.library = True
        try:
            return original_page(*args, **kwargs)
        finally:
            context.library = False

    def validate(*args: Any, **kwargs: Any) -> Any:
        nonlocal validations
        if getattr(context, "library", False):
            validations += 1
            entered.set()
            assert release.wait(10), "Image probe did not release Library validation."
        return validate_active_report(*args, **kwargs)

    with (
        patch.object(OwnedAutomaticReportHistoryService, "page", page),
        patch(
            "game_market_intel.storage.postgresql.report_history_repositories."
            "validate_active_report",
            validate,
        ),
        patch(
            "game_market_intel.storage.report_history_snapshot.validate_active_report",
            validate,
        ),
    ):
        listing = asyncio.create_task(client.get("/api/v1/reports", headers=headers[1]))
        try:
            assert await asyncio.to_thread(entered.wait, 10), (
                "Library did not reach canonical validation."
            )
            image = await post(path, {}, 1)
        finally:
            release.set()
            library = await listing
    assert library.status_code == 200, library.status_code
    assert image.status_code == (200 if candidate else 503), image.status_code
    assert validations > 0
    return {
        "library_status": library.status_code,
        "overlapping_cached_image_status": image.status_code,
        "library_canonical_validations": validations,
        "validation_paused_until_image_response": True,
        "injected_test_delay_not_measured_cpu_cost": True,
    }

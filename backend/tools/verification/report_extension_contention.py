"""Actual protected extension reads overlap cached artwork without owner locks."""

from __future__ import annotations

import asyncio
from threading import Event, local
from typing import Any
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


async def probe_extensions(
    admin: Any,
    owner: Any,
    client: Any,
    post: Any,
    headers: Any,
    image_path: str,
) -> list[dict[str, Any]]:
    results = []
    base = image_path.removesuffix("/presentation")
    for service, method, suffix in (
        (OwnedStrategyService, "read", "/strategy"),
        (OwnedReportTranslationService, "read_initial", "/translation"),
        (OwnedReportTranslationService, "read_language", "/translation?language=en"),
        (OwnedReportTranslationService, "revisions", "/translation?language=zh-TW"),
    ):
        entered, release = Event(), Event()
        context = local()
        selected_read = getattr(service, method)
        original_validate = StoredAutomaticReportSnapshot.validate
        validations = 0

        def read(*args: Any, **kwargs: Any) -> Any:
            context.selected = True
            try:
                return selected_read(*args, **kwargs)
            finally:
                context.selected = False

        def validate(item: StoredAutomaticReportSnapshot) -> Any:
            nonlocal validations
            if getattr(context, "selected", False):
                # Independent exclusive locks prove account/session SQL ended.
                with admin.begin() as connection:
                    for table in ("users", "application_sessions"):
                        connection.execute(
                            text(
                                "SELECT 1 FROM gmi."
                                + table
                                + " WHERE user_id=:owner FOR UPDATE NOWAIT"
                            ),
                            {"owner": owner},
                        )
                validations += 1
                entered.set()
                assert release.wait(10), "Extension validation was not released."
            return original_validate(item)

        with (
            patch.object(service, method, read),
            patch.object(StoredAutomaticReportSnapshot, "validate", validate),
        ):
            reading = asyncio.create_task(client.get(base + suffix, headers=headers[1]))
            try:
                assert await asyncio.to_thread(entered.wait, 10), (
                    method + " did not reach detached validation."
                )
                image = await post(image_path, {}, 1)
            finally:
                release.set()
                response = await reading
        assert response.status_code == image.status_code == 200, (
            method,
            response.status_code,
            image.status_code,
        )
        assert validations > 0
        results.append(
            {
                "reader": method,
                "reader_status": response.status_code,
                "overlapping_image_status": image.status_code,
                "unlocked_validations": validations,
                "validation_paused_until_image_response": True,
                "injected_coordination_not_production_timing": True,
            }
        )
    return results

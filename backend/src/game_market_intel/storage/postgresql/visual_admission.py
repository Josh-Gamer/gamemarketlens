"""Durable visual claims through the existing authenticated transaction owner."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from uuid import UUID

from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
    VisualUse,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


class SavedVisualAdmission:
    def __init__(
        self, factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork]
    ) -> None:
        self._factory = factory

    def cache(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        action: str,
        claim: UUID | None = None,
        payload: bytes | None = None,
    ) -> bytes | None:
        if not config.durable:
            return None
        with self._factory(config.owner_user_id) as transaction:
            transaction.bound_saved_visual_queries()
            original = transaction.automatic_reports.read_active(config.report_id)
            if (
                hashlib.sha256(original.report_json_bytes).hexdigest()
                != config.canonical_sha256
            ):
                return None
            result = transaction.saved_visual_cache(
                json.dumps(config.document(), separators=(",", ":")),
                use,
                action,
                claim,
                payload,
            )
            transaction.commit()
        return result

    def check(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        claim: UUID,
        *,
        consume: bool = False,
    ) -> bool:
        with self._factory(config.owner_user_id) as transaction:
            transaction.bound_saved_visual_queries()
            # Current session, owner, deletion and canonical checks. The
            # transaction and its locks end before any external request.
            original = transaction.automatic_reports.read_active(config.report_id)
            digest = hashlib.sha256(original.report_json_bytes).hexdigest()
            if digest != config.canonical_sha256:
                return False
            accepted = transaction.saved_visual_command(
                json.dumps(config.document(), separators=(",", ":")),
                use,
                claim,
                consume=consume,
            )
            transaction.commit()
        # Commit/close ambiguity raises; it never authorizes a dispatch.
        return accepted

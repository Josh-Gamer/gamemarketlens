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
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


class SavedVisualAdmission:
    def __init__(
        self, factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork]
    ) -> None:
        self._factory = factory

    def _original(
        self, owner: UUID, report: str
    ) -> tuple[StoredAutomaticReportSnapshot, OwnedAutomaticReportDetail]:
        with self._factory(owner) as transaction:
            transaction.bound_saved_visual_queries()
            snapshot = transaction.automatic_reports.read_active_snapshot(
                report, shared_read=True
            )
            transaction.rollback()
        return snapshot, snapshot.validate()

    def _matches(
        self,
        original: OwnedAutomaticReportDetail,
        config: SavedReportVisualConfiguration,
    ) -> bool:
        return (
            hashlib.sha256(original.report_json_bytes).hexdigest()
            == config.canonical_sha256
        )

    def _current(
        self,
        transaction: PostgresqlAuthenticatedPersistenceUnitOfWork,
        config: SavedReportVisualConfiguration,
    ) -> bool:
        return True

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
        snapshot, original = self._original(config.owner_user_id, config.report_id)
        if not self._matches(original, config):
            return None
        with self._factory(config.owner_user_id) as transaction:
            transaction.bound_saved_visual_queries()
            current = transaction.automatic_reports.read_active_snapshot(
                config.report_id
            )
            if not snapshot.unchanged(current) or not self._current(
                transaction, config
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

    def record_outcome(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        claim: UUID,
        state: str,
    ) -> bool:
        snapshot, original = self._original(config.owner_user_id, config.report_id)
        if not self._matches(original, config):
            return False
        with self._factory(config.owner_user_id) as transaction:
            transaction.bound_saved_visual_queries()
            current = transaction.automatic_reports.read_active_snapshot(
                config.report_id
            )
            if not snapshot.unchanged(current) or not self._current(
                transaction, config
            ):
                return False
            accepted = transaction.record_artwork_outcome(
                json.dumps(config.document(), separators=(",", ":")), use, claim, state
            )
            transaction.commit()
        return accepted

    def check(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        claim: UUID,
        *,
        consume: bool = False,
    ) -> bool:
        snapshot, original = self._original(config.owner_user_id, config.report_id)
        if not self._matches(original, config):
            return False
        with self._factory(config.owner_user_id) as transaction:
            transaction.bound_saved_visual_queries()
            # Reauthorize and compare every captured value before a claim/cache
            # command. Full validation holds no row locks; dispatch still waits
            # for a successful commit and clean transaction close.
            current = transaction.automatic_reports.read_active_snapshot(
                config.report_id
            )
            if not snapshot.unchanged(current) or not self._current(
                transaction, config
            ):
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

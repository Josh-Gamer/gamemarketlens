"""Bind automatic private image admission to the owner's validated saved bytes."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from uuid import UUID

from game_market_intel.publication.artwork_status import ArtworkStatus
from game_market_intel.publication.saved_image_read import (
    SavedImageSnapshot,
)
from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    VisualUse,
    load_visual_configuration,
)
from game_market_intel.publication.visual_identity import bound_visual_game_id
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.postgresql.visual_admission import SavedVisualAdmission
from game_market_intel.storage.report_history_records import OwnedAutomaticReportDetail
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


class PrivateVisualAdmission(SavedVisualAdmission):
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        trial: UUID,
    ) -> None:
        super().__init__(factory)
        self.trial = trial

    def configuration(
        self, owner: UUID, report: str, digest: str, game: int
    ) -> SavedReportVisualConfiguration | None:
        snapshot, original = self._original(owner, report)
        value = JointReportExport.model_validate_json(original.report_json_bytes)
        if (
            hashlib.sha256(original.report_json_bytes).hexdigest() != digest
            or bound_visual_game_id(value) != game
        ):
            raise ValueError("Private visual saved identity is unavailable.")
        with self._factory(owner) as transaction:
            transaction.bound_saved_visual_queries()
            current = transaction.automatic_reports.read_active_snapshot(report)
            if not snapshot.unchanged(current):
                raise ValueError("Private visual saved identity changed.")
            document = transaction.private_visual_configuration(
                self.trial, report, digest, game
            )
            transaction.commit()
        if document is None:
            return None
        return load_visual_configuration({VISUAL_KEY: json.dumps(document)})

    def artwork_status(
        self, owner: UUID, report: str, digest: str, game: int, use: VisualUse
    ) -> ArtworkStatus:
        snapshot, original = self._original(owner, report)
        value = JointReportExport.model_validate_json(original.report_json_bytes)
        if (
            hashlib.sha256(original.report_json_bytes).hexdigest() != digest
            or bound_visual_game_id(value) != game
        ):
            return ArtworkStatus(state="unavailable", can_prepare=False)
        with self._factory(owner) as transaction:
            transaction.bound_saved_visual_queries()
            current = transaction.automatic_reports.read_active_snapshot(
                report, shared_read=True
            )
            if not snapshot.unchanged(current):
                return ArtworkStatus(state="unavailable", can_prepare=False)
            result = transaction.read_artwork_status(
                self.trial, report, digest, game, use
            )
            transaction.rollback()
        return ArtworkStatus.model_validate(result)

    def saved_reader(
        self,
        owner: UUID,
        report: str,
        digest: str,
        game: int,
        use: VisualUse,
    ) -> tuple[Callable[[bool], SavedImageSnapshot], Callable[[], None]]:
        # One request only. No connection or authority is retained. Every read
        # reauthorizes and compares all freshly captured original fields.
        captured: StoredAutomaticReportSnapshot | None = None

        def clear() -> None:
            nonlocal captured
            captured = None

        def read(check: bool) -> SavedImageSnapshot:
            nonlocal captured
            if not check:
                clear()
            snapshot = captured
            try:
                with self._factory(owner) as transaction:
                    transaction.bound_saved_visual_queries()
                    current = transaction.automatic_reports.read_active_snapshot(
                        report, shared_read=True
                    )
                    if snapshot is not None and not snapshot.unchanged(current):
                        clear()
                        return SavedImageSnapshot("changed")
                    result = transaction.read_saved_image(
                        self.trial, report, digest, game, use, check
                    )
                    transaction.rollback()
                if snapshot is None:
                    # Capture original and permitted cache in one short transaction.
                    # Validate detached bytes only after rollback and clean close;
                    # neither the raw cache nor a partial witness is released.
                    original = current.validate()
                    value = JointReportExport.model_validate_json(
                        original.report_json_bytes
                    )
                    if (
                        hashlib.sha256(original.report_json_bytes).hexdigest() != digest
                        or bound_visual_game_id(value) != game
                    ):
                        clear()
                        return SavedImageSnapshot("changed")
                    snapshot = current
                parsed = SavedImageSnapshot.parse(result, check=check)
                captured = snapshot if parsed.state == "available" else None
                return parsed
            except BaseException:
                clear()
                raise

        return read, clear

    def _matches(
        self,
        original: OwnedAutomaticReportDetail,
        config: SavedReportVisualConfiguration,
    ) -> bool:
        if not super()._matches(original, config):
            return False
        value = JointReportExport.model_validate_json(original.report_json_bytes)
        return bound_visual_game_id(value) == config.game_id

    def _current(
        self,
        transaction: PostgresqlAuthenticatedPersistenceUnitOfWork,
        config: SavedReportVisualConfiguration,
    ) -> bool:
        # Membership/configuration and cache/claim checks share one short,
        # freshly authorized transaction; no duplicate full-report validation.
        document = transaction.private_visual_configuration(
            self.trial, config.report_id, config.canonical_sha256, config.game_id
        )
        return (
            document is not None
            and load_visual_configuration({VISUAL_KEY: json.dumps(document)}) == config
        )

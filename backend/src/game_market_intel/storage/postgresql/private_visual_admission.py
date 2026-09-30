"""Bind automatic private image admission to the owner's validated saved bytes."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from uuid import UUID

from game_market_intel.publication.visual_configuration import (
    VISUAL_KEY,
    SavedReportVisualConfiguration,
    VisualUse,
    load_visual_configuration,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.postgresql.visual_admission import SavedVisualAdmission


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
        with self._factory(owner) as transaction:
            transaction.bound_saved_visual_queries()
            original = transaction.automatic_reports.read_active(report)
            value = JointReportExport.model_validate_json(original.report_json_bytes)
            if (
                hashlib.sha256(original.report_json_bytes).hexdigest() != digest
                or value.report.research_object.canonical_source != "IGDB"
                or value.report.research_object.canonical_source_id != str(game)
            ):
                raise ValueError("Private visual saved identity is unavailable.")
            document = transaction.private_visual_configuration(
                self.trial, report, digest, game
            )
            transaction.commit()
        if document is None:
            return None
        return load_visual_configuration({VISUAL_KEY: json.dumps(document)})

    def current(self, config: SavedReportVisualConfiguration) -> bool:
        return (
            self.configuration(
                config.owner_user_id,
                config.report_id,
                config.canonical_sha256,
                config.game_id,
            )
            == config
        )

    def check(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        claim: UUID,
        *,
        consume: bool = False,
    ) -> bool:
        return self.current(config) and super().check(
            config, use, claim, consume=consume
        )

    def cache(
        self,
        config: SavedReportVisualConfiguration,
        use: VisualUse,
        action: str,
        claim: UUID | None = None,
        payload: bytes | None = None,
    ) -> bytes | None:
        if not self.current(config):
            return None
        return super().cache(config, use, action, claim, payload)

"""Short durable checks for prepared artwork; no transaction spans image IO."""

from collections.abc import Callable
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointIdentityManifest
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


class PreparedVisualAdmission:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        trial: UUID,
    ) -> None:
        self._factory, self.trial = factory, trial

    def check(
        self,
        owner: UUID,
        manifest: JointIdentityManifest,
        game: int,
        claim: UUID,
        *,
        consume: bool = False,
    ) -> bool:
        with self._factory(owner) as transaction:
            accepted = transaction.prepared_visual_command(
                self.trial,
                manifest.manifest_id,
                manifest.scope.sha256,
                game,
                claim,
                consume=consume,
            )
            transaction.commit()
        return accepted

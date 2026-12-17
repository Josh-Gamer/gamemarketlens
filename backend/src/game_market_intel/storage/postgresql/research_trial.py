"""Short owner-authorized trial transactions; no transaction spans provider IO."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from time import sleep
from typing import TYPE_CHECKING, Any, Literal, Protocol
from uuid import UUID, uuid4, uuid5

from pydantic import Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.joint_selection import (
    JointSelection,
    SelectedNeutralResearchRequest,
)
from game_market_intel.research_reports.trial_policy import ResearchTrialWindow
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.postgresql.joint_registry import Provider
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.source_queue import bind_source_turn

if TYPE_CHECKING:
    from game_market_intel.research_reports.trial_policy import (
        ResearchTrialConfiguration,
    )
    from game_market_intel.storage.postgresql.unit_of_work import (
        PostgresqlAuthenticatedPersistenceUnitOfWork,
    )


def selection_manifest(parent: UUID) -> UUID:
    """One manifest per standing preparation, independent of the selected revision."""
    if type(parent) is not UUID or not parent.int:
        raise JointStop("identity_admission")
    return uuid5(parent, "standing-identity-v1/manifest")


class TrialPermissions(Closed):
    """Available source grants for this trial."""

    outcome: Literal["available"]
    use_versions: tuple[TrialSourceUse, ...] = Field(min_length=1, max_length=6)
    retention_until: datetime | None
    providers: tuple[Provider, ...] = Field(min_length=1, max_length=5)
    canonical_sources: tuple[Literal["IGDB", "Wikidata", "Steam"], ...] = ("IGDB",)


class PostgresqlResearchTrialRepository:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def command(
        self,
        trial: UUID,
        kind: Literal["window", "manifest", "discovery"],
        action: str,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        self._active()
        if kind == "discovery" and action == "permit":
            bind_source_turn(self._session, self._owner)
        sql = {
            "window": "SELECT gmi.research_trial_window(:owner,:trial,:action)",
            "manifest": "SELECT gmi.research_trial_manifest("
            ":owner,:trial,:action,CAST(:document AS jsonb))",
            "discovery": "SELECT gmi.research_trial_discovery_command("
            ":owner,:trial,:operation,:action,:permit,:key,:bytes,:failed)",
        }[kind]
        result = self._session.execute(
            text(sql),
            {"owner": self._owner, "trial": trial, "action": action, **values},
        ).scalar_one()
        if type(result) is not dict:
            raise JointStop("internal_contract")
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        if result == {"outcome": "quota_exhausted"}:
            raise JointStop("quota_exhausted")
        if result == {"outcome": "dispatch_unknown"}:
            raise JointStop("dispatch_unknown")
        return result


class TrialUnitOfWork(Protocol):
    @property
    def research_trial(self) -> PostgresqlResearchTrialRepository: ...
    def __enter__(self) -> TrialUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class ResearchTrialAdmission:
    def __init__(
        self,
        factory: Callable[[UUID], TrialUnitOfWork],
        trial: UUID,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        wait: Callable[[float], None] = sleep,
    ) -> None:
        self._factory, self.trial, self._clock = factory, trial, clock
        self._wait = wait

    def command(
        self,
        owner: UUID,
        kind: Literal["window", "manifest", "discovery"],
        action: str,
        values: dict[str, Any],
        *,
        completion: bool = False,
    ) -> dict[str, Any]:
        committing = False
        try:
            with completion_scope(completion), self._factory(owner) as uow:
                result = uow.research_trial.command(self.trial, kind, action, values)
                committing = True
                uow.commit()
            return result
        except (JointStop, SessionAuthorizationRequired):
            raise
        except Exception:
            raise JointStop(
                "dispatch_unknown" if committing else "internal_contract"
            ) from None

    def window(self, owner: UUID, *, start: bool = False) -> ResearchTrialWindow:
        result = self.command(owner, "window", "start" if start else "read", {})
        return self._window_value(owner, result)

    def _window_value(self, owner: UUID, result: dict[str, Any]) -> ResearchTrialWindow:
        if result.get("outcome") != "available":
            raise JointStop("deadline")
        window = ResearchTrialWindow.model_validate_json(json.dumps(result["window"]))
        now = self._clock()
        early = (window.starts_at - now).total_seconds()
        # A private receipt starts at database now. Wait once for a small clock
        # lead; never shift its timestamps, extend expiry or relax require_active.
        # Larger drift, a frozen clock and future finite trials remain closed.
        if (
            window.private_access
            and window.owner_user_id == owner
            and window.trial_id == self.trial
            and not window.closed
            and 0 < early <= 0.1
        ):
            self._wait(early)
            now = self._clock()
        window.require_active(owner, now)
        if window.trial_id != self.trial:
            raise JointStop("internal_contract")
        return window

    def revision(self, owner: UUID) -> int:
        result = self.command(owner, "window", "revision", {})
        revision = result.get("revision")
        if (
            result.get("outcome") != "allocated"
            or type(revision) is not int
            or revision < 1
        ):
            raise JointStop("identity_admission")
        return revision

    def permissions(self, owner: UUID) -> TrialPermissions:
        result = self.command(owner, "manifest", "permissions", {"document": "{}"})
        return TrialPermissions.model_validate_json(json.dumps(result))

    def prepare(
        self, owner: UUID, scope: JointScope, *, standing_parent: UUID | None = None
    ) -> UUID:
        identity = (
            selection_manifest(standing_parent)
            if standing_parent is not None
            else uuid4()
        )
        document = {
            "manifest_id": str(identity),
            "scope": scope.model_dump(mode="json"),
            "scope_sha256": scope.sha256,
            "revision": scope.research_object.revision,
        }
        result = self.command(
            owner, "manifest", "prepare", {"document": json.dumps(document)}
        )
        if result != {"outcome": "prepared", "manifest_id": str(identity)}:
            raise JointStop("identity_admission")
        return identity

    def manifest(
        self,
        owner: UUID,
        *,
        revision: int,
        igdb_id: int,
        selected_title: str,
    ) -> JointIdentityManifest:
        return self._manifest(
            owner,
            {
                "revision": revision,
                "igdb_id": igdb_id,
                "selected_title": selected_title,
            },
        )

    def manifest_selection(
        self, owner: UUID, selected: JointSelection
    ) -> JointIdentityManifest:
        return self._manifest(owner, self._selection_document(selected))

    @staticmethod
    def _selection_document(selected: JointSelection) -> dict[str, object]:
        if isinstance(selected, SelectedNeutralResearchRequest):
            return {
                "revision": selected.research_object_revision,
                "canonical_source": selected.canonical_source,
                "canonical_source_id": selected.canonical_source_id,
                "selected_title": selected.selected_title,
            }
        return {
            "revision": selected.research_object_revision,
            "igdb_id": selected.igdb_id,
            "selected_title": selected.selected_title,
        }

    def selection_in(
        self,
        uow: PostgresqlAuthenticatedPersistenceUnitOfWork,
        owner: UUID,
        selected: JointSelection,
        configuration: ResearchTrialConfiguration,
    ) -> JointIdentityManifest:
        """Validate through the same SQL and parsers in one short transaction.

        The caller owns commit/rollback and must release trial locks before quote
        compilation. No provider IO or cross-transaction cache is allowed here.
        """
        if uow.owner_user_id != owner:
            raise JointStop("identity_admission")
        window = self._window_value(
            owner, uow.research_trial.command(self.trial, "window", "read", {})
        )
        window.require_configuration(configuration)
        if (
            isinstance(selected, SelectedNeutralResearchRequest)
            and not window.private_access
        ):
            raise JointStop("identity_admission")
        result = uow.research_trial.command(
            self.trial,
            "manifest",
            "read",
            {"document": json.dumps(self._selection_document(selected))},
        )
        return self._manifest_value(result)

    def _manifest(
        self, owner: UUID, document: dict[str, object]
    ) -> JointIdentityManifest:
        result = self.command(
            owner, "manifest", "read", {"document": json.dumps(document)}
        )
        return self._manifest_value(result)

    def _manifest_value(self, result: dict[str, Any]) -> JointIdentityManifest:
        if result.get("outcome") != "available":
            raise JointStop("identity_admission")
        manifest = JointIdentityManifest.model_validate_json(
            json.dumps(result["manifest"])
        )
        now = self._clock()
        if result.get("private_access") is True:
            # Expired identity may only run through the existing fresh-source
            # verification and renewal gate. Membership never verifies identity.
            if manifest.revoked or manifest.verified_at > now:
                raise JointStop("identity_admission")
        else:
            manifest.require_current(now)
        return manifest

    def discovery(
        self,
        owner: UUID,
        operation: UUID,
        action: str,
        *,
        permit: UUID | None = None,
        key: str | None = None,
        maximum_bytes: int | None = None,
        failed: bool | None = None,
    ) -> dict[str, Any]:
        return self.command(
            owner,
            "discovery",
            action,
            {
                "operation": operation,
                "permit": permit,
                "key": key,
                "bytes": maximum_bytes,
                "failed": failed,
            },
            completion=action in {"observe", "finish", "close"} or key == "revoke",
        )

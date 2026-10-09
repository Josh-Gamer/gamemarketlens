"""Confirmed durable source occupations before HTTP, using the owning UoW."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import JointStop, Stream
from game_market_intel.research_reports.joint_report import JointOperationMetadata
from game_market_intel.storage.postgresql.joint_registry import (
    JointRegistryRead,
    read_joint_registry,
)
from game_market_intel.storage.postgresql.source_queue import bind_source_turn


def authorize_joint_publication(
    session: Session,
    owner: UUID,
    metadata: JointOperationMetadata,
    active: Callable[[], None],
) -> None:
    result = PostgresqlJointSourceRepository(session, owner, active).command(
        {
            "run": metadata.run_id,
            "action": "publish",
            "manifest": metadata.manifest_id,
            "scope": metadata.scope_sha256,
            "grant": None,
            "permit": None,
            "stream": None,
            "key": None,
            "bytes": None,
        }
    )
    if result != {"outcome": "publication_ready"}:
        raise JointStop("publication")


class PostgresqlJointSourceRepository:
    def __init__(
        self,
        session: Session,
        owner: UUID,
        active: Callable[[], None],
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def registry(self, manifest: UUID, scope: str) -> JointRegistryRead:
        return read_joint_registry(
            self._session,
            self._owner,
            manifest,
            scope,
            self._active,
        )

    def command(self, values: dict[str, Any]) -> dict[str, Any]:
        self._active()
        if values.get("action") in {"source", "permit"}:
            bind_source_turn(self._session, self._owner)
        result = self._session.execute(
            text(
                "SELECT gmi.joint_source_command(:owner,:run,:action,:manifest,:scope,"
                ":grant,:permit,:stream,:key,:bytes)"
            ),
            {"owner": self._owner, **values},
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


class JointUnitOfWork(Protocol):
    @property
    def joint_sources(self) -> PostgresqlJointSourceRepository: ...
    def __enter__(self) -> JointUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


@dataclass(frozen=True, repr=False)
class JointRun:
    owner: UUID
    run_id: UUID
    manifest_id: UUID
    scope_sha256: str


class JointSourceAdmission:
    def __init__(self, factory: Callable[[UUID], JointUnitOfWork]) -> None:
        self._factory = factory

    def registry(self, owner: UUID, manifest: UUID, scope: str) -> JointRegistryRead:
        try:
            with self._factory(owner) as uow:
                return uow.joint_sources.registry(manifest, scope)
        except (SessionAuthorizationRequired, JointStop):
            raise
        except Exception:
            raise JointStop("identity_admission") from None

    def command(
        self,
        run: JointRun,
        action: str,
        *,
        grant: UUID | None = None,
        permit: UUID | None = None,
        stream: Stream | None = None,
        key: str | None = None,
        maximum_bytes: int | None = None,
    ) -> dict[str, Any]:
        from game_market_intel.authentication.password_revalidation_scope import (
            completion_scope,
        )

        commit_started = False
        try:
            with (
                completion_scope(
                    action in {"close", "observe", "finish"}
                    or (action == "permit" and stream == "igdb" and key == "revoke")
                ),
                self._factory(run.owner) as uow,
            ):
                result = uow.joint_sources.command(
                    {
                        "run": run.run_id,
                        "action": action,
                        "manifest": run.manifest_id,
                        "scope": run.scope_sha256,
                        "grant": grant,
                        "permit": permit,
                        "stream": stream,
                        "key": key,
                        "bytes": maximum_bytes,
                    }
                )
                commit_started = True
                uow.commit()
            return result
        except (SessionAuthorizationRequired, JointStop):
            raise
        except Exception:
            # Infrastructure/commit errors are terminal, never ordinary missing.
            # Occupations are never retried/refunded, even when commit is unknown.
            raise JointStop(
                "dispatch_unknown" if commit_started else "internal_contract"
            ) from None

    def permit(
        self,
        run: JointRun,
        grant: UUID,
        stream: Stream,
        key: str,
        maximum_bytes: int,
    ) -> tuple[UUID, int]:
        permit = uuid4()
        result = self.command(
            run,
            "permit",
            grant=grant,
            permit=permit,
            stream=stream,
            key=key,
            maximum_bytes=maximum_bytes,
        )
        if (
            result.get("outcome") != "permitted"
            or type(result.get("remaining_requests")) is not int
            or result["remaining_requests"] < 0
        ):
            raise JointStop("dispatch_unknown")
        return permit, result["remaining_requests"]

"""One task, one readiness signal and one receiving product.

Notifications have no authority. PostgreSQL verifies the witness for the
same login and parent at claim. No listener outlives the pre-admission wait.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import timedelta
from hashlib import sha256
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveData
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed

from . import bff_standing_name as names
from .bff_provider_query import GameRead
from .bff_search_admission import Key
from .bff_standing_exchange import Job, Submitted
from .bff_standing_result import NameResult
from .bff_trial_identity import IGDB_SOURCE_SECONDS


def channel(scope: str, parent: UUID) -> str:
    """Private identifiers and the query never appear on the notification bus."""
    if not parent.int:
        raise Unconfirmed()
    return "gml_" + digest(["standing-wake-v1", scope, str(parent)])[:56]


@dataclass(slots=True, repr=False)
class Handoff:
    task: Submitted
    observation: str | None = None

    def capture(self, key: Key | GameRead, raw: str) -> None:
        job = self.task.job
        item = names.Observation.model_validate_json(raw)
        proof = current_authorization()
        if proof is None or proof.session != job.session:
            raise Unconfirmed()
        if isinstance(key, Key):
            if key.proof is not proof:
                raise Unconfirmed()
            lane, intent = "name", key.name
        elif key.purpose == "profile" and key.owner == proof.owner:
            lane, intent = "profile", key.rights
        else:
            raise Unconfirmed()
        if (
            self.observation is not None
            or key != job.request
            or item.ordinal != self.task.ordinal
            or item.intent != intent
            or item.window != job.source.window
            or item.lane != lane
            or item.evidence.manifest.order.deadline > job.deadline
            or names._now() + timedelta(seconds=IGDB_SOURCE_SECONDS)
            >= item.evidence.manifest.order.deadline
            or job.current() is not True
        ):
            raise Unconfirmed()
        self.observation = sha256(raw.encode()).hexdigest()

    def finish(self, data: GameIdentityMatchResolveData) -> None:
        if self.observation is None:
            raise Unconfirmed()
        self.task.receive(self.observation, NameResult.from_matches(data))


def await_offer(job: Job, remaining: Callable[[], float]) -> Handoff:
    """Wait off the event loop, without a transaction, scheduler turn or draw."""
    try:
        # Disabled web factories must not load a database driver or its metadata.
        from psycopg import Connection, sql

        _, args = job._bindings()
        parent = args["parent"]
        if not isinstance(parent, UUID):
            raise Unconfirmed()
        signal = channel(job.source.window.permission, parent)
        # Preserve the IGDB lifecycle within both the monotonic search budget
        # and the earlier login, parent, order and task cutoffs.
        reserve = timedelta(seconds=IGDB_SOURCE_SECONDS)

        def enough() -> bool:
            return (
                job.current() is True
                and job.source.active() is True
                and remaining() > reserve.total_seconds()
                and names._now() + reserve < job.deadline
            )

        if not enough():
            raise Unconfirmed()
        with job.source.controller.engine.connect() as listener:
            peer = listener.connection.driver_connection
            listener.detach()
            if not isinstance(peer, Connection) or listener.in_transaction():
                raise Unconfirmed()
            with listener.begin():
                with peer.cursor() as cursor:
                    cursor.execute(sql.SQL("LISTEN {}").format(sql.Identifier(signal)))
            if listener.in_transaction() or not enough():
                raise Unconfirmed()
            ticket = job.submit()
            while enough():
                with closing(peer.notifies(timeout=0.25, stop_after=1)) as notices:
                    wake = next(notices, None)
                if wake is not None:
                    if wake.channel != signal or wake.payload or not enough():
                        raise Unconfirmed()
                    return Handoff(ticket)
    except Exception:
        pass
    raise Unconfirmed()

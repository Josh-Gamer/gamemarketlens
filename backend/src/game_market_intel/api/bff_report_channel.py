"""Digest-only handoff for an existing report turn. No supplier authority here."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT

from .bff_provider_query import GameRead, Projection

if TYPE_CHECKING:
    from .bff_provider_window import Discovery


class Task(Frozen):
    """A commitment, never a login identifier, game query or session proof."""

    key: Hash

    @classmethod
    def bind(
        cls,
        source: Discovery,
        item: GameRead,
        session: UUID,
        now: datetime,
    ) -> Task:
        auth = current_authorization()
        host, window = source.controller, source.window
        turn = item.report_turn()
        if (
            host.contract != CONTRACT
            or auth is None
            or auth.owner != item.owner
            or auth.session != session
            or not session.int
            or turn is None
            or item.trial != host.trial
            or item.until > auth.admission_deadline
            or not window.starts <= now < min(window.ends, item.until)
            or window.names
            or item.purpose not in window.uses
            or not window.permits_target(item)
            or item.slot != (0 if item.purpose == "ordinary" else item.game)
            or not source.active()
            or GameRead.model_validate_json(item.model_dump_json()) != item
        ):
            raise Unconfirmed()
        return cls(
            key=task_key(
                window.permission,
                host.build,
                item.owner,
                item.trial,
                sha256(str(session).encode("ascii")).hexdigest(),
                item.parent,
                turn,
                item.request,
                item.key,
            )
        )


def task_key(
    permission: str,
    build: str,
    owner: UUID,
    trial: UUID,
    session_pin: str,
    parent: UUID,
    turn: UUID,
    request: UUID,
    binding: str,
) -> str:
    # Reconstructible from the original product claim and deployment. The
    # binding commits to the original grant, use, target, cutoff and byte cap.
    return digest(
        [
            "report-task-v1",
            permission,
            build,
            str(owner),
            str(trial),
            session_pin,
            str(parent),
            str(turn),
            str(request),
            binding,
        ]
    )


class Notice(Frozen):
    task: Task
    observation: Hash


class Received(Frozen):
    notice: Notice
    proof: Hash

    @property
    def key(self) -> str:
        return digest(["report-received-v1", self.model_dump(mode="json")])


@dataclass(frozen=True, repr=False)
class Channel:
    """Server-side queue ports. Neither callback may mint or claim a permit."""

    announce: Callable[[Task], Notice]
    record: Callable[[Received], str]

    def start(self, task: Task) -> Notice:
        try:
            note = self.announce(task)
            if (
                type(note) is Notice
                and note.task == task
                and note.observation != "0" * 64
                and Notice.model_validate_json(note.model_dump_json()) == note
            ):
                return note
        except Exception:
            pass
        # Even a callback named like a pre-claim skip is not a SQL refusal.
        raise Unconfirmed()

    def receive(
        self,
        note: Notice,
        pin: str,
        item: GameRead,
        projection: Projection,
    ) -> None:
        try:
            if (
                isinstance(projection, ProjectedIgdbGameProfile)
                and projection.source_game_id == item.game
            ):
                operation = digest(["provider-draw-v1", pin, str(item.request)])
                event = Received(notice=note, proof=item.receipt(operation, projection))
                expected = event.key
                ack = self.record(event)
                if type(ack) is str and ack == expected == event.key:
                    return
        except Exception:
            pass
        # Host may have spent all four permits. Never release the parent here.
        raise Unconfirmed()

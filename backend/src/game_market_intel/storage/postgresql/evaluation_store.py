"""Parameter-only calls on an existing authenticated unit of work.

No connection factory, operation selection by the end user or transaction
retry. Only the reviewed typed functions can be invoked. Never surface
database errors, parameters or private snapshot data in a product response.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.storage.postgresql import (
    comparison_delivery,
    evaluation_panel_intent,
    evaluation_panel_relay,
    evaluation_panel_start,
    evaluation_sealed_sources,
)
from game_market_intel.storage.postgresql.evaluation_cited import TYPES
from game_market_intel.storage.postgresql.evaluation_gateway import _ROUTES
from game_market_intel.storage.postgresql.evaluation_source_review import (
    ROUTES as SOURCE_REVIEWS,
)
from game_market_intel.storage.postgresql.evaluation_supply import (
    ROUTES,
)
from game_market_intel.storage.postgresql.source_checkpoint import (
    ROUTES as PROJECTIONS,
)
from game_market_intel.storage.postgresql.source_queue import bind_source_turn


@dataclass(frozen=True, repr=False)
class Scope:
    owner: UUID
    study: UUID
    seal: str
    release: str


type Method = Literal[
    "stage",
    "register",
    "enter",
    "authorized",
    "attested",
    "delivery",
    "claim",
    "renew",
    "turn",
    "supply",
    "source_result",
    "source_trace",
    "source_save",
    "source_review",
    "comparison_accept",
    "comparison_progress",
    "comparison_resume",
    "panel_accept",
    "panel_launch",
    "panel_pending",
    "panel_failure",
    "panel_launch_claim",
    "panel_status",
    "propose_sources",
    "source_read",
    "checkpoint",
    "prepare",
    "contact",
    "confirm",
    "seen",
    "matches",
    "complete",
    "release",
]
type Frame = tuple[str, int, int, dict[str, object], bytes | None]
type ReceiptFrame = tuple[str, int, int, dict[str, object], str | None]


def _query(name: str, types: tuple[str, ...]) -> str:
    params = ",".join(f"CAST(:a{i} AS {field})" for i, field in enumerate(types))
    return f"SELECT * FROM gmi.study_{name}({params})"


_SCOPE = ("uuid", "uuid", "text", "text")
_FIELDS = {
    **{
        route.name: (*_SCOPE, *(pair.split()[1] for pair in route.fields.split(",")))
        for route in (
            *_ROUTES,
            *ROUTES,
            *PROJECTIONS,
            *SOURCE_REVIEWS,
            *comparison_delivery.ROUTES,
            *evaluation_panel_start.ROUTES,
            *evaluation_panel_intent.ROUTES,
            evaluation_panel_relay.ROUTE,
        )
    },
    "stage": (*_SCOPE, "uuid", "text", "text", "text", "bytea"),
}
_SQL = {name: text(_query(name, args)) for name, args in _FIELDS.items()}
_SNAPSHOT = text(_query("snapshot", _SCOPE))
_PANEL_PHASE = text(
    _query(
        "panel_phase",
        (
            *_SCOPE,
            "uuid",
            "text",
            "text",
            "timestamptz",
            "uuid",
            "text",
            "timestamptz",
            "text",
            "text",
            "text",
            "text",
            "jsonb",
        ),
    )
)
_PANEL_PREVIEW = text(
    _query("panel_preview", (*_SCOPE, "uuid", "text", "text", "text", "boolean"))
)
_PANEL_RESEARCH = text(
    _query("panel_research", (*_SCOPE, "uuid", "text", "text", "text", "boolean"))
)
_SEALED_FRAMES = text(
    _query("sealed_frames", (*_SCOPE, "uuid", "text", "text", "text", "boolean"))
)
_REFERENCE = text(_query("reference", (*_SCOPE, "uuid", "text", "text")))
_CITED = text(_query("cited", (*_SCOPE, *TYPES)))
_RETAINED = text(_query("retained", (*_SCOPE, *TYPES)))
_REVIEWED = text(_query("reviewed", (*_SCOPE, *TYPES)))
_KEY_ORDER = text(_query("key_order", (*_SCOPE, *TYPES)))
_RECHECKED = text(_query("rechecked", (*_SCOPE, *TYPES)))
_SEALED = text(_query("sealed_sources", (*_SCOPE, *evaluation_sealed_sources.TYPES)))
# Verify a second observation without retransmitting report bodies, votes or
# provider response identifiers. The original authenticated gate still applies.
_RECEIPTS = text(
    "SELECT section,lane_no,item_no,info,encode(sha256(body),'hex') FROM ("
    + _query("snapshot", _SCOPE)
    + ") AS receipts"
)


class EvaluationStore:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session = session
        self._owner = owner
        self._active = active

    def _bind(self, scope: Scope) -> tuple[UUID, UUID, str, str]:
        self._active()
        if self._owner != scope.owner or not scope.owner.int or not scope.study.int:
            raise ValueError("Wrong study owner.")
        return scope.owner, scope.study, scope.seal, scope.release

    def terms(self, trial: UUID) -> tuple[bytes, bytes]:
        self._active()
        if not trial.int or not self._owner.int:
            raise ValueError("Missing study identity.")
        policy, access = self._session.execute(
            text(
                "SELECT gmi.read_uniform_research_policy(:owner),"
                "gmi.study_terms(:owner,:trial)"
            ),
            {"owner": self._owner, "trial": trial},
        ).one()
        if (
            type(policy) is not bytes
            or type(access) is not bytes
            or not 0 < len(policy) <= 65536
            or not 0 < len(access) <= 32768
        ):
            raise PermissionError("Study terms unavailable.")
        return policy, access

    def frames(self, scope: Scope) -> tuple[Frame, ...]:
        params = {f"a{i}": v for i, v in enumerate(self._bind(scope))}
        return tuple(
            (tag, lane, idx, info, body)
            for tag, lane, idx, info, body in self._session.execute(_SNAPSHOT, params)
        )

    def panel_research(
        self,
        scope: Scope,
        task: UUID,
        history: str,
        projection: str,
        ledger: str,
        *,
        bodies: bool,
        preview: bool = False,
    ) -> tuple[Frame, ...]:
        keys = (*self._bind(scope), task, history, projection, ledger, bodies)
        params = {f"a{i}": v for i, v in enumerate(keys)}
        return tuple(
            (tag, lane, idx, info, data)
            for tag, lane, idx, info, data in self._session.execute(
                _PANEL_PREVIEW if preview else _PANEL_RESEARCH, params
            )
        )

    def sealed_frames(
        self,
        scope: Scope,
        mandate: tuple[UUID, str, str, str],
        *,
        material: bool,
    ) -> tuple[Frame, ...]:
        values = (*self._bind(scope), *mandate, material)
        params = {f"a{i}": v for i, v in enumerate(values)}
        return tuple(
            (tag, lane, idx, info, body)
            for tag, lane, idx, info, body in self._session.execute(
                _SEALED_FRAMES, params
            )
        )

    def cited(
        self,
        scope: Scope,
        values: tuple[object, ...],
        *,
        retained: bool = False,
        reviewed: bool = False,
    ) -> tuple[Frame, ...]:
        """Read one authorized predecessor through its distinct leased route."""
        if retained and reviewed:
            raise ValueError("Mixed citation paths.")
        params = self._citation_params(scope, values)
        return tuple(
            (tag, lane, idx, info, body)
            for tag, lane, idx, info, body in self._session.execute(
                _REVIEWED if reviewed else _RETAINED if retained else _CITED, params
            )
        )

    def _citation_params(
        self, scope: Scope, values: tuple[object, ...]
    ) -> dict[str, object]:
        args = (*self._bind(scope), *values)
        if len(values) != len(TYPES):
            raise ValueError("Missing worker or decision.")
        return {f"a{i}": v for i, v in enumerate(args)}

    def rechecked(self, scope: Scope, values: tuple[object, ...]) -> tuple[Frame, ...]:
        """Only the covered predecessor through the last usable language edit."""
        params = self._citation_params(scope, values)
        return tuple(
            (tag, lane, idx, info, body)
            for tag, lane, idx, info, body in self._session.execute(_RECHECKED, params)
        )

    def key_order(self, scope: Scope, values: tuple[object, ...]) -> bytes:
        """Read only the independently attested review under the live lease."""
        params = self._citation_params(scope, values)
        product = self._session.execute(_KEY_ORDER, params).scalar_one()
        if type(product) is not bytes or not 0 < len(product) <= 1_048_576:
            raise PermissionError("Unavailable recovered review.")
        return product

    def sealed_sources(
        self, scope: Scope, values: tuple[object, ...]
    ) -> tuple[tuple[int, bytes], ...]:
        """Completed native groups only. No acquisition or historical access."""
        args = (*self._bind(scope), *values)
        if len(values) != len(evaluation_sealed_sources.TYPES):
            raise ValueError("Missing lease or material seal.")
        params = {f"a{i}": v for i, v in enumerate(args)}
        return tuple(
            (first, raw) for first, raw in self._session.execute(_SEALED, params)
        )

    def reference(self, scope: Scope, ticket: UUID, binding: str, head: str) -> object:
        """Fresh committed mapping only. Never read or return an original here."""
        args = (*self._bind(scope), ticket, binding, head)
        return self._session.execute(
            _REFERENCE, {f"a{i}": v for i, v in enumerate(args)}
        ).scalar_one()

    def panel_registered(
        self,
        scope: Scope,
        *,
        trial: UUID,
        order: str,
        approval: str,
        deadline: datetime,
        ticket: UUID,
        history: str,
        opens: datetime,
        preview: str,
        projection: str,
        ledger: str,
        protocol: str,
        budget: str,
    ) -> bool:
        keys = (
            *self._bind(scope),
            trial,
            order,
            approval,
            deadline,
            ticket,
            history,
            opens,
            preview,
            projection,
            ledger,
            protocol,
            budget,
        )
        value = self._session.execute(
            _PANEL_PHASE, {f"a{i}": v for i, v in enumerate(keys)}
        ).scalar_one()
        if value == "denied":
            raise PermissionError("Inactive panel enrollment.")
        if type(value) is not str or value not in ("registered", "unregistered"):
            raise ValueError("Unconfirmed panel enrollment.")
        return value == "registered"

    def receipts(self, scope: Scope) -> tuple[ReceiptFrame, ...]:
        args = self._bind(scope)
        result = self._session.execute(
            _RECEIPTS, {f"a{i}": v for i, v in enumerate(args)}
        )
        return tuple(
            (tag, lane, index, meta, proof) for tag, lane, index, meta, proof in result
        )

    def apply(self, scope: Scope, method: Method, values: tuple[object, ...]) -> object:
        args = (*self._bind(scope), *values)
        if method not in _FIELDS or len(args) != len(_FIELDS[method]):
            raise ValueError("No matching worker operation.")
        if method in ("claim", "comparison_resume", "panel_launch_claim"):
            # This transaction has one claim and no other operation. Bound
            # planning of the nested predecessor checks on a cold connection.
            # Leave the statement, lock, lease and dispatch limits unchanged.
            self._session.execute(
                text(
                    "SELECT pg_catalog.set_config('join_collapse_limit','4',true),"
                    "pg_catalog.set_config('from_collapse_limit','4',true),"
                    "pg_catalog.set_config('jit','off',true)"
                )
            )
        elif method == "supply":
            bind_source_turn(self._session, self._owner)
        params = {
            f"a{i}": json.dumps(arg, allow_nan=False, separators=(",", ":"))
            if field == "jsonb"
            else arg
            for i, (field, arg) in enumerate(zip(_FIELDS[method], args, strict=True))
        }
        return self._session.execute(_SQL[method], params).scalar_one()

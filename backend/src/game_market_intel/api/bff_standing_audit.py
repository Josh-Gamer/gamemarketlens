"""Read-only Owner cross-check of one standing draw and its Operator receipt.

The caller supplies a newly authenticated, independently authorized audit
transaction and rolls it back. No connection, enrollment, recovery or release
authority lives here. This verifies transport and projection commitments,
not eligibility, delivery, a provider balance or permission to continue.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field
from sqlalchemy import Connection, text

from game_market_intel.identity.discovery_recovery import DiscoveryPermitReceipt
from game_market_intel.identity.models import IdentityCandidate
from game_market_intel.identity.transport import GAMES_RESPONSE_BYTES
from game_market_intel.publication.assets import MAX_IMAGE_BYTES
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.sources.igdb_game_profile import ProjectedIgdbGameProfile
from game_market_intel.storage.postgresql.standing_history import Interval

from . import bff_standing_client_audit as client
from .bff_lookup_exchange import result_pin
from .bff_provider_query import GameRead
from .bff_provider_window import Window
from .bff_search_admission import search_draw
from .bff_standing_lanes import LANES
from .bff_standing_name import name_fence
from .bff_standing_preview import Preview, PreviewReadback, verify_preview
from .bff_standing_result import NameResult
from .bff_standing_selection import Selection, read_selection

# Full projections are process-local (isolated exercises). Never transmit
# one to an operator or persist it as an independent audit input.
type Result = (
    NameResult
    | client.ClientPreview
    | client.ClientResult
    | tuple[IdentityCandidate, ...]
    | ProjectedIgdbGameProfile
    | Selection
    | PreviewReadback
)
type Summary = Interval | Mapping[str, object]
type Lane = Literal["name", "profile", "identity", "prepared"]
AUDITED = ("name", "profile", "identity", "prepared")


class AuditUnconfirmed(RuntimeError):
    """No successful receipt. Preserve every permit and unresolved result."""


@dataclass(frozen=True, repr=False)
class AuditTarget:
    owner: UUID
    trial: UUID
    app: str
    origin: UUID
    deployment: str
    window: Window
    cycle: int
    ordinal: int
    observation: str
    intent: str
    previous: UUID
    previous_proof: str
    parent: UUID
    game: int | None
    selection: bool = False
    prepared: bool = False

    @property
    def lane(self) -> Lane:
        if self.prepared:
            return "prepared"
        if self.selection:
            return "identity"
        return "name" if self.game is None else "profile"


@dataclass(frozen=True, repr=False)
class AuditReceipt:
    """Per-draw figures. A cumulative allowance uses charges, never actuals."""

    lane: Lane
    ordinal: int
    observation: str
    request: UUID
    proof: str
    phases: int
    calls: int
    reserved: int
    received: int
    charged_http: int
    charged_bytes: int
    closed: datetime
    stopped: bool
    withdrawn: bool
    selection: str | None = None
    preview: str | None = None
    # Old predecessor frames are byte-sealed without this extension.
    client_receipt: Annotated[
        str | None, Field(exclude_if=lambda value: value is None)
    ] = None

    @property
    def bound_result(self) -> bool:
        if self.client_receipt is not None and (
            self.lane not in AUDITED
            or type(self.client_receipt) is not str
            or not _pin(self.client_receipt)
        ):
            return False
        if self.lane == "prepared":
            return (
                self.selection is None
                and type(self.preview) is str
                and _pin(self.preview)
                and self.calls == 5
            )
        if self.preview is not None:
            return False
        if self.lane == "identity":
            return type(self.selection) is str and _pin(self.selection)
        return self.lane in {"name", "profile"} and self.selection is None


# The Owner session contract checks identity, origin and target role.
# Reject a writable, partial, stale replica or mixed-snapshot read here too.
_SESSION = text("""
    SELECT current_user=session_user AND current_role=session_user
      AND current_setting('transaction_read_only')='on'
      AND current_setting('transaction_isolation')
          IN ('repeatable read','serializable')
      AND NOT pg_is_in_recovery()
      AND NOT row_security_active('gmi.provider_turn_facts')
      AND NOT row_security_active('gmi.research_trial_discovery')
""")

# Check the application-wide tail before filtering by account or decision.
# No credential, ciphertext, raw witness, login digest or projection leaves SQL.
_DRAW = text("""
    WITH orders AS (
        SELECT request FROM gmi.lookup_orders WHERE application=:app
        UNION ALL
        SELECT request FROM gmi.provider_turn_orders WHERE application=:app
    ), tails AS (
        SELECT request FROM orders z WHERE NOT EXISTS (
            SELECT FROM gmi.provider_turn_reviews t WHERE t.previous=z.request)
    )
    SELECT d.request,d.claimed,d.binding,d.valid_until,o.operation,u.expires,
           u.http,u.bytes_reserved,i.ends,s.deadline,
           EXISTS(SELECT FROM gmi.provider_scope_stops t
                  WHERE t.execution_permit=s.execution_permit) AS stopped,
           EXISTS(SELECT FROM gmi.provider_decision_stops t
                  WHERE t.decision=i.decision) AS withdrawn
    FROM gmi.provider_draws d
    JOIN gmi.provider_observations u USING(execution_permit,ordinal,observation)
    JOIN gmi.provider_scopes s USING(execution_permit)
    JOIN gmi.provider_intervals i USING(execution_permit)
    JOIN gmi.provider_turn_reviews r ON r.execution_permit=d.execution_permit
                                   AND r.request=d.request
    JOIN gmi.provider_turn_orders o ON o.request=d.request
    JOIN gmi.provider_turn_cells cell ON cell.request=d.request
    JOIN gmi.research_trial_discovery_runs child ON child.operation_id=d.request
    LEFT JOIN gmi.research_trial_discovery_runs parent
           ON parent.operation_id=d.parent
    JOIN gmi.source_turns q ON q.request_id=r.queue_id
    WHERE (SELECT request FROM tails)=d.request
      AND d.execution_permit=:scope AND d.ordinal=:ordinal AND d.observation=:obs
      AND i.decision=:decision AND i.cycle=:cycle AND s.isolation=:fence
      AND u.lane=:lane AND u.purpose=:purpose
      AND d.purpose=u.purpose AND r.use_case=u.purpose
      AND u.actor=i.actor AND s.actor=i.actor AND u.recovery IS NULL
      AND u.previous=:previous AND r.previous=u.previous AND u.previous_proof=:proof
      AND s.owner_id=:owner AND s.deployment=:deployment AND s.application=:app
      AND s.origin=:origin AND s.purpose=:mode AND s.period_seconds=:period
      AND s.turns=:turns AND s.starts=:starts AND s.deadline=:deadline
      AND o.owner_id=s.owner_id AND o.deployment=s.deployment
      AND o.application=s.application AND o.origin=s.origin
      AND d.rights=:intent AND u.intent=d.rights AND cell.envelope IS NULL
      AND d.parent=:parent AND d.slot=0
      AND ((d.purpose='image' AND d.visual_channel='prepared'
            AND parent.operation_id IS NULL)
        OR (d.purpose<>'image' AND d.visual_permit IS NULL
            AND parent.owner_user_id=:owner AND parent.trial_id=:trial
            AND parent.closed AND NOT parent.failed
            AND child.session_id=parent.session_id
            AND child.credential_digest=parent.credential_digest))
      AND d.game IS NOT DISTINCT FROM CAST(:game AS integer)
      AND d.target IS NOT DISTINCT FROM d.game AND o.subject IS NOT DISTINCT FROM d.game
      AND u.inserted_xid<>d.inserted_xid AND d.inserted_xid<>o.inserted_xid
      AND u.approved<=u.recorded AND u.recorded<=d.claimed AND d.claimed<u.expires
      AND o.authorized=u.approved AND o.deadline=u.expires AND u.expires<=d.valid_until
      AND s.starts<=o.authorized AND o.deadline<=s.deadline
      AND encode(sha256(convert_to(u.witness,'UTF8')),'hex')=:obs
      AND child.owner_user_id=:owner AND child.trial_id=:trial
      AND child.closed IS TRUE AND child.failed IS FALSE
      AND q.owner_user_id=:owner AND q.operation_id=d.request
      AND q.provider='igdb' AND q.step='primary' AND q.state='finished'
      AND NOT EXISTS (SELECT FROM gmi.source_turns t
          WHERE t.operation_id IN (d.request,d.parent) AND t.request_id<>q.request_id
            AND (t.operation_id<>d.parent OR d.purpose<>'name'
                 OR t.owner_user_id<>:owner OR t.provider<>'wikidata'
                 OR t.state<>'finished'))
""")

_HISTORY = text("""
    SELECT i.cycle,u.ordinal,u.observation,u.lane,u.expires,
           u.recovery IS NULL AS normal,c.request IS NOT NULL AS claimed,
           r.request IS NOT NULL AS registered,
           u.http,u.bytes_reserved,u.expires<=statement_timestamp() AS expired
    FROM gmi.provider_intervals i JOIN gmi.provider_observations u
        USING(execution_permit)
    LEFT JOIN gmi.provider_draws c USING(execution_permit,ordinal,observation)
    LEFT JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
    WHERE i.decision=:decision
      AND NOT EXISTS(SELECT FROM gmi.provider_observations later
                     WHERE later.replaces=u.observation)
    ORDER BY i.cycle,u.ordinal
""")

_FACTS = text("""
    SELECT f.ordinal,f.stage,f.stamp,f.recorded,f.expires,
           CASE WHEN f.stage='observed' THEN f.proof END AS proof,
           f.recorded<=statement_timestamp() AND f.stamp>=o.authorized
             AND CASE WHEN f.worker IS NULL THEN f.bound=o.mandate
                      ELSE f.worker IN (o.executor,o.custodian)
                           AND f.bound=(SELECT x.bound FROM gmi.provider_turn_facts x
                                        WHERE x.request=f.request
                                          AND x.stage='receiving') END AS bound
    FROM gmi.provider_turn_facts f JOIN gmi.provider_turn_orders o USING(request)
    WHERE f.request=:child
    ORDER BY f.ordinal
""")

_CALLS = text("""
    SELECT d.operation_id,d.permit_id,d.request_key,d.provider,d.maximum_bytes,
           d.completed,d.response_observed,d.received_bytes,
           CAST(extract(epoch FROM d.dispatched_at)*1000000 AS bigint) AS at_us,
           f.stage,f.request, d.trial_id=:trial AS same_trial,
           EXISTS (SELECT FROM gmi.source_turns t
             WHERE t.operation_id=d.operation_id AND t.owner_user_id=:owner
               AND t.provider=d.provider AND t.state='finished') AS finished
    FROM gmi.research_trial_discovery d LEFT JOIN gmi.provider_turn_facts f
      ON f.permit=d.permit_id
    WHERE d.operation_id IN (:child,:parent)
    ORDER BY d.dispatched_at
""")

_PHASES = (
    "reserved issuing granted receiving sealed validating validated querying "
    "observed recovering claim revoking revoked destroyed closed"
).split()
_SENDS = {
    "token": "issuing",
    "validate": "validating",
    "games": "querying",
    "revoke": "revoking",
}


def _require(valid: bool) -> None:
    if not valid:
        raise AuditUnconfirmed()


def _pin(value: str) -> bool:
    return bool(re.fullmatch("[0-9a-f]{64}", value) and value != "0" * 64)


def _history(c: Connection, t: AuditTarget, view: Interval) -> int:
    """Cross-check Operator history, including expired unclaimed observations."""
    rows = c.execute(_HISTORY, {"decision": t.window.authorization}).all()
    for row, item in zip(rows, view.history, strict=True):
        _require(
            row.normal is True
            and row.cycle == item.cycle
            and row.ordinal == item.ordinal
            and row.observation == item.observation
            and row.lane == item.lane
            and row.expires == item.expires
            and row.claimed is item.claimed
            and row.registered is item.registered
        )
        if not row.claimed:
            _require(row.expired is True and row.cycle < t.cycle)
            continue
        _require(
            item.closed and (row.http, row.bytes_reserved) == (item.http, item.bytes)
        )
    last = view.history[-1]
    _require(
        last.closed
        and last.cycle == t.cycle
        and last.ordinal == t.ordinal
        and last.lane == t.lane
        and last.observation == t.observation
    )
    return last.wikidata_permits or 0


def _calls(
    c: Connection, t: AuditTarget, child: UUID, wiki: int, cap: int
) -> tuple[int, int, int]:
    rows = c.execute(
        _CALLS, dict(child=child, parent=t.parent, owner=t.owner, trial=t.trial)
    ).all()
    _require(len(rows) == 4 + wiki)
    keys: set[str] = set()
    permits: set[UUID] = set()
    app: list[str] = []
    reserved = received = 0
    for row in rows:
        p = DiscoveryPermitReceipt(
            permit_id=row.permit_id,
            request_key=row.request_key,
            provider=row.provider,
            maximum_bytes=row.maximum_bytes,
            dispatched_at_us=row.at_us,
            received_bytes=row.received_bytes,
            completed=row.completed,
            response_observed=row.response_observed,
        )
        _require(
            row.same_trial is True
            and row.finished is True
            and p.permit_id not in permits
            and p.request_key not in keys
            and p.response_observed
        )
        if p.received_bytes is None:
            raise AuditUnconfirmed()
        if p.provider == "igdb":
            _require(
                row.operation_id == row.request == child
                and row.stage == _SENDS[p.request_key]
            )
            if p.request_key == "games":
                _require(0 < p.received_bytes <= cap)
            app.append(p.request_key)
        else:
            _require(
                p.provider == "wikidata"
                and t.lane == "name"
                and row.operation_id == t.parent
                and row.request is None
                and row.stage is None
            )
        permits.add(p.permit_id)
        keys.add(p.request_key)
        reserved += p.maximum_bytes
        received += p.received_bytes
    _require(app == list(_SENDS))
    return len(rows), reserved, received


def _proof(
    t: AuditTarget,
    result: Result,
    child: UUID,
    binding: str,
    until: datetime,
) -> tuple[str, int, GameRead | None]:
    operation = digest(["provider-draw-v1", t.window.pin, str(child)])
    if t.game is None:
        _require(child == search_draw(t.parent) and binding == t.intent)
        if type(result) is client.ClientResult:
            return result.projection, GAMES_RESPONSE_BYTES, None
        if type(result) is NameResult:
            return result.proof(operation, t.intent), GAMES_RESPONSE_BYTES, None
        if not isinstance(result, tuple):
            raise AuditUnconfirmed()
        _require(all(type(item) is IdentityCandidate for item in result))
        return result_pin(operation, t.intent, result), GAMES_RESPONSE_BYTES, None
    if t.prepared:
        if type(result) is not PreviewReadback or type(result.download) is not Preview:
            raise AuditUnconfirmed()
        p = result.download
        _require(
            type(p.game) is int
            and type(p.claim) is UUID
            and type(p.permit) is UUID
            and p.claim == t.parent
            and p.game == t.game
            and all(
                _pin(v)
                for v in (
                    p.scope,
                    p.projection,
                    p.wire_digest,
                    p.safe_digest,
                    p.published_digest,
                )
            )
        )
        query = GameRead(
            purpose="image",
            owner=t.owner,
            trial=t.trial,
            parent=t.parent,
            slot=0,
            rights=t.intent,
            until=until.astimezone(UTC),
            game=t.game,
            target=t.game,
            images=1,
            wide=True,
            visual_permit=p.permit,
            visual_channel="prepared",
            visual_proof=p.scope,
        )
        _require(
            query.request == child
            and query.key == binding == p.query
            and t.window.permits_target(query)
        )
        return p.projection, query.cap, query
    if t.selection:
        _require(type(result) in (Selection, client.ClientResult))
    elif type(result) not in (ProjectedIgdbGameProfile, client.ClientResult):
        raise AuditUnconfirmed()
    query = GameRead(
        purpose="identity" if t.selection else "profile",
        selected_product=t.selection,
        owner=t.owner,
        trial=t.trial,
        parent=t.parent,
        slot=0,
        rights=t.intent,
        until=until.astimezone(UTC),
        game=t.game,
        target=t.game,
    )
    _require(
        query.request == child
        and t.window.permits_target(query)
        and query.key == binding
    )
    if type(result) is Selection:
        _require(
            type(result.game) is int
            and type(result.revision) is int
            and type(result.calls) is int
            and result.query == binding
            and _pin(result.projection)
            and _pin(result.scope)
        )
        return result.projection, query.cap, None
    if type(result) is client.ClientResult:
        return result.projection, query.cap, None
    if type(result) is not ProjectedIgdbGameProfile or result.source_game_id != t.game:
        raise AuditUnconfirmed()
    return query.receipt(operation, result), query.cap, None


@dataclass(frozen=True)
class Closure:
    phases: int
    issuing: datetime
    closed: datetime


def audit_session(c: Connection) -> bool:
    return (
        c.in_transaction()
        and not c.invalidated
        and c.dialect.name == "postgresql"
        and c.scalar(_SESSION) is True
    )


def verify_closure(
    c: Connection,
    child: UUID,
    proof: str,
    claimed: datetime,
    expires: datetime,
) -> Closure:
    """One lifecycle proof for both standalone and report-owned draws."""
    facts = c.execute(_FACTS, dict(child=child)).all()
    _require([r.stage for r in facts] == _PHASES)
    for n, event in enumerate(facts):
        earliest = facts[n - 1].recorded if n else claimed
        _require(
            event.bound is True
            and event.ordinal == n + 1
            and earliest <= event.recorded <= expires
            and event.stamp <= event.recorded
            and (n == 0 or event.stamp >= facts[n - 1].stamp)
        )
    _require(
        facts[8].proof == proof
        and facts[13].recorded
        <= min(
            facts[1].stamp + timedelta(minutes=5),
            facts[2].expires,
            facts[3].expires,
            facts[6].expires,
        )
    )
    return Closure(len(facts), facts[1].recorded, facts[-1].recorded)


def _read(
    c: Connection,
    t: AuditTarget,
    view: Interval,
    result: Result,
) -> AuditReceipt:
    w = t.window
    ids = (t.trial, t.owner, t.parent, t.origin, t.previous)
    _require(
        type(t) is AuditTarget
        and type(t.selection) is bool
        and type(t.prepared) is bool
        and not (t.prepared and t.selection)
        and (not (t.prepared or t.selection) or type(t.game) is int and t.game > 0)
        and all(type(v) is UUID and v.int != 0 for v in ids)
        and len(set(ids)) == len(ids)
        and all(_pin(x) for x in (t.app, t.observation, t.intent, t.previous_proof))
        and re.fullmatch("[a-f0-9]{40}", t.deployment) is not None
        and type(t.cycle) is int
        and (
            t.cycle in (1, 2, 3)
            or t.cycle in (4, 5, 6, 7, 8, 9, 10, 11)
            and w.uses == ("name", "profile")
            and w.turns == 4
            and w.period_seconds == 600
            and view.approval is not None
        )
        and type(t.ordinal) is int
        and 1 <= t.ordinal <= w.turns
        and type(w) is Window
        and Window.model_validate_json(w.model_dump_json()) == w
        and LANES[t.lane] in w.uses
        and view.cycle == t.cycle
        and bool(view.history)
        and audit_session(c)
    )
    row = c.execute(
        _DRAW,
        dict(
            app=t.app,
            owner=t.owner,
            origin=t.origin,
            trial=t.trial,
            previous=t.previous,
            proof=t.previous_proof,
            deployment=t.deployment,
            ordinal=t.ordinal,
            cycle=t.cycle,
            parent=t.parent,
            intent=t.intent,
            game=t.game,
            obs=t.observation,
            lane=t.lane,
            purpose=LANES[t.lane],
            decision=w.authorization,
            scope=w.permission,
            fence=name_fence(w),
            mode=w.scope_code,
            period=w.period_seconds,
            turns=w.turns,
            starts=w.starts,
            deadline=w.ends,
        ),
    ).one()
    child = row.request
    _require(
        row.operation == digest(["provider-draw-v1", w.pin, str(child)])
        and row.stopped is view.stopped
        and row.withdrawn is view.withdrawn
        and row.ends == view.ends
        and row.deadline == view.deadline
        and row.http == view.history[-1].http
        and row.bytes_reserved == view.history[-1].bytes
    )
    wiki = _history(c, t, view)
    pair = result if type(result) is client.ClientPreview else None
    if pair is not None:
        _require(t.prepared and type(pair.client) is client.ClientResult)
        result = pair.product
    proof, cap, visual = _proof(t, result, child, row.binding, row.valid_until)
    closure = verify_closure(c, child, proof, row.claimed, row.expires)
    confirmation = preview = None
    identity = None
    if t.selection and t.game is not None:
        _require(_pin(proof))
        identity, size, used = read_selection(
            c,
            parent=t.parent,
            trial=t.trial,
            owner=t.owner,
            game=t.game,
            query=row.binding,
            projection=proof,
            closed=closure.closed,
            until=row.expires,
        )
        _require(_pin(identity.scope))
        if type(result) is Selection:
            _require(identity == result and identity.seal == result.seal)
    if type(result) is client.ClientResult:
        _require(_pin(result.projection))
        confirmation = client.verify(c, t, result, closure.closed, selection=identity)
    calls, reserved, received = _calls(c, t, child, wiki, cap)
    if identity is not None:
        calls += identity.calls - 4
        reserved += size
        received += used
    if type(result) is PreviewReadback and visual is not None:
        verify_preview(
            c,
            result,
            visual,
            issuing=closure.issuing,
            closed=closure.closed,
            until=row.expires,
        )
        calls += 1
        reserved += MAX_IMAGE_BYTES
        received += result.download.received
        preview = result.download.seal
        if pair is not None:
            confirmation = client.verify(
                c, t, pair.client, closure.closed, preview=result.download
            )
    _require(calls <= row.http and reserved <= row.bytes_reserved)
    return AuditReceipt(
        t.lane,
        t.ordinal,
        t.observation,
        child,
        proof,
        closure.phases,
        calls,
        reserved,
        received,
        row.http,
        row.bytes_reserved,
        closure.closed,
        row.stopped,
        row.withdrawn,
        identity.seal if identity is not None else None,
        preview,
        confirmation,
    )


def audit(
    c: Connection,
    target: AuditTarget,
    *,
    summary: Summary,
    result: Result,
) -> AuditReceipt:
    """Verify the latest committed draw, never emit identifiers on failure."""
    try:
        raw = (
            summary.model_dump_json(warnings="error")
            if isinstance(summary, Interval)
            else json.dumps(dict(summary), allow_nan=False)
        )
        return _read(c, target, Interval.model_validate_json(raw), result)
    except Exception:
        pass
    raise AuditUnconfirmed("Standing audit incomplete.")

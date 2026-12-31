"""Independent readback of authenticated task submissions and product receipts.

A task identifies a parent for review. It cannot authorize an offer, replace an
Owner ledger check or prove that a companion source completed successfully.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Self
from uuid import UUID

from pydantic import Field, StrictInt, model_validator
from sqlalchemy import Connection, text

from game_market_intel.api.bff_choice_qualification import verify_template
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_audit import AuditReceipt, Lane, audit_session
from game_market_intel.api.bff_standing_client_audit import ClientPreview, ClientResult
from game_market_intel.api.bff_standing_delivery import challenge_pin, expected
from game_market_intel.api.bff_standing_lanes import LANES
from game_market_intel.api.bff_standing_monitor import Monitor, Outcome
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.api.bff_standing_preview import PreviewReadback
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.api.bff_standing_selection import Selection
from game_market_intel.api.bff_standing_watch import Transaction, Watch, Work
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.standing_history import (
    MAX_CYCLE,
    Interval,
    Unsettled,
)

from .standing_choice import WitnessedChoice

if TYPE_CHECKING:
    from .standing_control import Intent

_READ = text(
    "SELECT gmi.provider_pending_task(:command,:scope,:decision,:approval,:ordinal)"
)


class Task(Frozen):
    parent: UUID = Field(repr=False)
    login: Hash = Field(repr=False)
    intent: Hash = Field(repr=False)
    lane: Lane
    ordinal: StrictInt = Field(ge=1, le=17)
    submitted: datetime
    deadline: datetime
    scope: Hash = Field(repr=False)
    approval: Hash = Field(repr=False)
    supplement: Hash = Field(repr=False)
    observation: Hash | None = Field(repr=False)
    received: datetime | None
    receipt: Hash | None = Field(repr=False)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        for at in (self.submitted, self.deadline):
            require_utc(at)
        if self.received is not None:
            require_utc(self.received)
        pins = (self.login, self.intent, self.scope, self.approval, self.supplement)
        if (
            not self.parent.int
            or self.submitted >= self.deadline
            or self.deadline > self.submitted + timedelta(minutes=10)
            or len(set(pins)) != len(pins)
            or "0" * 64 in (*pins, self.receipt, self.observation)
            or (self.receipt is None) != (self.received is None)
            or (self.observation is None) != (self.received is None)
            or self.received is not None
            and not self.submitted <= self.received < self.deadline
        ):
            raise ValueError("Inconsistent task receipt.")
        return self


type ClientChoice = tuple[NameResult, ProfileRequest, str, datetime] | WitnessedChoice


def verify_profile_selection(
    b: Installation,
    name: Task,
    profile: Task,
    receipt: AuditReceipt,
    result: NameResult,
    *,
    choice: ProfileRequest,
    candidate: str,
    chosen_at: datetime,
    eligible: ProfileRequest,
    use: TrialSourceUse,
) -> None:
    """Recheck one name-to-profile transition before observation or on restart.

    The caller supplies an independent Owner audit, the original client choice
    and the separately qualified target and grant. No selection is inferred
    from rank, a task digest or a matching title. This check grants no rights.
    """
    if type(result) is not NameResult or type(choice) is not ProfileRequest:
        raise Unsettled()
    _verify_transition(
        b, name, profile, receipt, (result, choice, candidate, chosen_at), eligible, use
    )


def _verify_transition(
    b: Installation,
    name: Task,
    profile: Task,
    receipt: AuditReceipt,
    selection: ClientChoice,
    eligible: ProfileRequest,
    use: TrialSourceUse,
) -> None:
    if (
        type(b) is not Installation
        or type(name) is not Task
        or type(profile) is not Task
        or type(receipt) is not AuditReceipt
        or type(eligible) is not ProfileRequest
        or type(use) is not TrialSourceUse
    ):
        raise Unsettled()
    if type(selection) is WitnessedChoice:
        if (
            not b.pair_cycle
            or b.window.uses != ("name", "profile")
            or b.window.turns != 4
            or b.window.period_seconds != 600
            or name.ordinal not in (1, 3)
        ):
            raise Unsettled()
        chosen_at = selection.witnessed
    elif type(selection) is tuple and len(selection) == 4:
        result, choice, candidate, chosen_at = selection
        if (
            type(result) is not NameResult
            or type(choice) is not ProfileRequest
            or choice != eligible
        ):
            raise Unsettled()
    else:
        raise Unsettled()
    if type(chosen_at) is not datetime:
        raise Unsettled()
    w = b.window
    try:
        b.check()
        ProfileRequest.model_validate(eligible.model_dump(warnings="error"))
        if type(selection) is tuple:
            ProfileRequest.model_validate(selection[1].model_dump(warnings="error"))
        TrialSourceUse.model_validate(use.model_dump(warnings="error"))
        require_utc(chosen_at)
        require_utc(receipt.closed)
        for row in (name, profile):
            Task.model_validate_json(row.model_dump_json(warnings="error"))
        if (
            b.intake is None
            or not b.client_delivery
            or "name" not in w.uses
            or "profile" not in w.uses
            or name.lane != "name"
            or profile.lane != "profile"
            or not name.ordinal + 1 == profile.ordinal <= w.turns
            or name.parent == profile.parent
            or name.login != profile.login
            or not name.scope == profile.scope == w.permission
            or (name.approval, name.supplement) != b.intake
            or (profile.approval, profile.supplement) != b.intake
            or name.received is None
            or name.observation is None
            or name.receipt is None
            or not w.starts <= name.submitted <= receipt.closed <= name.received
            or not name.received <= chosen_at < profile.submitted < w.ends
            or receipt.lane != name.lane
            or receipt.ordinal != name.ordinal
            or receipt.observation != name.observation
            or receipt.request != search_draw(name.parent)
            or receipt.proof != name.receipt
            or receipt.phases != 15
            or receipt.stopped
            or receipt.withdrawn
            or not receipt.bound_result
            or receipt.client_receipt is None
        ):
            raise Unsettled()
        operation = digest(["provider-draw-v1", w.pin, str(receipt.request)])
        rights = digest(
            [
                "selected-profile-v1",
                eligible.model_dump(mode="json"),
                use.model_dump(mode="json"),
            ]
        )
        if use.stream != "igdb" or use.display is not True or profile.intent != rights:
            raise Unsettled()
        if isinstance(selection, WitnessedChoice):
            selection.verify(
                challenge=challenge_pin(
                    name.scope,
                    name.ordinal,
                    name.parent,
                    name.observation,
                    name.receipt,
                    None,
                    None,
                ),
                parent=profile.parent,
                operation=operation,
                intent=name.intent,
                proof=name.receipt,
                client_receipt=receipt.client_receipt,
                eligible=eligible.igdb_id,
            )
            return
        result, choice, candidate, _ = selection
        if result.proof(operation, name.intent) != name.receipt:
            raise Unsettled()
        ref = expected(
            name.scope,
            name.ordinal,
            name.parent,
            name.observation,
            name.receipt,
            "name",
            result,
        )
        result.verify_selection(
            ref.challenge,
            receipt.client_receipt,
            game=choice.igdb_id,
            candidate=candidate,
        )
    except (ValueError, TypeError, Unconfirmed):
        raise Unsettled() from None


@dataclass(frozen=True, slots=True, repr=False)
class Proposal:
    """Public template only. Confirm the actual row before authorizing a draw."""

    request: ProfileRequest
    use: TrialSourceUse
    store: str
    confirm: Callable[[Task, Task, WitnessedChoice], bool]

    def verify(
        self,
        binding: Installation,
        name: Task,
        profile: Task,
        receipt: AuditReceipt | None,
        choice: ClientChoice,
    ) -> None:
        if (
            receipt is None
            or type(choice) is not WitnessedChoice
            or type(self.request) is not ProfileRequest
            or self.request.selection is not None
            or type(self.store) is not str
        ):
            raise Unsettled()
        _verify_transition(
            binding, name, profile, receipt, choice, self.request, self.use
        )
        try:
            verify_template(
                ordinal=name.ordinal,
                name=name.parent,
                challenge=choice.challenge,
                game=choice.game,
                candidate=choice.candidate,
                title=self.request.selected_title,
                store=self.store,
                stamp=choice.qualification,
                profile=profile.parent,
                witnessed=choice.witnessed,
            )
        except Unconfirmed:
            raise Unsettled() from None
        if self.confirm(name, profile, choice) is not True:
            raise Unsettled()


type Eligibility = Callable[
    [int], Proposal | tuple[ProfileRequest, TrialSourceUse] | None
]


@dataclass(frozen=True, slots=True, repr=False)
class ProfileChoices:
    """Narrow Cycle.allowed to two ordered name/profile pairs.

    The protected host supplies its existing admission and ledger checks,
    independent Owner receipts and eligible targets. The client must still
    have the original ordered pairs and explicit choice in memory. Do not
    persist them or reconstruct missing choices from task digests. The
    permitted callback must be read-only and safe to repeat after validation.
    """

    watch: Watch
    permitted: Callable[[Intent, Interval], bool]
    audit: Callable[[Task], AuditReceipt | None]
    client: Callable[[Task, Task], ClientChoice | None]
    eligibility: Eligibility

    def __call__(self, intent: Intent, view: Interval) -> bool:
        b = self.watch.binding
        n = intent.ordinal
        order = ("name", "profile", "name", "profile")
        if (
            not b.pair_cycle
            or b.pair_previous is not None
            and (
                view.cycle != b.cycle
                or tuple(row for row in view.history if row.cycle < b.cycle)
                != b.pair_previous[1].history
            )
            or b.intake is None
            or not b.client_delivery
            or b.window.uses != ("name", "profile")
            or b.window.turns != len(order)
            or b.window.period_seconds != 600
            or type(n) is not int
            or not 1 <= n <= len(order)
            or intent.lane != order[n - 1]
            or view.withdrawn
            or view.stopped
            or self.permitted(intent, view) is not True
        ):
            return False
        rows = tuple(row for row in view.history if row.cycle == b.cycle)
        if len(rows) not in (n - 1, n):
            return False
        before = view
        if len(rows) == n:
            before = view.model_copy(update={"history": view.history[:-1]})
        if intent.ledger != before.commitment:
            return False

        # Bind the entire submitted prefix on every check, including takeover.
        tasks: list[Task] = []
        with self.watch.reader() as conn:
            for pos, lane in enumerate(order, 1):
                task = read(conn, b, pos)
                if pos > n:
                    if task is not None:
                        return False
                    continue
                last = tasks[-1].received if tasks else None
                if (
                    task is None
                    or task.lane != lane
                    or task.login != intent.login
                    or pos < n
                    and task.received is None
                    or pos > 1
                    and (last is None or last >= task.submitted)
                ):
                    return False
                if pos <= len(rows):
                    row = rows[pos - 1]
                    if (
                        row.ordinal != pos
                        or row.lane != lane
                        or row.expires > task.deadline
                        or row.closed != (task.received is not None)
                        or task.received is not None
                        and (
                            row.delivered is not True
                            or row.observation != task.observation
                            or task.received >= row.expires
                        )
                    ):
                        return False
                elif task.received is not None:
                    return False
                tasks.append(task)
            if b.read(conn) != view:
                return False
        current = tasks[-1]
        if (
            current.parent != intent.parent
            or current.intent != intent.intent
            or len({task.parent for task in tasks}) != n
        ):
            return False
        if n == 4:
            first = tasks[1].received
            if (
                first is None
                or current.submitted - first <= timedelta(seconds=600)
                or current.submitted < b.window.lease_end(first)
            ):
                return False

        start = current.received or current.submitted
        end = view.deadline
        if current.received is None:
            end = min(end, current.deadline)
            if len(rows) == n:
                end = min(end, rows[-1].expires)
        now = self.watch.now()
        if not start <= now < end or not self._selected(tasks):
            return False
        # Owner and client checks can block. Reopen a separate read-only
        # snapshot before the final permission and time checks. Never reuse an
        # old head as evidence of the current state.
        with self.watch.reader() as conn:
            if b.read(conn) != view or any(
                read(conn, b, pos) != (tasks[pos - 1] if pos <= n else None)
                for pos in range(1, len(order) + 1)
            ):
                return False
        if self.permitted(intent, view) is not True:
            return False
        return now <= self.watch.now() < end

    def _selected(self, tasks: list[Task]) -> bool:
        games: set[int] = set()
        for pos in range(2, len(tasks) + 1, 2):
            name, profile = tasks[pos - 2 : pos]
            receipt = self.audit(name)
            grant = self.eligibility(pos)
            if receipt is None or grant is None:
                return False
            # The final pair needs its independently checked template, including
            # the original row, task and service-witnessed qualification.
            cycle = self.watch.binding.cycle
            if cycle in range(4, MAX_CYCLE + 1) and not isinstance(grant, Proposal):
                return False
            selected = self.client(name, profile)
            if selected is None:
                return False
            try:
                if isinstance(grant, Proposal):
                    grant.verify(self.watch.binding, name, profile, receipt, selected)
                    eligible = grant.request
                else:
                    if (
                        isinstance(selected, WitnessedChoice)
                        and selected.qualification is not None
                    ):
                        return False
                    eligible, use = grant
                    _verify_transition(
                        self.watch.binding,
                        name,
                        profile,
                        receipt,
                        selected,
                        eligible,
                        use,
                    )
            except Unsettled:
                return False
            if eligible.igdb_id in games:
                return False
            games.add(eligible.igdb_id)
        return True


_BOUND_DRAW = """
    FROM gmi.provider_draws d
    JOIN gmi.provider_observations o USING(execution_permit,ordinal,observation)
    JOIN gmi.provider_deliveries v USING(execution_permit,ordinal,observation,parent)
    JOIN gmi.provider_scopes s USING(execution_permit)
    WHERE d.parent=:parent AND d.execution_permit=:scope AND d.ordinal=:ordinal
      AND d.observation=:observation AND v.receipt=:receipt AND o.lane=:lane
      AND d.purpose=o.purpose AND o.purpose=:purpose AND o.intent=:intent
      AND s.owner_id=:owner AND s.deployment=:build AND d.rights=:intent
      AND d.game=d.target AND d.slot=0
"""
_GAME = text("SELECT d.game" + _BOUND_DRAW)
_PREPARED = text(
    "SELECT d.game,d.visual_permit,d.visual_proof,d.binding"
    + _BOUND_DRAW
    + """
      AND d.visual_channel='prepared' AND d.session_pin=:login
      AND s.application=:app AND s.origin=:origin AND v.recorded=:received
      AND EXISTS (SELECT FROM gmi.research_trial_discovery_runs child
                  WHERE child.operation_id=d.request AND child.owner_user_id=:owner
                    AND child.trial_id=:trial AND child.closed AND NOT child.failed)
"""
)


def receiving_monitor(
    watch: Watch,
    owner: Transaction,
    *,
    other: Callable[[Work], Outcome | None] | None = None,
) -> Monitor:
    """Require a separate reader for any non-client lanes before registration."""
    b = watch.binding
    b.check()
    if (
        not b.client_delivery
        or b.intake is None
        or b.needs_product_reader
        and not callable(other)
        or b.companion_delivery
        and other is not None
    ):
        raise Unsettled()

    def result(work: Work) -> Outcome | None:
        lane = work.trigger.lane
        if (
            work.item.window != b.window
            or work.item.lane != lane
            or LANES.get(lane) not in b.window.uses
        ):
            raise Unsettled()
        if b.requires_client(lane):
            return client_outcome(watch, owner, work)
        if other is None or lane not in ("identity", "prepared"):
            raise Unsettled()
        # The product can preserve a candidate before its receiving transaction
        # commits. In that gap the independent monitor must keep waiting.
        task = _received(watch, work)
        if task is None:
            return None
        # The observation may expire before the task. Reconcile the original
        # delivery time, even when the product is read on a later restart.
        received = task.received
        if received is None or received >= work.item.evidence.manifest.order.deadline:
            raise Unsettled()
        outcome = other(work)
        if outcome is None:
            return None
        value = outcome.projection
        if lane == "identity" and type(value) is Selection:
            if not value.verified <= received < value.expires:
                raise Unsettled()
            parent, game, proof = value.parent, value.game, value.projection
        elif lane == "prepared" and type(value) is PreviewReadback:
            image = value.download
            if image.fetched > received:
                raise Unsettled()
            parent, game, proof = image.claim, image.game, image.projection
        else:
            raise Unsettled()
        if (
            parent != task.parent
            or outcome.parent != parent
            or outcome.game != game
            or proof != task.receipt
        ):
            raise Unsettled()
        # Only legacy companion tasks use this receiver.
        return outcome

    return Monitor(watch, owner, result)


def _received(watch: Watch, work: Work) -> Task | None:
    b = watch.binding
    with watch.reader() as conn:
        task = read(conn, b, work.item.ordinal)
    if (
        task is None
        or task.parent != work.parent
        or task.lane != work.trigger.lane
        or task.intent != work.trigger.intent
        or task.lane != work.item.lane
        or task.intent != work.item.intent
    ):
        raise Unsettled()
    if task.received is None:
        return None
    if task.observation != work.observation or task.receipt is None:
        raise Unsettled()
    return task


def client_outcome(watch: Watch, owner: Transaction, work: Work) -> Outcome | None:
    """Monitor callback for login receipts, also usable after a lost HTTP reply.

    Operator checks the submission. Owner restores the game and, for new
    prepared tasks, the product receipt. audit() independently checks both
    commitments with the draw, closure and charges in its own snapshot.
    """
    b = watch.binding
    if (
        b.intake is None
        or work.parent is None
        or work.item.window != b.window
        or not b.requires_client(work.trigger.lane)
    ):
        raise Unsettled()
    task = _received(watch, work)
    if task is None:
        return None
    if task.receipt is None or task.received is None:
        raise Unsettled()
    client = ClientResult(task.receipt, task.received)
    if task.lane == "name":
        return Outcome(task.parent, None, client)
    params = dict(
        parent=task.parent,
        scope=task.scope,
        ordinal=task.ordinal,
        observation=task.observation,
        receipt=task.receipt,
        lane=task.lane,
        purpose=LANES[task.lane],
        owner=b.owner,
        build=b.build,
        intent=task.intent,
    )
    with owner() as conn:
        if not audit_session(conn):
            raise Unsettled()
        if task.lane == "prepared":
            from game_market_intel.api.bff_standing_preview import read_product_preview

            # Check the reviewed audience before reading the product commitment.
            # The execution permit and the manifest scope are distinct.
            try:
                draw = conn.execute(
                    _PREPARED,
                    dict(
                        params,
                        login=task.login,
                        app=b.application,
                        origin=b.origin,
                        trial=b.trial,
                        received=task.received,
                    ),
                ).one()
                product = read_product_preview(
                    conn,
                    scope=task.scope,
                    ordinal=task.ordinal,
                    parent=task.parent,
                    projection=task.receipt,
                    received=task.received,
                )
                image = product.download
                if (
                    type(product) is PreviewReadback
                    and type(draw.game) is int
                    and 0 < draw.game <= 2_147_483_647
                    and image.game == draw.game
                    and image.claim == task.parent
                    and image.permit == draw.visual_permit
                    and image.scope == draw.visual_proof
                    and image.query == draw.binding
                    and image.projection == client.projection
                ):
                    pair = ClientPreview(client, product)
                    return Outcome(task.parent, draw.game, pair)
            except Exception:
                pass
            raise Unsettled()
        game = conn.execute(_GAME, params).scalar_one()
    if type(game) is not int or not 0 < game <= 2_147_483_647:
        raise Unsettled()
    return Outcome(task.parent, game, client)


def read(c: Connection, b: Installation, ordinal: int) -> Task | None:
    """An empty slot is not a completed job. A malformed read stops the lane."""
    try:
        b.check()
        if (
            b.intake is None
            or type(ordinal) is not int
            or not 1 <= ordinal <= b.window.turns
            or not c.in_transaction()
            or c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
        ):
            raise Unsettled()
        data = c.scalar(
            _READ,
            dict(
                command=b.registration,
                scope=b.window.permission,
                decision=b.window.authorization,
                approval=b.intake[0],
                ordinal=ordinal,
            ),
        )
        if data is None:
            return None
        if type(data) is dict:
            task = Task.model_validate_json(json.dumps(data, allow_nan=False))
            if (
                task.ordinal == ordinal
                and task.scope == b.window.permission
                and (task.approval, task.supplement) == b.intake
                and b.window.starts <= task.submitted
                and task.deadline <= b.window.ends
            ):
                return task
    except Exception as error:
        failure = Unsettled.failed_read(error)
    else:
        failure = Unsettled()
    raise failure

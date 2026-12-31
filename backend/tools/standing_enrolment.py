"""Open a renewed interval only after reconciling the two independent ledgers.

The reviewed controller supplies the authorized target and evidence. There
is no key, service request, provider transport, retry or implicit commit here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from pydantic import TypeAdapter
from sqlalchemy import Connection, text

from game_market_intel.api.bff_lookup_host import reviewed_scope_pin
from game_market_intel.api.bff_standing_lanes import LANES
from game_market_intel.api.bff_standing_monitor import Monitor
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.api.bff_standing_watch import PriorDelivery
from game_market_intel.storage.postgresql.standing_history import Entry, Interval
from tools import standing_checkpoint, standing_tasks
from tools.database_diagnostics import Denied
from tools.database_plan import digest
from tools.standing_control import Intent, Verified
from tools.standing_extension import Extension, Renewal
from tools.standing_followon import FollowOn, FollowOnRecord
from tools.standing_inventory import Evidence, Inventory, Lane, Phase, Target

_CONTEXT = TypeAdapter(tuple[Installation, Target])
_SCOPE = text("""
SELECT gmi.provider_scope_install(:command,:scope,:origin,:owner,:app,
    :build,:security,:compatibility,:risk,:isolation,:starts,:deadline,
    ARRAY[]::integer[],:turns,:purpose,:period)
""")
_ENABLE = text("""
SELECT gmi.provider_enable_intake(:command,:scope,:decision,:approval,:supplement)
""")
_CUT = text("SELECT gmi.provider_interval_receipt(:command,:scope,:decision)")


def _context(binding: Installation, target: Target) -> str:
    binding.check()
    w = binding.window
    if (
        not binding.client_delivery
        or binding.intake is None
        or (target.decision, target.cycle, target.scope, target.boot)
        != (w.authorization, binding.cycle, w.permission, binding.boot)
        or (target.build, target.start, target.until)
        != (binding.build, w.starts, w.ends)
    ):
        raise Denied
    return digest(
        _CONTEXT.dump_python((binding, target), mode="json", warnings="error")
    )


@dataclass(frozen=True, repr=False)
class Prior:
    """Independently read work for a stopped interval, in journal order."""

    monitor: Monitor
    target: Target
    verified: tuple[Verified, ...]

    def _cuts(self, last: tuple[Intent, Evidence, Evidence] | None = None) -> None:
        """A stopped interval cannot leave an unmatched inventory reservation."""
        root = self.monitor.watch.directory
        phases: tuple[Phase, Phase] = ("before", "after")
        try:
            if not root.is_absolute() or root.resolve(strict=True) != root:
                raise Denied
            items = [(v.intent, v.opening, v.closing) for v in self.verified]
            if last is not None:
                items.append(last)
            for ordinal, (intent, opening, closing) in enumerate(items, 1):
                if intent.ordinal != ordinal:
                    raise Denied
                for phase, sample in zip(phases, (opening, closing), strict=True):
                    standing_checkpoint.guard_cut(
                        self.monitor, self.target, intent, phase, sample.sequence
                    )
            # Also check empty intervals and the unoffered tail. Neither has
            # an observation in the business ledger to reconcile against.
            turns = self.monitor.watch.binding.window.turns
            unused = {
                standing_checkpoint.cut_path(root, self.target, i, phase)
                for i in range(len(items) + 1, turns + 1)
                for phase in phases
            }
            if unused.intersection(root.iterdir()):
                raise Denied
        except Exception:
            raise Denied from None

    @classmethod
    def recover(
        cls, monitor: Monitor, target: Target, journal: Inventory, previous: Interval
    ) -> Prior:
        """Only recheck a stopped, sealed interval. Never issue or repair work.

        Earlier checks are in the next work record. For the last one consult
        the original product receipt and both independent readers. Missing
        files, absent results or withdrawals cannot create a new audit marker.
        """
        try:
            watch = monitor.watch
            b = watch.binding
            _context(b, target)
            if (
                b.cycle not in (2, 3, 4, 5, 6, 7, 8, 9, 10)
                or b.cycle in (3, 4, 5, 6, 7, 8, 9, 10)
                and (
                    b.pair_previous is None
                    or previous.history != b.pair_previous[1].history
                )
                or not previous.stopped
                or previous.withdrawn
                or previous.cycle != b.cycle
            ):
                raise Denied
            rows = tuple(r for r in previous.history if r.cycle == b.cycle)
            with watch.reader() as c:
                if b.read(c) != previous:
                    raise Denied
                if not rows:
                    empty = cls(monitor, target, ())
                    empty._cuts()
                    return empty
                last = rows[-1]
                task = standing_tasks.read(c, b, last.ordinal)
            if (
                task is None
                or task.received is None
                or task.observation != last.observation
                or not all(r.closed for r in rows)
            ):
                raise Denied
            before = previous.model_copy(
                update={"history": previous.history[:-1], "stopped": False}
            )
            intent = Intent(
                task.parent,
                task.login,
                task.intent,
                task.lane,
                task.ordinal,
                before.commitment,
            )
            event = standing_checkpoint.restore(intent, monitor)
            work = event.work
            if work is None or work.observation != last.observation:
                raise Denied
            path = watch.directory / work.key
            offer = path.with_suffix(".offer")
            if standing_checkpoint._read(offer, 64) != work.proof(b).encode():
                raise Denied
            settled = standing_checkpoint._read(path.with_suffix(".settled"), 64)
            seal = standing_checkpoint._read(path.with_suffix(".verified"), 64)
            key = intent.key(b)
            opening = journal.recorded(target, intent.lane, key, "before")
            closing = journal.recorded(target, intent.lane, key, "after")
            if opening is None or closing is None:
                raise Denied
            # Reject an incomplete local chain before reopening the final product.
            limit = len(rows) - 1
            earlier: list[Verified] = []
            while event.previous is not None:
                path = watch.directory / (event.previous.work.key + ".verified")
                saved = standing_checkpoint._read(path, 64)
                if len(earlier) >= limit or saved != event.previous.seal.encode():
                    raise Denied
                earlier.append(event.previous)
                event = standing_checkpoint.restore(event.previous.intent, monitor)
            if len(earlier) != limit:
                raise Denied
            prefix = cls(monitor, target, tuple(reversed(earlier)))
            prefix._cuts((intent, opening, closing))
            progress = watch._status(work, offer, previous)
            if progress.state != "verify":
                raise Denied
            value = monitor.result(work)
            if value is None:
                raise Denied
            checked = monitor.inspect(work, progress, value)
            state = Verified(intent, work, checked, opening, closing)
            if (
                not checked.receipt.stopped
                or checked.receipt.withdrawn
                or checked.receipt.proof != task.receipt
                or not checked.receipt.closed <= task.received < last.expires
                or settled != checked.seal.encode()
                or seal != state.seal.encode()
            ):
                raise Denied
            prior = cls(monitor, target, (*prefix.verified, state))
            prior._cuts()
            return prior
        except Exception:
            pass
        raise Denied

    def proofs(
        self, previous: Interval, binding: Installation
    ) -> tuple[tuple[Lane, str, Evidence, Evidence], ...]:
        watch = self.monitor.watch
        b = watch.binding
        _context(b, self.target)
        if (
            b.cycle not in (2, 3, 4, 5, 6, 7, 8, 9, 10)
            or previous.cycle != b.cycle
            or binding.cycle != b.cycle + 1
            or b.cycle == 3
            and (
                binding.pair_previous is None
                or b.pair_previous is None
                or b.pair_previous != binding.pair_second
            )
            or b.cycle == 4
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 5
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 6
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_fifth
                or b.pair_fourth != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 7
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_sixth
                or b.pair_fifth != binding.pair_fifth
                or b.pair_fourth != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 8
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_seventh
                or b.pair_sixth != binding.pair_sixth
                or b.pair_fifth != binding.pair_fifth
                or b.pair_fourth != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 9
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_eighth
                or b.pair_seventh != binding.pair_seventh
                or b.pair_sixth != binding.pair_sixth
                or b.pair_fifth != binding.pair_fifth
                or b.pair_fourth != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or b.cycle == 10
            and (
                binding.pair_previous is None
                or b.pair_previous != binding.pair_ninth
                or b.pair_eighth != binding.pair_eighth
                or b.pair_seventh != binding.pair_seventh
                or b.pair_sixth != binding.pair_sixth
                or b.pair_fifth != binding.pair_fifth
                or b.pair_fourth != binding.pair_fourth
                or b.pair_third != binding.pair_third
                or b.pair_second != binding.pair_second
            )
            or not previous.stopped
            or previous.withdrawn
            or b.window.authorization != binding.window.authorization
            or b.intake != (previous.approval, previous.supplement)
            or b.ends != previous.ends
            or b.window.ends != previous.deadline
            or (b.origin, b.trial, b.application, b.owner, b.study, b.gap)
            != (
                binding.origin,
                binding.trial,
                binding.application,
                binding.owner,
                binding.study,
                binding.gap,
            )
        ):
            raise Denied
        if binding.pair_previous is not None and (
            not binding.pair_cycle
            or binding.pair_previous != (b.registration, previous)
            or self.verified
            or b.window.uses != binding.window.uses
            or b.window.turns != binding.window.turns
            or b.window.period_seconds != binding.window.period_seconds
            or b.window.starts >= binding.window.starts
            or b.window.permission == binding.window.permission
            or b.boot == binding.boot
        ):
            raise Denied
        rows = tuple(r for r in previous.history if r.cycle == b.cycle)
        # An expired, unclaimed offer can be counted in the business balance,
        # but cannot prove a completed pair of deployment observations.
        if len(rows) != len(self.verified):
            raise Denied
        self._cuts()
        prior = None
        cuts = []
        # Work and Operator progress committed to the then-live ledger.
        # Recompute those digests without altering the stopped receipt.
        prefix = previous.model_copy(
            update={
                "history": tuple(r for r in previous.history if r.cycle == 1),
                "stopped": False,
            }
        )
        for row, state in zip(rows, self.verified, strict=True):
            work, task, checked = state.work, state.intent, state.result
            event = standing_checkpoint.restore(task, self.monitor)
            path = watch.directory / work.key
            receipt = checked.receipt
            before = prefix.commitment
            prefix = prefix.model_copy(update={"history": (*prefix.history, row)})
            step = checked.progress
            # Reopening the final receipt after stopping changes the head
            # only by its stop flag. Its original verified seal must match.
            expected = previous if receipt.stopped else prefix
            if (
                receipt.stopped
                and row != rows[-1]
                or not row.closed
                or (task.ordinal, task.lane) != (row.ordinal, row.lane)
                or task.ledger != before
                or step.state != "verify"
                or step.observation != row.observation
                or step.ledger != expected.commitment
                or (step.charged_http, step.charged_bytes) != prefix.reserved
                or row.expires != work.item.evidence.manifest.order.deadline
                or event.work != work
                or event.previous != prior
                or checked.marker != work.proof(b)
                or checked.parent != task.parent
                or not receipt.bound_result
                or receipt.withdrawn
                or b.requires_client(row.lane)
                and not receipt.client_receipt
                or row.observation != work.observation
                or (receipt.observation, receipt.ordinal, receipt.lane)
                != (row.observation, row.ordinal, row.lane)
                or (receipt.charged_http, receipt.charged_bytes)
                != (row.http, row.bytes)
                or not state.opening.through <= receipt.closed <= state.closing.sampled
                or state.closing.through > binding.window.starts
                or standing_checkpoint._read(path.with_suffix(".offer"), 64)
                != checked.marker.encode()
                or standing_checkpoint._read(path.with_suffix(".settled"), 64)
                != checked.seal.encode()
                or standing_checkpoint._read(path.with_suffix(".verified"), 64)
                != state.seal.encode()
            ):
                raise Denied
            cuts.append((row.lane, task.key(b), state.opening, state.closing))
            prior = state
        return tuple(cuts)

    def delivery(
        self, previous: Interval, binding: Installation, opening: Interval
    ) -> PriorDelivery:
        """Recheck the old product and its exact policy before the first offer.

        The controller still checks Admission.activity and the review pin.
        A fresh opening cannot change what the last delivery had to prove.
        """
        try:
            binding.check()
            old = self.monitor.watch.binding
            if (
                binding.cycle != 3
                or not binding.client_delivery
                or binding.intake is None
                or binding.registration == old.registration
                or binding.intake[0] == previous.approval
                or binding.intake[1] != previous.supplement
                or opening.cycle != binding.cycle
                or (opening.approval, opening.supplement) != binding.intake
                or opening.ends != binding.ends
                or opening.deadline != binding.window.ends
                or opening.stopped
                or opening.withdrawn
                or opening.history != previous.history
                or not self.proofs(previous, binding)
            ):
                raise Denied
            last = self.verified[-1]
            result = PriorDelivery(
                old,
                last.work,
                last.result,
                last.result.seal,
                binding,
                opening.commitment,
            )
            result.check(binding, opening, previous.history[-1])
            return result
        except Exception:
            pass
        raise Denied


@dataclass(frozen=True, repr=False)
class Admission:
    """One approved installation. Supply its independent pin at every boundary."""

    plan: Extension
    renewal: Renewal
    binding: Installation
    target: Target
    prior: Prior | None = None
    followon: tuple[FollowOn, FollowOnRecord] | None = None
    second: Prior | None = None
    third: Prior | None = None
    fourth: Prior | None = None
    fifth: Prior | None = None
    sixth: Prior | None = None
    seventh: Prior | None = None
    eighth: Prior | None = None
    ninth: Prior | None = None

    def _grant(self) -> tuple[Extension | FollowOn, Renewal]:
        """Select the reviewed clock. Never retry a failed check with SC157."""
        if type(self.plan) is not Extension or type(self.renewal) is not Renewal:
            raise Denied
        pair = self.followon
        if pair is None:
            return self.plan, self.renewal
        if type(pair) is not tuple or len(pair) != 2:
            raise Denied
        plan, record = pair
        if (
            type(plan) is not FollowOn
            or type(record) is not FollowOnRecord
            or plan.extension != self.plan
            or plan.renewal != self.renewal
        ):
            raise Denied
        return plan, record

    def pin(self) -> str:
        plan, record = self._grant()
        prior = self.prior
        current = digest(
            (
                "standing-renewed-admission-v1"
                if self.followon is None
                else "standing-renewed-admission-v2",
                plan.evidence,
                record.recorded.isoformat(),
                _context(self.binding, self.target),
                None
                if prior is None
                else (
                    _context(prior.monitor.watch.binding, prior.target),
                    [v.seal for v in prior.verified],
                ),
            )
        )
        # Each new predecessor extends the original digest without repinning it.
        for tag, old in (
            ("standing-final-pair-v1", self.second),
            ("standing-continuation-pair-v1", self.third),
            ("standing-successor-pair-v1", self.fourth),
            ("standing-resume-pair-v1", self.fifth),
            ("standing-reentry-pair-v1", self.sixth),
            ("standing-return-pair-v1", self.seventh),
            ("standing-tenth-pair-v1", self.eighth),
            ("standing-eleventh-pair-v1", self.ninth),
        ):
            if old is not None:
                context = _context(old.monitor.watch.binding, old.target)
                current = digest((tag, current, context))
        return current

    def _previous(self) -> str | None:
        if self.prior is None:
            return None
        intake = self.prior.monitor.watch.binding.intake
        if intake is None:
            raise Denied
        return intake[0]

    def _review(self, reviewed: str, now: datetime) -> str:
        """Verify the pinned installation without assuming an empty GET journal."""
        b = self.binding
        plan, _ = self._grant()
        first = plan.amendment
        w = b.window
        if (
            type(b) is not Installation
            or type(self.target) is not Target
            or b.intake is None
            or b.intake[1] != self.plan.supplement
            or b.ends != plan.until_at
            or (b.origin, b.trial) != (self.plan.origin, self.plan.trial)
            or (b.owner, b.application, b.study, b.gap, w.authorization)
            != (
                first.owner,
                first.application,
                first.study,
                first.gap,
                first.decision,
            )
            or (self.prior is not None) != (b.cycle in (3, 4, 5, 6, 7, 8, 9, 10, 11))
            or (self.second is not None) != (b.cycle in (4, 5, 6, 7, 8, 9, 10, 11))
            or (self.third is not None) != (b.cycle in (5, 6, 7, 8, 9, 10, 11))
            or (self.fourth is not None) != (b.cycle in (6, 7, 8, 9, 10, 11))
            or (self.fifth is not None) != (b.cycle in (7, 8, 9, 10, 11))
            or (self.sixth is not None) != (b.cycle in (8, 9, 10, 11))
            or (self.seventh is not None) != (b.cycle in (9, 10, 11))
            or (self.eighth is not None) != (b.cycle in (10, 11))
            or (self.ninth is not None) != (b.cycle == 11)
            or w.pin
            != reviewed_scope_pin(
                b.trial,
                b.build,
                b.owner,
                b.origin,
                b.application,
                w.permission,
                b.acceptance,
                b.security,
                b.compatibility,
            )
            or reviewed != self.pin()
        ):
            raise Denied
        # A replacement four-task receiver must keep the original first cut.
        # The trusted host separately reconciles unobserved tasks and debits.
        if (
            b.cycle in (3, 4, 5, 6, 7, 8, 9, 10, 11)
            and set(w.uses) == {"name", "profile"}
            and w.turns == 4
            and (
                b.pair_previous is None
                or not b.pair_cycle
                or self.followon is None
                or self.followon[1].first_cycle != 2
                or b.pair_previous[1].history != first.previous.history
            )
        ):
            raise Denied
        if self.prior is not None and self.followon is not None:
            follow = self.followon[1]
            prior_start = self.prior.monitor.watch.binding.window.starts
            recorded = (
                follow.recorded if follow.first_cycle == 2 else self.renewal.recorded
            )
            if prior_start < max(first.previous.ends, recorded):
                raise Denied
            if follow.first_cycle == 3 and prior_start > follow.recorded:
                raise Denied
        if self.second is not None:
            if self.prior is None or self.followon is None or b.pair_second is None:
                raise Denied
            # Reconcile every unobserved interval against its own immediate successor.
            # The final link uses the independently read predecessor in proofs().
            earlier = (
                (self.second, b.pair_second),
                (self.third, b.pair_third),
                (self.fourth, b.pair_fourth),
                (self.fifth, b.pair_fifth),
                (self.sixth, b.pair_sixth),
                (self.seventh, b.pair_seventh),
                (self.eighth, b.pair_eighth),
                (self.ninth, b.pair_ninth),
            )
            later = self.prior.monitor.watch.binding
            if (
                self.prior.target.service != self.target.service
                or first.registration in (b.registration, later.registration)
                or first.original in (w.permission, later.window.permission)
            ):
                raise Denied
            scopes = {first.original, w.permission, later.window.permission}
            boots = {b.boot, later.boot}
            earliest = max(first.previous.ends, self.followon[1].recorded)
            for old, expected in reversed(earlier):
                if old is None:
                    continue
                prior = old.monitor.watch.binding
                cut = later.pair_previous
                if (
                    cut is None
                    or cut != expected
                    or prior.window.starts < earliest
                    or prior.window.permission in scopes
                    or prior.boot in boots
                    or prior.registration == first.registration
                    or old.target.service != self.target.service
                    or old.proofs(cut[1], later)
                ):
                    raise Denied
                scopes.add(prior.window.permission)
                boots.add(prior.boot)
                later = prior
        self.target.check(now)
        return b.intake[0]

    def activity(
        self,
        previous: Interval,
        opening: Interval,
        current: Interval,
        reviewed: str,
        now: datetime,
    ) -> tuple[Entry, ...]:
        """Check a fresh live cut against the independently saved opening.

        Use the original stopped predecessor and confirm receipt on restart.
        Never truncate the live ledger to manufacture either receipt. The
        controller still checks the task, deployment journal and independent
        result before advancing. This check cannot authorize a retry.
        """
        try:
            self._review(reviewed, now)
            self._compare(previous, opening, now)
            if self.prior is not None:
                # Equal prefixes alone do not prove the previous cycle's results.
                self.prior.proofs(previous, self.binding)
            w = self.binding.window
            prefix = opening.history
            encoded = current.model_dump_json(warnings="error")
            rows = current.history[len(prefix) :]
            if (
                type(current) is not Interval
                or Interval.model_validate_json(encoded) != current
                or current.history[: len(prefix)] != prefix
                or current.model_copy(update={"history": prefix}) != opening
                or len(rows) > w.turns
                or any(
                    row.cycle != opening.cycle
                    or LANES[row.lane] not in w.uses
                    or row.expires <= w.starts
                    or row.search_failed is True
                    for row in rows
                )
                or not all(row.closed for row in rows[:-1])
            ):
                raise Denied
            return rows
        except Exception:
            pass
        raise Denied

    def check(
        self, previous: Interval, journal: Inventory, reviewed: str, now: datetime
    ) -> int:
        """Read-only reconciliation. Return remaining GETs, before this cycle."""
        try:
            if type(journal) is not Inventory:
                raise Denied
            approval = self._review(reviewed, now)
            b = self.binding
            prior = self.prior
            w = b.window
            plan, record = self._grant()
            plan.before_enrol(
                record,
                previous,
                approval,
                now,
                cycle=b.cycle,
                starts=w.starts,
                deadline=w.ends,
                previous_approval=self._previous(),
                second=b.pair_second[1] if b.pair_second else None,
                third=b.pair_third[1] if b.pair_third else None,
                fourth=b.pair_fourth[1] if b.pair_fourth else None,
                fifth=b.pair_fifth[1] if b.pair_fifth else None,
                sixth=b.pair_sixth[1] if b.pair_sixth else None,
                seventh=b.pair_seventh[1] if b.pair_seventh else None,
                eighth=b.pair_eighth[1] if b.pair_eighth else None,
                ninth=b.pair_ninth[1] if b.pair_ninth else None,
            )
            return journal.preflight(
                self.target,
                now,
                second=self.second.target if self.second else None,
                third=self.third.target if self.third else None,
                fourth=self.fourth.target if self.fourth else None,
                fifth=self.fifth.target if self.fifth else None,
                sixth=self.sixth.target if self.sixth else None,
                seventh=self.seventh.target if self.seventh else None,
                eighth=self.eighth.target if self.eighth else None,
                ninth=self.ninth.target if self.ninth else None,
                previous=prior.target if prior else None,
                verified=prior.proofs(previous, b) if prior else (),
                planned=w.turns,
            )
        except Exception:
            pass
        raise Denied

    def _compare(self, previous: Interval, current: Interval, at: datetime) -> None:
        b = self.binding
        if b.intake is None:
            raise Denied
        plan, record = self._grant()
        plan.confirm(
            record,
            previous,
            current,
            b.intake[0],
            at,
            cycle=b.cycle,
            starts=b.window.starts,
            deadline=b.window.ends,
            previous_approval=self._previous(),
            second=b.pair_second[1] if b.pair_second else None,
            third=b.pair_third[1] if b.pair_third else None,
            fourth=b.pair_fourth[1] if b.pair_fourth else None,
            fifth=b.pair_fifth[1] if b.pair_fifth else None,
            sixth=b.pair_sixth[1] if b.pair_sixth else None,
            seventh=b.pair_seventh[1] if b.pair_seventh else None,
            eighth=b.pair_eighth[1] if b.pair_eighth else None,
            ninth=b.pair_ninth[1] if b.pair_ninth else None,
        )

    def enrol(
        self, c: Connection, previous: Interval, journal: Inventory, reviewed: str
    ) -> None:
        """Rollback both writes on any mismatch, including a late, wrong cycle."""
        if not c.in_transaction() or self.binding.intake is None:
            raise Denied
        b = self.binding
        w = b.window
        args = dict(
            command=b.registration,
            scope=w.permission,
            decision=w.authorization,
            approval=self.binding.intake[0],
            supplement=self.plan.supplement,
            origin=b.origin,
            owner=b.owner,
            app=b.application,
            build=b.build,
            security=b.security,
            compatibility=b.compatibility,
            risk=b.acceptance,
            isolation=b.check(),
            starts=w.starts,
            deadline=w.ends,
            turns=w.turns,
            purpose=w.scope_code,
            period=w.period_seconds,
        )
        with c.begin_nested():
            self.check(previous, journal, reviewed, _now(c))
            if (
                c.scalar(_SCOPE, args) is not True
                or c.scalar(_ENABLE, args) is not True
            ):
                raise Denied
            data = c.scalar(_CUT, args)
            current = Interval.model_validate_json(json.dumps(data, allow_nan=False))
            self._compare(previous, current, _now(c))

    def confirm(
        self, c: Connection, previous: Interval, journal: Inventory, reviewed: str
    ) -> Interval:
        """New Operator read-only cut, also used on lost commit acknowledgement."""
        current = self.binding.read(c)
        now = _now(c)
        self.check(previous, journal, reviewed, now)
        self._compare(previous, current, _now(c))
        return current


def _now(c: Connection) -> datetime:
    now, ready = c.exec_driver_sql(
        "SELECT clock_timestamp(), current_user=session_user "
        "AND NOT pg_is_in_recovery()"
    ).one()
    if ready is not True or not isinstance(now, datetime):
        raise Denied
    return now

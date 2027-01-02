"""Local front end for the independent standing observer.

Import from a reviewed Windows launcher. No account discovery, credentials
file, browser automation, general API client or automatic operation on import.
The scheduler owns the authenticated task and result channel. The desktop
process never runs the business request.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from threading import Event, Lock, Thread
from typing import Never

from game_market_intel.api.bff_standing_monitor import Monitor, Outcome, Pending
from game_market_intel.api.bff_standing_watch import Transaction, Watch, Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.storage.postgresql.standing_history import Interval

from .render_credential import Entry, _open, current
from .standing_control import Controller, Intent, Verified
from .standing_inventory import Evidence, Inventory, Startup, Unobserved, _pin
from .standing_observation import Failure, validated
from .standing_render import Plan, Reader


@dataclass(frozen=True, slots=True, repr=False)
class Review:
    """Receipt from a separate permission check, never a claim made by the key."""

    source: str
    root: str
    service: str
    decision: str
    deployment: str
    permissions: tuple[str, ...]
    checked: datetime
    until: datetime
    saved: Entry | None = None
    startup: str | None = None

    def pin(self) -> str:
        return digest(
            [
                "standing-key-review-v1",
                self.source,
                self.root,
                self.service,
                self.decision,
                self.deployment,
                self.permissions,
                self.checked.isoformat(),
                self.until.isoformat(),
                *([self.saved.pin()] if self.saved is not None else []),
                *([self.startup] if self.startup is not None else []),
            ]
        )

    def check(self, plan: Plan, now: datetime) -> None:
        t = plan.target
        t.check(now)
        home = plan.directory
        if (
            not _pin(self.source)
            or not home.is_absolute()
            or home.resolve(strict=True) != home
            or not home.is_dir()
            or home.is_symlink()
            or home.is_junction()
            or self.root != digest(str(home))
            or (home / "authority").is_symlink()
            or (home / "authority").read_bytes()
            != Inventory.segment(
                home, self.decision, self.service, plan.retained
            ).root.encode("ascii")
            or self.service != t.service
            or self.saved is not None
            and self.saved.scope.service != t.service
            or self.decision != t.decision
            or self.deployment != t.deployment
            or self.startup != (t.witness() if isinstance(t.created, Startup) else None)
            or self.permissions != ("services:read", "deploys:read")
            or self.checked.utcoffset() != UTC.utcoffset(None)
            or self.until.utcoffset() != UTC.utcoffset(None)
            or not self.checked <= now < min(t.until, self.until)
            or plan.permissions != self.pin()
        ):
            raise Unobserved()


@dataclass(frozen=True, slots=True, repr=False)
class EventTask:
    """Recover an exact saved Work, or prepare and save a new one before use."""

    intent: Intent
    monitor: Monitor
    previous: Verified | None
    work: Work | None


@dataclass(frozen=True, slots=True, repr=False)
class Intake:
    """One pinned monitor. Only notifications, never commands, come from wake."""

    monitor: Monitor
    wake: Callable[[Event], bool]
    notify_names: bool = False
    notify_profiles: bool = False
    notify_identity: bool = False
    notify_prepared: bool = False
    bound: tuple[Plan, ClientReceiver] | None = None

    def matches(self, plan: Plan) -> bool:
        binding = self.monitor.watch.binding
        if self.bound is None:
            return binding.client_delivery is False
        original, receiver = self.bound
        return (
            type(receiver) is ClientReceiver
            and original is plan
            and self.monitor is receiver.monitor
            and self.notify_names is True
            and self.notify_profiles is ("profile" in binding.window.uses)
            and self.notify_identity is ("identity" in binding.window.uses)
            and self.notify_prepared is ("image" in binding.window.uses)
        )

    def notifier(self, intent: Intent) -> Callable[[EventTask, Pending], None] | None:
        from . import standing_queue

        if intent.lane == "name" and self.notify_names is True:
            return standing_queue.wake_name
        if intent.lane == "profile" and self.notify_profiles is True:
            return standing_queue.wake_profile
        if intent.lane == "identity" and self.notify_identity is True:
            return standing_queue.wake_identity
        if intent.lane == "prepared" and self.notify_prepared is True:
            return standing_queue.wake_prepared
        return None


@dataclass(frozen=True, slots=True, repr=False)
class ClientReceiver:
    """Bind authenticated work to the independently reviewed readers.

    Use this monitor for both Plan.active and intake(plan). Only mixed
    schedules needing original product evidence take a separate verifier.
    The host still checks roles, authority and the immutable review.
    """

    watch: Watch
    owner: Transaction
    other: Callable[[Work], Outcome | None] | None = None
    monitor: Monitor = field(init=False)

    def __post_init__(self) -> None:
        from .standing_tasks import receiving_monitor

        try:
            watch = self.watch
            window = watch.binding.window
            uses = set(window.uses)
            if (
                type(watch) is not Watch
                or not callable(watch.current)
                or not callable(watch.prior_audit)
                or not callable(watch.reader)
                or not callable(watch.writer)
                or not callable(self.owner)
                or self.owner in (watch.reader, watch.writer)
                or watch.reader == watch.writer
                or "name" not in uses
                or watch.binding.needs_product_reader != (self.other is not None)
                or window.identities
                or not watch.directory.is_dir()
                or watch.directory.resolve(strict=True) != watch.directory
            ):
                raise Unobserved()
            monitor = receiving_monitor(watch, self.owner, other=self.other)
            object.__setattr__(self, "monitor", monitor)
            return
        except Exception:
            pass
        raise Unobserved()

    def intake(self, plan: Plan) -> Intake:
        from .standing_enrolment import _context

        watch = self.watch
        try:
            target = plan.target
            if (
                type(plan) is not Plan
                or not _pin(plan.permissions)
                or not callable(plan.active)
                or watch.directory == plan.directory.resolve(strict=True)
            ):
                raise Unobserved()
            _context(watch.binding, target)
            target.check(watch.now())
            return self._intake(plan)
        except Exception:
            pass
        raise Unobserved()

    def _intake(self, plan: Plan) -> Intake:
        watch = self.watch
        target = plan.target

        def wake(stop: Event) -> bool:
            # No payload or API call. Only request another authenticated DB scan.
            if stop.is_set():
                return False
            start = watch.now()
            left = (target.until - start).total_seconds()
            if start < target.start or left <= 0 or stop.wait(min(2.0, left)):
                return False
            return not stop.is_set() and start <= watch.now() < target.until

        return Intake(
            self.monitor,
            wake,
            notify_names=True,
            notify_profiles="profile" in watch.binding.window.uses,
            notify_identity="identity" in watch.binding.window.uses,
            notify_prepared="image" in watch.binding.window.uses,
            bound=(plan, self),
        )


@dataclass(frozen=True, slots=True, repr=False)
class Scheduler:
    plan: Plan
    review: Review
    # Supplied separately by the permission verifier. Never persist this
    # in Plan, Work, the review pin, or the inventory journal.
    key_binding: bytes
    trusted: Callable[[Plan], bool]
    authority: Callable[[Intent, Interval], bool]
    compose: Callable[[EventTask, Evidence], Work]
    save: Callable[[EventTask, Work], Work]
    receive: Intake | Callable[[Event], EventTask | None]
    record: Callable[[EventTask, Pending | Verified], None]


def stored_binding(
    plan: Plan,
    review: Review,
    trusted: Callable[[Plan], bool],
    now: Callable[[], datetime],
) -> bytes:
    """In-memory binding for a separately approved immutable local revision."""
    entry = review.saved
    try:
        if entry is not None and trusted(plan) is True:
            review.check(plan, now())
            with _open(entry.scope) as (observed, value):
                if entry == observed and trusted(plan) is True:
                    review.check(plan, now())
                    binding = sha256(review.pin().encode("ascii"))
                    binding.update(value)
                    return binding.digest()
    except Exception:
        pass
    raise Unobserved()


@dataclass(frozen=True, slots=True)
class ReceiverFailure:
    """First cause first. No exception objects, messages, paths or locals."""

    stage: str
    reasons: tuple[str, ...]
    line: int | None = None
    queue: tuple[str, str] | None = None
    queue_cause: tuple[str, str] | None = None
    observation: Failure | None = None
    rule: str | None = None


class ReceiverStopped(Unobserved):
    def __init__(self, session: Session) -> None:
        super().__init__()
        self.first_failure = session.first_failure
        self.cleanup_failed = session.cleanup_failed


def _reasons(error: BaseException) -> tuple[str, ...]:
    allowed = (
        AssertionError,
        KeyError,
        OSError,
        RuntimeError,
        TimeoutError,
        TypeError,
        ValueError,
        Unobserved,
    )
    seen: list[BaseException] = []
    reasons: list[str] = []
    while len(seen) < 6 and not any(error is prior for prior in seen):
        seen.append(error)
        reasons.append(next((c.__name__ for c in allowed if type(error) is c), "other"))
        cause = error.__cause__
        if cause is None and not error.__suppress_context__:
            cause = error.__context__
        if cause is None:
            break
        error = cause
    return tuple(reversed(reasons))


def _receiver_line(error: BaseException) -> int | None:
    tb = error.__traceback__
    while tb and tb.tb_next:
        tb = tb.tb_next
    return tb.tb_lineno if tb else None


def _join_worker(worker: Thread) -> None:
    worker.join(timeout=2)
    if worker.is_alive():
        raise TimeoutError()


class Session:
    """Consume authenticated events in one process. Revocation is terminal."""

    def __init__(
        self,
        scheduler: Scheduler,
        now: Callable[[], datetime],
        alive: Callable[[], bool],
    ) -> None:
        self._alive = alive
        self._jobs = scheduler
        self._now = now
        self._stop = Event()
        self._lock = Lock()
        self._reader: Reader | None = None
        self._started = False
        self._failed = False
        self._failure_lock = Lock()
        self._first_failure: ReceiverFailure | None = None
        self.cleanup_failed = False

    @property
    def first_failure(self) -> ReceiverFailure | None:
        return self._first_failure

    def _fail(self, stage: str, error: BaseException) -> None:
        self._failed = True
        with self._failure_lock:
            if self._first_failure is not None:
                return
            try:
                reasons = _reasons(error)
            except BaseException:
                reasons = ("other",)
            first = ReceiverFailure(stage, reasons)
            self._first_failure = first
            if type(error) is Unobserved:
                first = replace(
                    first,
                    observation=validated(error.observation),
                    rule=error.schedule_rule(),
                )
            if stage == "receive":
                try:
                    from .standing_queue import queue_cause, queue_failure

                    first = replace(first, queue=queue_failure(error))
                    first = replace(first, queue_cause=queue_cause(error))
                except BaseException:
                    pass
            try:
                self._first_failure = replace(first, line=_receiver_line(error))
            except BaseException:
                # Optional source location cannot replace the original cause.
                self._first_failure = first

    def _cleanup(self, stage: str, close: Callable[[], None]) -> None:
        try:
            close()
        except BaseException as error:
            self.cleanup_failed = True
            self._fail(stage, error)

    def __reduce__(self) -> Never:
        raise TypeError("Session cannot be exported.")

    def _trusted(self, plan: Plan) -> bool:
        try:
            intake = self._jobs.receive
            if (
                plan is self._jobs.plan
                and (not isinstance(intake, Intake) or intake.matches(plan))
                and not self._stop.is_set()
                and self._jobs.trusted(plan) is True
            ):
                s = self._jobs
                s.review.check(plan, self._now())
                return (
                    type(s.key_binding) is bytes
                    and len(s.key_binding) == 32
                    and any(s.key_binding)
                    and not self._stop.is_set()
                    and self._alive() is True
                )
        except Exception:
            pass
        return False

    def ready(self) -> bool:
        if not self._trusted(self._jobs.plan):
            self.close()
            return False
        return True

    def _present(self, plan: Plan) -> bool:
        if not self._trusted(plan):
            return False
        entry = self._jobs.review.saved
        if entry is None:
            return True
        try:
            return current(entry.scope) == entry and self._trusted(plan)
        except Exception:
            return False

    def load(self, key: str) -> None:
        if self._jobs.review.saved is not None:
            self.abort()
            raise Unobserved()
        self._load(key)

    def load_saved(self) -> None:
        s = self._jobs
        entry = s.review.saved
        try:
            if entry is not None and not self._started and self.ready():
                with _open(entry.scope) as (observed, value):
                    if entry == observed and self.ready():
                        self._load(value.decode("ascii"))
                        return
        except Exception:
            pass
        self.abort()
        raise Unobserved()

    def _load(self, key: str) -> None:
        if not self._lock.acquire(blocking=False):
            self.abort()
            raise Unobserved()
        try:
            s = self._jobs
            if (
                not self._started
                and self.ready()
                and type(key) is str
                and 16 <= len(key) <= 512
                and compare_digest(
                    s.key_binding,
                    sha256((s.review.pin() + key).encode("ascii")).digest(),
                )
            ):
                self._reader = Reader(s.plan, key, self._present, self._now)
                if self.ready():
                    self._started = True
                    return
        except Exception:
            pass
        finally:
            self._lock.release()
        self.close()
        raise Unobserved()

    def abort(self) -> None:
        self._failed = True
        self.close()

    def close(self) -> None:
        self._stop.set()
        reader, self._reader = self._reader, None
        if reader is not None:
            self._cleanup("reader-close", reader.close)

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def wait_closed(self) -> bool:
        return self._stop.wait(0.06)

    @property
    def failed(self) -> bool:
        return self._failed

    def run(self) -> None:
        if not self._lock.acquire(blocking=False):
            self.abort()
            return
        stage = "start"
        try:
            s = self._jobs
            reader = self._reader
            if reader is None:
                raise Unobserved()
            previous: Verified | None = None
            scan = True
            signalled: set[str] = set()
            while self.ready():
                stage = "receive"
                event: EventTask | None
                if isinstance(s.receive, Intake):
                    from .standing_queue import Idle, receive

                    if not scan and s.receive.wake(self._stop) is not True:
                        return
                    scan = False
                    if not self.ready():
                        return
                    queue = Controller(s.receive.monitor, reader, s.authority)
                    item = receive(queue, previous)
                    if isinstance(item, Idle):
                        if item.finished:
                            return
                        continue
                    event = item
                else:
                    event = s.receive(self._stop)
                if event is None or not self.ready():
                    return
                if isinstance(s.receive, Intake):
                    if event.monitor is not s.receive.monitor:
                        raise Unobserved()
                elif event.monitor.watch.binding.client_delivery:
                    raise Unobserved()
                control = Controller(event.monitor, reader, s.authority)
                work = event.work
                if work is None:
                    stage = "prepare"
                    original = event
                    proposed = control.prepare(
                        event.intent,
                        lambda sample: s.compose(original, sample),
                        event.previous,
                    )
                    if not self.ready():
                        return
                    stage = "checkpoint"
                    if isinstance(s.receive, Intake):
                        from .standing_checkpoint import save

                        work = save(event, proposed)
                    else:
                        work = s.save(event, proposed)
                    if work != proposed or not self.ready():
                        raise Unobserved()
                    event = replace(event, work=work)
                if not self.ready():
                    return
                stage = "advance"
                state = control.advance(event.intent, work, event.previous)
                # The independent readback can outlive this receiver.
                stage = "authority"
                if isinstance(s.receive, Intake) and not self._present(s.plan):
                    raise Unobserved()
                if (
                    isinstance(s.receive, Intake)
                    and isinstance(state, Pending)
                    and state.phase == "offered"
                    and work.key not in signalled
                    and (notify := s.receive.notifier(event.intent)) is not None
                ):
                    if not self.ready():
                        return
                    stage = "notify"
                    notify(event, state)
                    signalled.add(work.key)
                if isinstance(state, Verified) and isinstance(s.receive, Intake):
                    from .standing_queue import record_close

                    stage = "seal"
                    publish = record_close(event, state)
                else:
                    publish = True
                if publish:
                    stage = "authority"
                    if isinstance(s.receive, Intake) and not self._present(s.plan):
                        raise Unobserved()
                    stage = "record"
                    s.record(event, state)

                if isinstance(state, Verified):
                    previous = state
                    # A new task may have arrived before the previous close
                    # was recovered. Read once before waiting for another wake.
                    scan = True
                    if (
                        state.intent.ordinal == event.monitor.watch.binding.window.turns
                        and isinstance(s.receive, Intake)
                    ):
                        return
                elif state.phase == "stopped":
                    stage = "stopped"
                    raise Unobserved()
        except BaseException as error:
            self._fail(stage, error)
        finally:
            try:
                self._cleanup("session-close", self.close)
            finally:
                self._lock.release()


def serve(scheduler: Scheduler) -> None:
    """Only run inside an isolated, dedicated foreground desktop process."""
    if sys.platform != "win32" or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise Unobserved()
    from tkinter import ttk

    from .database_window import Parent, PrivateRoot

    logging.disable(sys.maxsize)
    parent = Parent()
    root = None
    session = Session(scheduler, lambda: datetime.now(UTC), parent.alive)
    worker = Thread(target=session.run, daemon=True)
    try:
        if not session.ready():
            raise Unobserved()
        root = PrivateRoot()
        root.title("GameMarketLens · Render 只读观察")
        body = ttk.Frame(root, padding=18)
        body.grid()
        deadline = min(scheduler.review.until, scheduler.plan.target.until)
        ttk.Label(
            body, text="仅限当前部署和实例清单。关闭结束观察，保留本机已保存项。"
        ).grid(row=0, columnspan=2)
        ttk.Label(body, text=f"截止 UTC {deadline:%Y-%m-%d %H:%M:%S}").grid(
            row=1, columnspan=2
        )
        entry = ttk.Entry(body, show="*", exportselection=False, width=52)
        entry.grid(row=2, columnspan=2, pady=12)
        entry.focus_set()
        status = ttk.Label(body, text="请在此输入本次已核验的只读密钥")
        status.grid(row=3, columnspan=2)

        def start(*_: object) -> None:
            if session.stopped or worker.ident is not None:
                return
            try:
                session.load(entry.get())
            finally:
                entry.delete(0, "end")
                entry.configure(state="disabled")
                submit.configure(state="disabled")
            status.configure(text="正在观察。无需逐笔输入。")
            worker.start()

        def cancel(*_: object) -> None:
            session.close()

        submit = ttk.Button(body, text="启动只读观察", command=start)
        submit.grid(row=4, column=0, pady=8)
        stop = ttk.Button(body, text="结束观察并关闭", command=cancel)
        stop.grid(row=4, column=1)
        root.bind("<Return>", start)
        root.bind("<Escape>", cancel)
        if scheduler.review.saved is not None:
            entry.grid_remove()
            submit.grid_remove()
            root.unbind("<Return>")
            stop.focus_set()
            session.load_saved()
            status.configure(text="正在观察。仅使用本机已核对的 Render 只读项。")
            worker.start()
        root.protocol("WM_DELETE_WINDOW", cancel)

        def fail(*details: object) -> None:
            if len(details) > 1 and isinstance(details[1], BaseException):
                session._fail("desktop-callback", details[1])
            session.abort()

        root.report_callback_exception = fail
        while parent.alive() and session.ready():
            root.update()
            if session.wait_closed():
                break
    except Exception as error:
        session._fail("desktop", error)
    finally:
        session._cleanup("session-close", session.close)
        if root is not None:
            session._cleanup("desktop-close", root.destroy)
        try:
            if worker.ident is not None:
                session._cleanup("worker-join", lambda: _join_worker(worker))
        finally:
            session._cleanup("parent-close", parent.close)
    if session.failed:
        raise ReceiverStopped(session)

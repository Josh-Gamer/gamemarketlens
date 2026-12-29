"""Restart one observer job from its protected, append-only local directory.

The scheduler supplies the current authenticated intent again. A checkpoint
contains typed observation metadata and optionally the preceding verified
receipt, never an event source, login proof, API key or product content.
The protected directory remains a trust boundary. A checksum detects damage,
it does not authenticate a scheduler or replace the independent checks.
"""

from __future__ import annotations

import os
from hashlib import sha256
from pathlib import Path

from pydantic import TypeAdapter

from game_market_intel.api.bff_standing_monitor import Monitor
from game_market_intel.api.bff_standing_watch import Work
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest

from .standing_control import Intent, Verified
from .standing_inventory import Phase, Target, Unobserved, _mark, _pin
from .standing_session import EventTask

_TARGET = TypeAdapter(Target)
_RECORD = TypeAdapter(tuple[Intent, Work, Verified | None])
# Two observations (98,304 bytes each) plus typed commitments and timestamps.
_LIMIT = 256 * 1024


def _read(path: Path, limit: int) -> bytes:
    if (
        path.is_symlink()
        or not path.is_file()
        or path.stat().st_nlink != 1
        or path.stat().st_size > limit
    ):
        raise Unobserved()
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit:
        raise Unobserved()
    return data


def cut_path(root: Path, target: Target, ordinal: int, phase: Phase) -> Path:
    # A changed parent or deployment must not create another slot.
    slot = digest(["standing-cut-v1", target.decision, target.cycle, ordinal, phase])
    return root / (slot + ".cut")


def guard_cut(
    monitor: Monitor,
    target: Target,
    intent: Intent,
    phase: Phase,
    sequence: int,
    *,
    reserve: bool = False,
) -> None:
    """Fence one client slot independently of a restorable inventory."""
    watch = monitor.watch
    path = cut_path(watch.directory, target, intent.ordinal, phase)
    job = intent.key(watch.binding)
    context = _TARGET.dump_python(target, mode="json", warnings="error")
    binding = digest([path.stem, context, job, sequence])
    if reserve:
        # A crash between the two exclusive writes requires reconciliation.
        _mark(path, binding)
    if _read(path, 64) != binding.encode("ascii"):
        raise Unobserved()


def _frame(event: EventTask, work: Work, payload: bytes) -> bytes:
    watch = event.monitor.watch
    b = watch.binding
    b.check()
    root = watch.directory
    x, t, item = event.intent, work.trigger, work.item
    if (
        not root.is_absolute()
        or root.resolve(strict=True) != root
        or not root.is_dir()
        or root.is_symlink()
        or root.is_junction()
        or b.window.identities
        or item.window != b.window
        or work.parent != (x.parent if b.intake is not None else None)
        or item.ordinal != x.ordinal
        or item.lane != x.lane
        or item.intent != x.intent
        or t.lane != x.lane
        or t.intent != x.intent
        or t.before != x.ledger
        or not all(_pin(v) for v in (t.population, t.reviewer, t.observed))
        or item.previous != t.predecessor
        or item.result != t.proof
        or (event.previous is None) != (x.ordinal == 1)
    ):
        raise Unobserved()
    previous = event.previous
    if previous is not None:
        prior, task, checked = previous.work, previous.intent, previous.result
        task.key(b)
        r, step = checked.receipt, checked.progress
        if (
            prior.item.window != b.window
            or prior.parent != (task.parent if b.intake is not None else None)
            or prior.item.ordinal != x.ordinal - 1
            or task.ordinal != prior.item.ordinal
            or task.ordinal != r.ordinal
            or task.lane != prior.item.lane
            or task.lane != prior.trigger.lane
            or task.lane != r.lane
            or task.intent != prior.item.intent
            or task.intent != prior.trigger.intent
            or task.ledger != prior.trigger.before
            or checked.marker != prior.proof(b)
            or checked.parent != task.parent
            or task.parent == x.parent
            or not r.bound_result
            or b.requires_client(r.lane)
            and not r.client_receipt
            or step.state != "verify"
            or step.observation != r.observation
            or step.observation != prior.observation
            or step.charged_http < r.charged_http
            or step.charged_bytes < r.charged_bytes
            or not all(
                _pin(v) for v in (previous.opening.proof, previous.closing.proof)
            )
            or not previous.result.matches(work)
            or _read(root / (prior.key + ".offer"), 64) != prior.proof(b).encode()
            or _read(root / (prior.key + ".settled"), 64)
            != previous.result.seal.encode()
        ):
            raise Unobserved()
    mark = digest(
        [
            "standing-checkpoint-v1",
            x.key(b),
            work.proof(b),
            sha256(payload).hexdigest(),
        ]
    )
    return mark.encode("ascii") + b"\n" + payload


def _decode(intent: Intent, monitor: Monitor, blob: bytes, expected: str) -> EventTask:
    if len(blob) > _LIMIT:
        raise Unobserved()
    original, work, previous = _RECORD.validate_json(blob[65:])
    event = EventTask(original, monitor, previous, work)
    payload = _RECORD.dump_json((original, work, previous), warnings="error")
    if (
        original != intent
        or work.key != expected
        or _frame(event, work, payload) != blob
    ):
        raise Unobserved()
    return event


def save(event: EventTask, draft: Work) -> Work:
    """Scheduler.save hook. Failure leaves any partial record in place."""
    try:
        if event.work is not None:
            raise Unobserved()
        payload = _RECORD.dump_json(
            (event.intent, draft, event.previous), warnings="error"
        )
        blob = _frame(event, draft, payload)
        checked = _decode(event.intent, event.monitor, blob, draft.key)
        if checked.work != draft or checked.previous != event.previous:
            raise Unobserved()
        home = event.monitor.watch.directory
        for suffix in (".offer", ".settled"):
            if os.path.lexists(home / (draft.key + suffix)):
                raise Unobserved()
        path = home / (draft.key + ".work")
        with path.open("xb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        recovered = restore(event.intent, event.monitor)
        if recovered.work == draft and recovered.previous == event.previous:
            return draft
    except Exception:
        pass
    raise Unobserved()


def restore(intent: Intent, monitor: Monitor) -> EventTask:
    """No fresh registration on a missing record. No transport or DB write."""
    try:
        watch = monitor.watch
        b = watch.binding
        intent.key(b)
        key = Work.slot(
            b.window.permission, intent.ordinal, intent.parent if b.intake else None
        )
        home = watch.directory
        if not home.is_absolute() or home.resolve(strict=True) != home:
            raise Unobserved()
        event = _decode(intent, monitor, _read(home / (key + ".work"), _LIMIT), key)
        marker = home / (key + ".offer")
        if os.path.lexists(marker):
            if event.work is None or _read(marker, 64) != event.work.proof(b).encode():
                raise Unobserved()
        settled = home / (key + ".settled")
        if os.path.lexists(settled):
            if not marker.exists() or not _pin(_read(settled, 64).decode("ascii")):
                raise Unobserved()
        return event
    except Exception:
        pass
    raise Unobserved()

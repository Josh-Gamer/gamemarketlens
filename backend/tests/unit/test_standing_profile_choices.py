"""Four ordered tasks, independent eligibility and no observer I/O."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_intake import debit
from test_standing_previous_cycle import _binding
from test_standing_schedule import Rig

from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_profile_models import ProfileRequest
from game_market_intel.api.bff_search_admission import search_draw
from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.api.bff_standing_delivery import challenge_pin
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.standing_history import Entry
from tools.standing_control import Intent
from tools.standing_inventory import Phase, Unobserved
from tools.standing_schedule import Cycle
from tools.standing_tasks import ProfileChoices, Task

if TYPE_CHECKING:
    from test_standing_result import _response, _rows
else:
    from tests.unit.test_standing_result import _response, _rows

_STEP = timedelta(seconds=1)
_USE = TrialSourceUse(
    stream="igdb",
    version="synthetic-v1",
    storage=False,
    model_text=False,
    model_metrics=False,
    display=True,
    export=False,
)


class Batch:
    def __init__(self, home: Path, gap: timedelta, *, repeat: bool = False) -> None:
        r = self.rig = Rig(home, post_cutoff=True)
        old = r.cycle.watch.binding
        b = _binding(old, old.window.model_copy(update={"turns": 4}))
        target = replace(
            r.cycle.admission.target, scope=b.window.permission, boot=b.boot
        )
        admission = replace(r.cycle.admission, binding=b, target=target)
        self.base = replace(r.cycle, admission=admission, reviewed=admission.pin())
        self.tasks: list[Task] = []
        self.rows: list[Entry] = []
        self.owner: dict[int, AuditReceipt] = {}
        self.client: dict[int, tuple[NameResult, ProfileRequest, str, datetime]] = {}
        self.grants: dict[int, tuple[ProfileRequest, TrialSourceUse]] = {}
        first, second = _rows()
        for n, row in ((1, second), (3, second if repeat else first)):
            at = r.at if n == 1 else r.at + gap + 3 * _STEP
            parent = uuid4()
            child = search_draw(parent)
            charge = debit(2, n, True, "name").model_copy(
                update={"expires": at + 60 * _STEP}
            )
            result = NameResult(_response(first, second))
            query = NameIdentityRequest(
                mode="name", game_name=row.canonical_title, language="en"
            )
            intent = name_pin(query)
            operation = pin(["provider-draw-v1", b.window.pin, str(child)])
            proof = result.proof(operation, intent)
            challenge = challenge_pin(
                target.scope, n, parent, charge.observation, proof, None, None
            )
            received = result.client_receipt(challenge)
            self.owner[n] = AuditReceipt(
                lane="name",
                ordinal=n,
                observation=charge.observation,
                request=child,
                proof=proof,
                phases=15,
                calls=4 + (charge.wikidata_permits or 0),
                reserved=charge.bytes,
                received=948,
                charged_http=charge.http,
                charged_bytes=charge.bytes,
                closed=at + 2 * _STEP,
                stopped=False,
                withdrawn=False,
                client_receipt=pin(["standing-client-receipt-v1", challenge, received]),
            )
            name = r.task.model_copy(
                update={
                    "ordinal": n,
                    "scope": target.scope,
                    "parent": parent,
                    "lane": "name",
                    "intent": intent,
                    "submitted": at,
                    "deadline": charge.expires,
                    "received": at + 3 * _STEP,
                    "receipt": proof,
                    "observation": charge.observation,
                }
            )
            choice = ProfileRequest(
                action="review_profile",
                igdb_id=row.source_game_id,
                selected_title=row.canonical_title,
            )
            self.client[n] = result, choice, row.candidate_id, at + 4 * _STEP
            game, title = (
                (9, "Synthetic Lantern") if n == 1 or repeat else (103, "Private game")
            )
            eligible = ProfileRequest(
                action="review_profile", igdb_id=game, selected_title=title
            )
            self.grants[n + 1] = eligible, _USE
            rights = pin(
                [
                    "selected-profile-v1",
                    choice.model_dump(mode="json"),
                    _USE.model_dump(mode="json"),
                ]
            )
            record = debit(2, n + 1, True).model_copy(
                update={"expires": at + 65 * _STEP}
            )
            profile = name.model_copy(
                update={
                    "ordinal": n + 1,
                    "parent": uuid4(),
                    "lane": "profile",
                    "intent": rights,
                    "submitted": at + 5 * _STEP,
                    "deadline": record.expires,
                    "received": at + 8 * _STEP,
                    "receipt": pin(["profile", n]),
                    "observation": record.observation,
                }
            )
            self.tasks.extend((name, profile))
            self.rows.extend((charge, record))

    def restart(self, n: int, phase: Phase = "before") -> tuple[Cycle, Intent]:
        r = self.rig
        tasks = self.tasks[:n]
        current = tasks[-1]
        opening = self.base.opening
        prefix = (*opening.history, *self.rows[: n - 1])
        prior = opening.model_copy(update={"history": prefix})
        intent = Intent(
            current.parent,
            current.login,
            current.intent,
            current.lane,
            n,
            prior.commitment,
        )
        if phase == "before":
            tasks[-1] = current.model_copy(
                update={"received": None, "receipt": None, "observation": None}
            )
            r.head = prior
            r.at = current.submitted + _STEP
        else:
            assert current.received is not None
            r.head = prior.model_copy(update={"history": (*prefix, self.rows[n - 1])})
            r.at = current.received + _STEP

        def read(sql: object, params: dict[str, object]) -> dict[str, object] | None:
            if "ordinal" not in params:
                assert "provider_interval_receipt" in str(sql)
                return r.head.model_dump(mode="json")
            assert "provider_pending_task" in str(sql)
            pos = params["ordinal"]
            assert isinstance(pos, int)
            return tasks[pos - 1].model_dump(mode="json") if pos <= n else None

        reader = MagicMock()
        c = reader.return_value.__enter__.return_value
        c.in_transaction.return_value = True
        c.exec_driver_sql.return_value.scalar_one.return_value = "on"
        c.scalar.side_effect = read
        watch = replace(
            r.cycle.watch, binding=self.base.admission.binding, reader=reader
        )
        cycle = replace(self.base, watch=watch)
        bound = cycle.bind_profiles(
            audit=lambda task: self.owner.get(task.ordinal),
            client=lambda name, profile: self.client.get(name.ordinal),
            eligibility=self.grants.get,
        )
        return bound, intent

    def active(self, n: int, phase: Phase = "before") -> bool:
        cycle, item = self.restart(n, phase)
        job = item.key(cycle.watch.binding)
        return cycle.active(cycle.admission.target, item.lane, job, phase)


def test_two_pairs_before_and_after_with_fresh_readers(tmp_path: Path) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    for n in range(1, 5):
        assert batch.active(n)
        cycle, intent = batch.restart(n)
        assert cycle.authorized(intent, batch.rig.head)
        assert batch.active(n, "after")
    assert batch.rig.head.reserved == (44, 11673600)
    assert batch.active(4, "after")
    assert batch.rig.head.reserved == (44, 11673600)
    batch.rig.clean()


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_second_profile_requires_elapsed_time_not_just_a_new_period(
    tmp_path: Path, offset: int
) -> None:
    gap = 600 * _STEP + timedelta(microseconds=offset)
    batch = Batch(tmp_path, gap)
    first = batch.tasks[1].received
    assert first is not None
    assert batch.tasks[3].submitted - first == gap
    lease_end = batch.base.admission.binding.window.lease_end(first)
    assert batch.tasks[3].submitted >= lease_end
    assert batch.active(3, "after")
    assert batch.active(4) is (offset > 0)
    batch.rig.clean()


@pytest.mark.parametrize(
    "fault",
    [
        "unreceived",
        "wrong-order",
        "swapped-audit",
        "missing-audit",
        "missing-grant",
        "wrong-grant",
        "no-client",
        "reordered",
        "truncated",
        "same-target",
        "foreign-login",
        "revoked",
    ],
)
def test_takeover_rechecks_both_selections_before_observation(
    tmp_path: Path, fault: str
) -> None:
    batch = Batch(tmp_path, 615 * _STEP, repeat=fault == "same-target")
    assert batch.active(3, "after")
    if fault == "unreceived":
        batch.tasks[2] = batch.tasks[2].model_copy(
            update={"received": None, "receipt": None, "observation": None}
        )
    elif fault == "wrong-order":
        batch.tasks[2] = batch.tasks[2].model_copy(update={"lane": "profile"})
    elif fault == "swapped-audit":
        batch.owner[3] = batch.owner[1]
    elif fault == "missing-audit":
        del batch.owner[1]
    elif fault == "missing-grant":
        del batch.grants[4]
    elif fault == "wrong-grant":
        batch.grants[4] = batch.grants[2]
    elif fault == "no-client":
        del batch.client[1]
    elif fault in ("reordered", "truncated"):
        first, second = _rows()
        rows = (second, first) if fault == "reordered" else (second,)
        _, choice, candidate, at = batch.client[1]
        batch.client[1] = NameResult(_response(*rows)), choice, candidate, at
    elif fault == "foreign-login":
        batch.tasks[1] = batch.tasks[1].model_copy(update={"login": pin("other")})
    elif fault == "revoked":
        batch.rig.authority.return_value = False
    else:
        assert fault == "same-target"
    assert not batch.active(4)
    assert not batch.active(4)
    batch.rig.clean()


@pytest.mark.parametrize("fault", ["revoke", "new-head", "new-task", "expired"])
def test_qualification_does_not_freeze_admission(tmp_path: Path, fault: str) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    cycle, intent = batch.restart(4)
    gate = cycle.allowed
    assert isinstance(gate, ProfileChoices)
    head = batch.rig.head

    def audit(name: Task) -> AuditReceipt | None:
        if name.ordinal == 3:
            if fault == "revoke":
                batch.rig.authority.return_value = False
            elif fault == "expired":
                batch.rig.at = batch.tasks[3].deadline
            elif fault == "new-task":
                reader = cycle.watch.reader
                assert isinstance(reader, MagicMock)
                sql = reader.return_value.__enter__.return_value.scalar
                original = sql.side_effect

                def changed(stmt: object, args: dict[str, object]) -> object:
                    if args.get("ordinal") == 4:
                        return None
                    return original(stmt, args)

                sql.side_effect = changed
            else:
                batch.rig.head = head.model_copy(update={"withdrawn": True})
        return gate.audit(name)

    assert not replace(gate, audit=audit)(intent, head)
    batch.rig.clean()


@pytest.mark.parametrize("phase", ["before", "after"])
def test_four_step_schedule_requires_original_watch(
    tmp_path: Path, phase: Phase
) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    r = batch.rig
    cycle, intent = batch.restart(4, phase)
    gate = cycle.allowed
    assert type(gate) is ProfileChoices
    assert gate.watch is cycle.watch
    assert gate.permitted is r.authority
    target = cycle.admission.target
    r.cycle = cycle
    r.review = replace(r.review, startup=target.witness())
    job = intent.key(cycle.watch.binding)
    jobs = r.jobs(cycle)
    assert jobs.plan.active(target, intent.lane, job, phase)
    assert jobs.authority(intent, r.head) is (phase == "before")
    with pytest.raises(Unobserved):
        cycle.bind_profiles(
            audit=gate.audit, client=gate.client, eligibility=gate.eligibility
        )

    other = replace(cycle.watch)
    assert other is not cycle.watch
    unrestricted = MagicMock(return_value=True)
    for invalid in (
        replace(cycle, allowed=unrestricted),
        replace(cycle, allowed=replace(gate, watch=other)),
    ):
        assert not invalid.active(target, intent.lane, job, phase)
        assert not invalid.authorized(intent, r.head)
        with pytest.raises(Unobserved):
            r.jobs(invalid)
    unrestricted.assert_not_called()
    r.clean()


def test_restarted_profile_rechecks_original_choice_and_permission(
    tmp_path: Path,
) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    r = batch.rig
    first, _ = batch.restart(4)
    r.cycle = first
    target = first.admission.target
    r.review = replace(r.review, startup=target.witness())
    original = batch.client.pop(1)
    restarted, intent = batch.restart(4)
    assert restarted.watch is not first.watch
    job = intent.key(restarted.watch.binding)
    jobs = r.jobs(restarted)
    assert not jobs.plan.active(target, intent.lane, job, "before")
    assert not jobs.authority(intent, r.head)

    batch.client[1] = original
    assert jobs.plan.active(target, intent.lane, job, "before")
    assert jobs.authority(intent, r.head)
    r.authority.return_value = False
    assert not jobs.plan.active(target, intent.lane, job, "before")
    assert not jobs.authority(intent, r.head)
    r.clean()


def test_reversed_profile_scope_cannot_use_generic_permission(tmp_path: Path) -> None:
    batch = Batch(tmp_path, 615 * _STEP)
    r = batch.rig
    cycle, intent = batch.restart(4)
    b = cycle.watch.binding
    window = b.window.model_copy(update={"uses": ("profile", "name")})
    reversed_binding = _binding(b, window)
    assert reversed_binding.window.permission == b.window.permission
    target = replace(cycle.admission.target, boot=reversed_binding.boot)
    admission = replace(cycle.admission, binding=reversed_binding, target=target)
    watch = replace(cycle.watch, binding=reversed_binding)
    generic = MagicMock(return_value=True)
    candidate = replace(
        cycle,
        admission=admission,
        reviewed=admission.pin(),
        watch=watch,
        allowed=generic,
    )
    r.cycle = candidate
    r.review = replace(r.review, startup=target.witness())
    job = intent.key(reversed_binding)
    with pytest.raises(Unobserved):
        r.jobs(candidate)
    assert not candidate.active(target, intent.lane, job, "before")
    assert not candidate.authorized(intent, r.head)
    generic.assert_not_called()
    r.clean()


def test_prior_choice_and_commitment_survive_a_new_name(tmp_path: Path) -> None:
    """Earlier selections remain necessary even during a new search."""
    batch = Batch(tmp_path, 615 * _STEP)
    del batch.client[3]
    assert batch.active(3)
    cycle, intent = batch.restart(3)
    assert cycle.allowed(intent, batch.rig.head)
    wrong = replace(intent, ledger=batch.base.opening.commitment)
    assert not cycle.allowed(wrong, batch.rig.head)
    del batch.client[1]
    assert not batch.active(3)
    batch.rig.clean()

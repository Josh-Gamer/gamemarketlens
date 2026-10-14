"""Real isolated roles: finite append, replay, publication and source custody."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
)
from game_market_intel.research_reports.report_history_validation import (
    PROJECTION_COLUMNS,
)
from game_market_intel.sources.competitive_snapshots import RetainedCompetitiveProfile
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.storage.postgresql.automatic_candidates import (
    append_candidates,
    read_phase,
)
from game_market_intel.storage.postgresql.automatic_collection import register_target
from tools.verification.automatic_candidate_publication import verify as publication
from tools.verification.automatic_plan_pg import transaction
from tools.verification.competition_store_cases import COMMAND, OBSERVATION, QUEUE
from tools.verification.native_identity_pg import snapshot_data


def command(s, proof, receipt, action="inspect", call=None, payload=None):
    result = s.scalar(
        COMMAND,
        dict(
            o=proof.owner,
            r=receipt.report_id,
            run=receipt.run_id,
            action=action,
            stage=call,
            binding=receipt.binding_sha256,
            plan=receipt.plan.model_dump_json(),
            payload=payload,
        ),
    )
    return AutomaticCollectionRun.model_validate_json(json.dumps(result))


def profile(s, proof, receipt, number, *, finish=True):
    ticket = uuid4()
    args = dict(
        o=proof.owner,
        ticket=ticket,
        run=receipt.run_id,
        provider="igdb",
        step=f"competition-igdb-{number}",
        action="enter",
        remaining=114000,
    )
    assert s.scalar(QUEUE, args)["outcome"] == "running"
    s.execute(
        text("SELECT set_config('app.source_turn_id',:t,true)"), dict(t=str(ticket))
    )
    for stage in ("token", "validate", "games", "revoke"):
        call = f"igdb-{number}-{stage}"
        command(s, proof, receipt, "source_dispatch", call)
        command(s, proof, receipt, "source_return", call, OBSERVATION)
        receipt = command(s, proof, receipt, "source_settle", call)
    if finish:
        assert s.scalar(QUEUE, args | dict(action="finish"))["outcome"] == "closed"
    return receipt


def verify(admin, runtime, proofs, originals, new, close):
    proof = proofs[0]
    execution, target, args = new(proof, 0)
    with transaction(runtime, proof) as s:
        initial = register_target(s, execution, target, originals[0], args["run"])
    passed = []
    now = initial.created_at
    source = None
    prior = initial

    def append(s, changes=None):
        if changes is None:
            return append_candidates(s, execution, target, prior, source, now=now)
        # Deliberately altered SQL arguments test the independent database guard.
        with patch(
            "game_market_intel.storage.postgresql.automatic_candidates.risk_command",
            side_effect=lambda session, statement, values: session.scalar(
                statement, values | changes
            ),
        ):
            return append_candidates(s, execution, target, prior, source, now=now)

    def reject(label, callback, *, auth=proof, state="P0001"):
        before = snapshot_data(admin)
        try:
            with transaction(runtime, auth) as s:
                callback(s)
        except DBAPIError as error:
            assert error.orig.sqlstate == state, (label, error.orig.sqlstate)
        else:
            raise AssertionError(label + " was accepted")
        assert snapshot_data(admin) == before, label
        passed.append(label)

    # Even settled receipts cannot expand while their provider turn is open.
    with transaction(runtime, proof) as s:
        unfinished = profile(
            s, proof, initial, initial.plan.profiles[0].igdb_id, finish=False
        )
        now = s.scalar(text("SELECT clock_timestamp()"))
        prior = unfinished
        try:
            append(s)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("active source turn accepted")
        s.rollback()
    passed.append("active target source turn prevents append")

    with transaction(runtime, proof) as s:
        prior = profile(s, proof, initial, initial.plan.profiles[0].igdb_id)
        now = s.scalar(text("SELECT clock_timestamp()"))
    number = prior.plan.profiles[0].igdb_id
    observed = IgdbCompetitiveProfileAdapter().project(
        [
            {
                "id": number,
                "name": "Synthetic target",
                "url": "https://www.igdb.com/games/synthetic-target",
                "summary": "Synthetic independent workshop evidence.",
                "similar_games": [
                    {
                        "id": number + n,
                        "name": f"Synthetic candidate {n}",
                        "url": f"https://www.igdb.com/games/synthetic-candidate-{n}",
                    }
                    for n in range(1, 6)
                ],
            }
        ],
        number,
        retrieved_at=now,
    )
    source = RetainedCompetitiveProfile.retain(observed, prior.plan.profiles[0])
    with transaction(runtime, proof) as s:
        target_read = read_phase(s, execution, target, prior.run_id)
        assert target_read.binding == target and target_read.receipt == prior
    reject(
        "cross-owner phase read",
        lambda s: read_phase(s, execution, target, prior.run_id),
        auth=proofs[1],
    )
    reject(
        "session substitution cannot append",
        lambda s: append(s),
        auth=replace(proof, session=uuid4()),
    )
    for label, changes in (
        ("wrong target parent", dict(target="b" * 64)),
        ("stale receipt inventory", dict(prior="[]")),
        ("different owner", dict(owner=proofs[1].owner)),
        ("different run", dict(run=uuid4())),
        ("missing discovery source bytes", dict(source=None)),
        ("source hash mismatch", dict(source=b"{}")),
        ("unbound source request", dict(requests=[b"{}"])),
    ):
        reject(label, lambda s, changes=changes: append(s, changes))

    before = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        phase = append(s)
        assert phase.binding.phase == "candidates"
        assert [p.igdb_id for p in phase.receipt.plan.profiles] == [
            number + n for n in range(4)
        ]
        assert phase.receipt.deadline_at == prior.deadline_at
        assert phase.receipt.created_at == prior.created_at
        assert phase.receipt.automatic_budget == prior.automatic_budget
        for row in prior.collection_receipts:
            assert row in phase.receipt.collection_receipts
        s.rollback()
    assert snapshot_data(admin) == before
    passed.append(
        "atomic append rollback preserves target, receipts, budget and deadline"
    )

    for label, mutate in (
        (
            "unobserved candidate",
            lambda b: b["plan"]["profiles"][1].update(igdb_id=99999),
        ),
        ("changed source use", lambda b: b["plan"]["profiles"][1].update(export=False)),
        ("renewed plan deadline", lambda b: b["plan"].update(deadline_seconds=1200)),
        ("missing limitation", lambda b: b.update(limitations=[])),
    ):
        altered = phase.binding.model_dump(mode="json")
        mutate(altered)
        reject(
            label,
            lambda s, altered=altered: append(
                s, dict(binding=json.dumps(altered).encode())
            ),
        )

    barrier = Barrier(2)

    def simultaneous(_):
        barrier.wait(10)
        with transaction(runtime, proof) as s:
            return append(s)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first, second = tuple(workers.map(simultaneous, range(2)))
    assert first == second
    assert first.binding == phase.binding
    phase = first
    passed.append("concurrent exact append commits one immutable phase")
    before = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        assert append(s) == phase
        assert read_phase(s, execution, target, prior.run_id) == phase
    assert snapshot_data(admin) == before
    passed.append("lost commit acknowledgement read and replay are write-free")
    reject("changed discovery replay", lambda s: append(s, dict(discovery=b"{}")))
    reject("changed request replay", lambda s: append(s, dict(requests=[b"{}"])))
    reject(
        "old phase cannot dispatch after append",
        lambda s: command(s, proof, prior, "source_dispatch", f"igdb-{number}-token"),
    )
    with admin.connect() as c:
        journal_query = text(
            "SELECT revision,source_deadline_at,deadline_at "
            "FROM gmi.competition_collection_runs WHERE run_id=:r"
        )
        journal = c.execute(journal_query, dict(r=prior.run_id)).one()
        count = c.scalar(
            text(
                "SELECT count(*) FROM gmi.competition_collection_events "
                "WHERE run_id=:r AND action='append_candidates'"
            ),
            dict(r=prior.run_id),
        )
        assert count == 1
    with transaction(runtime, proof) as s:
        evolved = profile(s, proof, phase.receipt, number + 1)
        assert evolved.collection_receipts[0] == prior.collection_receipts[0]
        assert evolved.deadline_at == prior.deadline_at
        s.rollback()
    passed.append(
        "candidate source dispatch uses evolved plan without repeating target"
    )

    for table in ("automatic_collection_candidates", "automatic_collection_discovery"):
        reject(
            "runtime cannot read " + table,
            lambda s, table=table: s.execute(text(f"SELECT * FROM gmi.{table}")),
            state="42501",
        )
        reject(
            "runtime cannot delete " + table,
            lambda s, table=table: s.execute(text(f"DELETE FROM gmi.{table}")),
            state="42501",
        )

    passed.extend(
        publication(admin, runtime, proof, phase, source, originals[0], command)
    )

    # Synthetic admin custody changes are rolled back. Check the internal
    # authority predicate and triggers; no private retained object exists.
    for action in ("expiry", "retirement", "account deletion"):
        with admin.connect() as c:
            tx = c.begin()
            if action == "expiry":
                c.execute(
                    text(
                        "UPDATE gmi.automatic_collection_discovery "
                        "SET retention_until=clock_timestamp()-interval '1 second' "
                        "WHERE run_id=:r"
                    ),
                    dict(r=prior.run_id),
                )
            elif action == "retirement":
                c.execute(
                    text(
                        "UPDATE gmi.automatic_reports SET "
                        + ",".join(f"{name}=NULL" for name in PROJECTION_COLUMNS)
                        + ",research_object_title=NULL,refinement_note=NULL,"
                        "lifecycle_state='user_deleted',retirement_reason='user_deleted',"
                        "retired_at=clock_timestamp() "
                        "WHERE owner_user_id=:o AND report_id=:r"
                    ),
                    dict(o=proof.owner, r=prior.report_id),
                )
            else:
                c.execute(
                    text(
                        "UPDATE gmi.users SET status='deleted',"
                        "deleted_at=clock_timestamp() "
                        "WHERE user_id=:o"
                    ),
                    dict(o=proof.owner),
                )
            count = c.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_collection_discovery "
                    "WHERE run_id=:r"
                ),
                dict(r=prior.run_id),
            )
            assert count == (1 if action == "expiry" else 0)
            count = c.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_collection_candidates "
                    "WHERE run_id=:r"
                ),
                dict(r=prior.run_id),
            )
            assert count == 1
            allowed = c.scalar(
                text(
                    "SELECT gmi.automatic_collection_allowed("
                    ":o,:a,:r,CAST(:p AS jsonb))"
                ),
                dict(
                    o=proof.owner,
                    a=execution.attempt_id,
                    r=prior.run_id,
                    p=phase.receipt.plan.model_dump_json(),
                ),
            )
            assert allowed is False
            tx.rollback()
        passed.append(action + " stops new candidate work and preserves phase audit")
    with admin.connect() as c:
        assert c.execute(journal_query, dict(r=prior.run_id)).one() == journal
    closed = close(proof, phase.receipt)
    assert closed.state == "failed" and closed.deadline_at == initial.deadline_at
    with transaction(runtime, proof) as s:
        recovered = read_phase(s, execution, target, prior.run_id)
        assert recovered.binding == phase.binding and recovered.receipt == closed
    passed.append(
        "phase reconciliation and closure retain charges and original deadline"
    )

    execution, target, args = new(proof, 0)
    with transaction(runtime, proof) as s:
        initial = register_target(s, execution, target, originals[0], args["run"])
        for row in initial.collection_receipts:
            if row.call.stage != "history":
                prior = command(s, proof, initial, "source_release", row.call.call_id)
        now = s.scalar(text("SELECT clock_timestamp()"))
        source = None
        empty = append(s)
    assert len(empty.receipt.plan.profiles) == 1
    assert "Target discovery was unavailable" in empty.binding.limitations[-1]
    assert empty.binding.discovery_sha256 is None
    assert close(proof, empty.receipt).state == "failed"
    passed.append("failed target can freeze no candidates without inventing evidence")
    return passed

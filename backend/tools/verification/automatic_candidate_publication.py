"""Evolved-plan publication against an isolated database and invented evidence."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import (
    CandidateDecision,
    CompetitionBundle,
)
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.storage.postgresql.automatic_candidates import append_candidates
from game_market_intel.storage.postgresql.automatic_collection import register_target
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_fixtures import request_for


def verify_history_only(admin, runtime, proof, execution, target, raw, run):
    """Exercise the real publication gate with no profile/discovery authority."""
    with transaction(runtime, proof) as s:
        initial = register_target(s, execution, target, raw, run)
    assert not initial.plan.profiles and len(initial.plan.histories) == 1
    assert execution.budget.profiles == 0

    def bundle_for(s, receipt):
        now = s.scalar(text("SELECT clock_timestamp()"))
        originals = {receipt.report_id: raw}
        base = build_bundle(
            request_for((raw,), now),
            originals,
            receipt.plan.model_plan.source_grants,
            now=now,
        )
        bundle = CompetitionBundle(
            base=base,
            collected_at=now,
            discovery=None,
            decisions=(),
            profiles=(),
            histories=(),
            collection_limitations=("No usable price history was collected.",),
        )
        return bundle, collection_payload(
            bundle, receipt, expected_base=base, originals=originals, now=now
        )

    baseline = snapshot_data(admin)
    try:
        with transaction(runtime, proof) as s:
            repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
            receipt = repo.collection_command(
                initial.report_id,
                run,
                "release_unused",
                binding=initial.binding_sha256,
                plan=initial.plan,
            )
            _, payload = bundle_for(s, receipt)
            repo.publish_collection(receipt, payload)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
        assert "Automatic publication discovery differs." in str(error.orig)
    else:
        raise AssertionError("Unfrozen empty discovery phase was published.")
    assert snapshot_data(admin) == baseline

    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        phase = append_candidates(s, execution, target, initial, None, now=now)
        assert phase.binding.phase == "candidates"
        assert phase.binding.discovery_sha256 is None
        assert phase.receipt.plan == initial.plan
        assert phase.receipt.collection_receipts == initial.collection_receipts
        assert phase.receipt.automatic_budget == initial.automatic_budget
        assert phase.receipt.deadline_at == initial.deadline_at
    baseline = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        replay = append_candidates(s, execution, target, initial, None, now=now)
        assert replay == phase
    assert snapshot_data(admin) == baseline

    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
        receipt = repo.collection_command(
            initial.report_id,
            run,
            "release_unused",
            binding=phase.receipt.binding_sha256,
            plan=phase.receipt.plan,
        )
        bundle, payload = bundle_for(s, receipt)
        saved = repo.publish_collection(receipt, payload)
        assert saved.state == "collected" and saved.bundle_sha256 == bundle.sha256
        assert saved.deadline_at == initial.deadline_at
        assert all(row.state == "released" for row in saved.collection_receipts)
    with transaction(runtime, proof) as s:
        repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
        assert repo.read_collection_bytes(initial.report_id, run) == payload
    return [
        "history-only execution registers with no profile authority",
        "publication without an empty candidate phase is rejected atomically",
        "empty candidate append preserves history calls, budget and deadline",
        "empty phase lost-acknowledgement replay is write-free",
        "limited original evidence publishes and independently reads without discovery",
    ]


def verify(admin, runtime, proof, phase, source, raw, command):
    initial = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        receipt = command(s, proof, phase.receipt, "release_unused")
        now = s.scalar(text("SELECT clock_timestamp()"))
        originals = {receipt.report_id: raw}
        base = build_bundle(
            request_for((raw,), now),
            originals,
            receipt.plan.model_plan.source_grants,
            now=now,
        )
        bundle = CompetitionBundle(
            base=base,
            collected_at=now,
            discovery=source,
            decisions=tuple(
                CandidateDecision(
                    igdb_id=c.igdb_id,
                    role=None,
                    reason="Synthetic candidate acquisition unavailable.",
                )
                for c in source.content.candidates
            ),
            profiles=(),
            histories=(),
            collection_limitations=phase.binding.limitations,
        )
        payload = collection_payload(
            bundle,
            receipt,
            expected_base=base,
            originals=originals,
            now=now,
        )
        repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
        saved = repo.publish_collection(receipt, payload)
        assert saved.state == "collected" and saved.bundle_sha256 == bundle.sha256
        assert saved.deadline_at == receipt.deadline_at
        assert saved.collection_receipts == receipt.collection_receipts
        assert repo.read_collection_bytes(receipt.report_id, receipt.run_id) == payload
        assert repo.publish_collection(receipt, payload) == saved
        s.rollback()
    assert snapshot_data(admin) == initial
    for change in ("omitted", "changed"):
        try:
            with transaction(runtime, proof) as s:
                receipt = command(s, proof, phase.receipt, "release_unused")
                altered = json.loads(payload)
                if change == "omitted":
                    altered["discovery"] = None
                    altered["decisions"] = []
                else:
                    altered["discovery"]["content"]["candidates"][0]["name"] = "Changed"
                repo = PostgresqlStrategyRepository(s, proof.owner, lambda: None)
                repo.publish_collection(receipt, json.dumps(altered).encode())
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            assert "Automatic publication discovery differs." in str(error.orig)
        else:
            raise AssertionError(change + " discovery was published")
        assert snapshot_data(admin) == initial
    return [
        "evolved candidate bundle validates, publishes, reads and replays atomically",
        "omitted or changed frozen discovery cannot be published",
    ]

"""Joint acquisition after actual acknowledged recovery; synthetic database only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.joint_sources import JointSourceAdmission
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tests.unit.test_joint_game_evidence import scope
from tools.verification.joint_pg_admission import Case
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.report_translation_cases import prepare as prepare_reports


def prepare(resources):
    admin, runtime, _, _, _, _, owners = resources
    # The predecessor deliberately leaves one empty, unclosed synthetic run.
    with admin.begin() as c:
        unfinished = (
            c.execute(
                text(
                    "SELECT operation_id FROM gmi.research_trial_discovery_runs "
                    "WHERE NOT closed"
                )
            )
            .scalars()
            .all()
        )
        assert len(unfinished) == 1
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.research_trial_discovery "
                    "WHERE operation_id=:o"
                ),
                {"o": unfinished[0]},
            )
            == 0
        )
        c.execute(
            text(
                "UPDATE gmi.research_trial_discovery_runs SET closed=true "
                "WHERE operation_id=:o"
            ),
            {"o": unfinished[0]},
        )
        trial = c.scalar(text("SELECT trial_id FROM gmi.research_trials"))
        receipts = c.scalar(
            text("SELECT count(*) FROM gmi.discovery_recovery_receipts")
        )
        assert receipts == 1
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
        for provider in ("wikidata", "steam", "opencritic", "itad"):
            c.execute(
                text(
                    "INSERT INTO gmi.research_trial_sources(trial_id,provider,"
                    "account_reference,permission_snapshot,request_limit,byte_limit) "
                    "VALUES(:t,:p,'synthetic:joint-recovery','{}',1000,100000000)"
                ),
                {"t": trial, "p": provider},
            )
    proofs, _ = prepare_reports(resources)
    with admin.connect() as c:
        now = c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)
    selected = scope(STREAMS, at=now)
    manifest = JointIdentityManifest(
        manifest_id=uuid4(),
        scope=selected,
        verified_at=now,
        expires_at=now + timedelta(hours=1),
    )
    grants = {}
    for provider in ("igdb", "wikidata", "steam", "opencritic", "itad"):
        public = provider in ("wikidata", "steam")
        streams = (
            ("steam_store", "steam_reviews") if provider == "steam" else (provider,)
        )
        grants[provider] = JointSourceGrant(
            grant_id=uuid4(),
            owner_user_id=owners[0],
            provider=provider,
            account_reference=(
                "not_applicable" if public else "synthetic:joint-recovery"
            ),
            window_reference=manifest.manifest_id,
            starts_at=now - timedelta(seconds=1),
            ends_at=now + timedelta(hours=1),
            scope_sha256=selected.sha256,
            request_limit=1000,
            byte_limit=100000000,
            permission_snapshot=JointPermissionSnapshot(
                entitlement="public_no_account" if public else "free_allowance",
                plan="not_applicable" if public else "synthetic:free",
                approval_reference="synthetic:joint-recovery",
                incremental_spend_ceiling=0,
                overage_exposure=False,
                use_versions={stream: "synthetic:use-v1" for stream in streams},
            ),
        )
    with Session(runtime.operator_engine) as s:
        configure_joint_registry(
            s,
            JointRegistryConfiguration(
                owner_user_id=owners[0],
                manifest=manifest,
                grants=tuple(grants.values()),
            ),
        )
        s.commit()
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.research_trial_manifests"
                "(manifest_id,trial_id,revision) "
                "VALUES(:m,:t,1)"
            ),
            {"m": manifest.manifest_id, "t": trial},
        )
    case = Case(runtime, owners[0], proofs[0], manifest, grants["igdb"])
    return case, grants, trial


def source_result(case, grants, run, stream):
    provider = "steam" if stream.startswith("steam_") else stream
    with authorization_scope(case.proof):
        try:
            return JointSourceAdmission(case.factory).command(
                run, "source", grant=grants[provider].grant_id, stream=stream
            )["outcome"]
        except JointStop as error:
            return error.reason


def reproduce(case, grants):
    operation, run = case.start()
    try:
        assert all(
            source_result(case, grants, run, s) == "dispatch_unknown" for s in STREAMS
        )
    finally:
        case.close(operation, run)
    print(
        "SC9 regression reproduced: exact acknowledged recovery "
        "still blocks all six streams",
        flush=True,
    )


def verify(resources, prepared):
    admin, runtime, *_ = resources
    case, grants, trial_id = prepared
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )
    trial = ResearchTrialAdmission(
        lambda owner: factory(owner_user_id=owner),
        trial_id,
        clock=lambda: datetime.now(UTC),
    )
    original = snapshot_data(admin)
    operation, run = case.start()
    try:
        assert all(
            source_result(case, grants, run, s) == "source_ready" for s in STREAMS
        )
        # A new empty discovery operation still blocks joint acquisition; old
        # acknowledgement cannot cover a future active or failed operation.
        pending = uuid4()
        with authorization_scope(case.proof):
            trial.discovery(case.owner, pending, "begin")
        assert source_result(case, grants, run, "igdb") == "dispatch_unknown"
        with authorization_scope(case.proof):
            trial.discovery(case.owner, pending, "close", failed=False)
        assert source_result(case, grants, run, "igdb") == "source_ready"

        admission = JointSourceAdmission(case.factory)
        with authorization_scope(case.proof):
            token, _ = admission.permit(
                run, grants["igdb"].grant_id, "igdb", "token", 8192
            )
        assert source_result(case, grants, run, "igdb") == "dispatch_unknown"
        assert source_result(case, grants, run, "steam_store") == "source_ready"
        with authorization_scope(case.proof):
            admission.command(run, "observe", permit=token, maximum_bytes=10)
            revoke, _ = admission.permit(
                run, grants["igdb"].grant_id, "igdb", "revoke", 1024
            )
            admission.command(run, "observe", permit=revoke, maximum_bytes=0)
            steam, _ = admission.permit(
                run, grants["steam"].grant_id, "steam_store", "store", 1048576
            )
        assert source_result(case, grants, run, "steam_reviews") == "dispatch_unknown"
        assert source_result(case, grants, run, "igdb") == "source_ready"
        with authorization_scope(case.proof):
            admission.command(run, "observe", permit=steam, maximum_bytes=13)
        assert source_result(case, grants, run, "steam_reviews") == "source_ready"
        with admin.connect() as c:
            usage = dict(
                c.execute(
                    text(
                        "SELECT provider,requests_occupied "
                        "FROM gmi.research_trial_sources "
                        "WHERE trial_id=:t"
                    ),
                    {"t": trial_id},
                ).all()
            )
        assert usage["igdb"] == 3 and usage["steam"] == 1
        # Temporarily exhaust only the synthetic Steam allowance, then restore
        # its original ceiling without changing occupied requests or bytes.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_trial_sources "
                    "SET request_limit=requests_occupied "
                    "WHERE trial_id=:t AND provider='steam'"
                ),
                {"t": trial_id},
            )
        assert source_result(case, grants, run, "steam_store") == "quota_exhausted"
        assert source_result(case, grants, run, "igdb") == "source_ready"
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_trial_sources SET request_limit=1000 "
                    "WHERE trial_id=:t AND provider='steam'"
                ),
                {"t": trial_id},
            )
        # Unacknowledged failure remains terminal even though an earlier exact
        # recovery receipt exists. No direct runtime recovery privileges are added.
        failed = uuid4()
        with authorization_scope(case.proof):
            trial.discovery(case.owner, failed, "begin")
            trial.discovery(case.owner, failed, "close", failed=True)
        assert all(
            source_result(case, grants, run, s) == "dispatch_unknown" for s in STREAMS
        )
    finally:
        case.close(operation, run)
    after = snapshot_data(admin)
    receipts = "discovery_recovery_receipts"
    assert after[receipts] == original[receipts]
    for table in ("automatic_reports", "automatic_report_artifacts"):
        assert after[table] == original[table]
    for row in original["research_trial_discovery_runs"]:
        assert row in after["research_trial_discovery_runs"]
    for row in original["research_trial_discovery"]:
        assert row in after["research_trial_discovery"]
    print(
        "SC10 joint recovery: six streams resume; future active/failed work and "
        "unfinished permits block; IGDB cleanup, Steam shared serialization, "
        "independent quotas and retained history/originals PASS",
        flush=True,
    )

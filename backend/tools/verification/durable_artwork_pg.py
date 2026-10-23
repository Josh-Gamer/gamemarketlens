"""Isolated artwork receipts and original ownership; no provider traffic.

Component checks do not stand in for successor startup/catalog acceptance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    digest,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    artwork_snapshot,
)
from game_market_intel.storage.postgresql.durable_artwork_upgrade import (
    install as install_components,
)
from game_market_intel.storage.postgresql.historical_risk_catalog import (
    admit_historical_risk_catalog,
)
from game_market_intel.storage.postgresql.joint_registry import (
    JointRegistryConfiguration,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.automatic_plan_pg import transaction
from tools.verification.durable_artwork_process_cases import verify as process_cases
from tools.verification.durable_artwork_worker_cases import verify as worker_cases
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import canonical
from tools.verification.r6_browser_database import database
from tools.verification.saved_visual_cases import adopt
from tools.verification.saved_visual_pg import ledger, seed


def verify(resources, output):
    admin, runtime, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6hr0072")
            admit_historical_risk_catalog(c)

    try:
        proofs, _base_originals, policy, cost, _admission = prepare(
            resources, output / "foundation", schema_preparation=predecessor
        )
        with admin.connect() as c:
            trial = c.scalar(
                text(
                    "SELECT trial_id FROM gmi.private_research_members "
                    "WHERE enabled GROUP BY trial_id HAVING count(*)=:n"
                ),
                dict(n=len(owners)),
            )
        assert trial is not None

        def factory(owner):
            return PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated, owner_user_id=owner
            )

        admission = PrivateVisualAdmission(factory, trial)
        value = JointReportExport.model_validate_json(canonical("rich-artwork"))
        originals = []
        for index in range(3):
            owner = owners[index % 2]
            run = uuid4()
            report = value.model_copy(
                update=dict(
                    report=value.report.model_copy(
                        update=dict(report_id="report-" + digest(str(run))[:12])
                    )
                )
            )
            originals.append(seed(admin, owner, report, run_id=run))
            now = datetime.now(UTC)
            manifest = JointIdentityManifest(
                manifest_id=uuid4(),
                scope=report.descriptor.scope,
                verified_at=now,
                expires_at=now + timedelta(hours=1),
            )
            with Session(runtime.operator_engine) as session:
                configure_joint_registry(
                    session,
                    JointRegistryConfiguration(
                        owner_user_id=owner,
                        manifest=manifest,
                        grants=(),
                    ),
                )
                session.commit()
            with admin.begin() as c:
                c.execute(
                    text("INSERT INTO gmi.research_trial_manifests VALUES(:m,:t,:r)"),
                    dict(m=manifest.manifest_id, t=trial, r=index + 1),
                )
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            install_components(c)
            tx.rollback()
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            admit_historical_risk_catalog(c)
            c.rollback()
            pg._run_alembic(c, "upgrade", "r6da0073")
        from game_market_intel.api.bff_application_database import (
            admit_application_database,
        )
        from game_market_intel.storage.postgresql.visual_catalog import (
            admit_visual_catalog,
        )

        for category, engine in (
            ("authenticated", runtime.authenticated_engine),
            ("auth", runtime.auth_engine),
            ("pre_auth", runtime.pre_auth_engine),
        ):
            assert admit_application_database(engine, category) == (
                "gml-security-v42-durable-artwork"
            )
        with migration.connect() as c:
            admit_visual_catalog(c, durable=True)
            full = artwork_snapshot(c)
            compact = artwork_snapshot(c, compact=True)
        snapshot = dict(
            full=full,
            compact=compact,
            full_sha256=catalog_fingerprint(full),
            compact_sha256=catalog_fingerprint(compact),
        )
        (output / "candidate-catalog.json").write_text(
            json.dumps(snapshot, indent=2) + "\n", encoding="utf-8"
        )
        passed = ["successor rollback preserves predecessor catalog and rows"]
        fees = ledger(admin)
        passed.extend(
            worker_cases(resources, proofs[1], policy, cost, originals[1], trial)
        )

        def identity(index):
            original = originals[index]
            return (
                owners[index % 2],
                original.report_id,
                hashlib.sha256(original.report_json_bytes).hexdigest(),
                int(original.research_object.canonical_source_id),
            )

        def status(index, use):
            with authorization_scope(proofs[index % 2]):
                return admission.artwork_status(*identity(index), use).model_dump()

        configs = []
        for index in range(3):
            assert status(index, "web") == dict(state="not_started", can_prepare=True)
            with authorization_scope(proofs[index % 2]):
                configs.append(admission.configuration(*identity(index)))
        assert all(config is not None for config in configs)
        passed.append(
            "status-only read does not allocate; unused owner allowance offered"
        )
        barrier = Barrier(2)

        def claim_once():
            claim = uuid4()
            with authorization_scope(proofs[0]):
                barrier.wait(timeout=5)
                return claim, admission.check(configs[0], "web", claim, consume=True)

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(claim_once) for _ in range(2)]
            results = [f.result(timeout=10) for f in futures]
        assert sum(int(ok) for _, ok in results) == 1
        claim = next(claim for claim, ok in results if ok)
        assert status(0, "web") == dict(state="preparing", can_prepare=False)
        with authorization_scope(proofs[0]):
            assert not admission.check(configs[0], "web", uuid4(), consume=True)
            assert admission.record_outcome(
                configs[0], "web", claim, "no_suitable_image"
            )
            assert not admission.record_outcome(
                configs[0], "web", claim, "fetch_failed"
            )
        assert status(0, "web") == dict(state="no_suitable_image", can_prepare=False)
        assert status(0, "pdf") == dict(state="not_started", can_prepare=True)
        passed.append(
            "parallel claims choose one; terminal receipt cannot reset or change"
        )

        # Separate real Python processes; the saved receipt expires naturally.
        passed.append(process_cases(resources, proofs[1], configs[1], trial, output))
        assert status(1, "web") == dict(state="unknown", can_prepare=False)
        assert status(1, "pdf") == dict(state="not_started", can_prepare=True)

        scenario = VisualScenario(game_id=configs[2].game_id)
        credentials = MagicMock(return_value=("synthetic-client", "synthetic-secret"))
        delivery = SavedVisualDelivery(
            configs[2],
            admission,
            credentials,
            lambda: datetime.now(UTC),
            lambda: httpx.MockTransport(scenario.wire),
            record_outcomes=True,
        )
        try:
            with authorization_scope(proofs[0]):
                for use in ("web", "pdf"):
                    with delivery.lease(
                        use,
                        configs[2].report_id,
                        configs[2].canonical_sha256,
                        configs[2].game_id,
                        owners[0],
                        Event(),
                    ) as preparation:
                        bundle = preparation.prepare()
                        reused = preparation.cache_reused
                        assert bundle.images and not reused
                    assert status(2, use) == dict(state="ready", can_prepare=False)
                calls = tuple(scenario.calls)
                for use in ("web", "pdf"):
                    with delivery.lease(
                        use,
                        configs[2].report_id,
                        configs[2].canonical_sha256,
                        configs[2].game_id,
                        owners[0],
                        Event(),
                    ) as preparation:
                        bundle = preparation.prepare()
                        reused = preparation.cache_reused
                        assert bundle.images and reused
                assert tuple(scenario.calls) == calls and credentials.call_count == 2
        finally:
            delivery.close()
        passed.append(
            "Web and PDF saved independently; repeated preparation reuses bytes"
        )
        with transaction(runtime, proofs[1]) as s:
            owner, report, sha, game = identity(2)
            observed = s.scalar(
                text("SELECT gmi.read_saved_artwork_status(:t,:r,:d,:g,'web')"),
                dict(t=trial, r=report, d=sha, g=game),
            )
            assert observed == dict(state="unavailable", can_prepare=False)
        for sql in (
            "SELECT web_outcome FROM gmi.saved_report_visual_admissions",
            "SELECT gmi.require_saved_artwork_original("
            "'report-000000000000',repeat('a',64),true)",
        ):
            try:
                with transaction(runtime, proofs[0]) as s:
                    s.execute(text(sql)).all()
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
            else:
                raise AssertionError("Expanded runtime access")
        passed.append("cross-owner and direct-table/internal-helper access denied")
        with admin.connect() as c:
            saved = c.execute(
                text(
                    "SELECT web_outcome->>'state',pdf_outcome->>'state',"
                    "octet_length(web_cache),octet_length(pdf_cache),"
                    "encode(sha256(web_cache),'hex'),encode(sha256(pdf_cache),'hex'),"
                    "web_outcome->>'claim'=claims->'web'->>'claim',"
                    "pdf_outcome->>'claim'=claims->'pdf'->>'claim' "
                    "FROM gmi.saved_report_visual_admissions WHERE admission_id=:id"
                ),
                dict(id=configs[2].admission_id),
            ).one()
        assert saved[0:2] == ("ready", "ready")
        assert all(value > 0 for value in saved[2:4])
        assert all(len(value) == 64 for value in saved[4:6])
        assert saved[6:8] == (True, True)
        (output / "saved-readback.json").write_text(
            json.dumps(list(saved)) + "\n", encoding="utf-8"
        )
        adopt(runtime, configs[2], "close")
        assert status(2, "web") == dict(state="revoked", can_prepare=False)
        assert ledger(admin) == fees
        with admin.connect() as c:
            readback = c.execute(
                text(
                    "SELECT report_id,claims ? 'web',claims ? 'pdf',"
                    "web_outcome->>'state',pdf_outcome->>'state',"
                    "octet_length(web_cache),octet_length(pdf_cache),closed "
                    "FROM gmi.saved_report_visual_admissions ORDER BY report_id"
                )
            ).all()
        result = dict(
            passed=passed,
            readback=[list(row) for row in readback],
            fees_unchanged=True,
            real_provider_calls=0,
            successor_catalog_acceptance="passed; exact Alembic and startup",
        )
        (output / "result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    with installed_offline_cli_guards(), database(args.container) as resources:
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()

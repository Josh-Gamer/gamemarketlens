"""Report-owned image custody on fictional PostgreSQL and MockTransport only.

This component test exercises real restricted repositories, claims and saved
reads. It does not bypass or claim HTTP/startup catalog admission.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.publication.durable_visual_codec import (
    decode_bundle,
    encode_bundle,
)
from game_market_intel.publication.saved_image_read import SavedImageRead
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    digest,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.storage.postgresql.joint_registry import (
    JointRegistryConfiguration,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.private_visual_admission import (
    PrivateVisualAdmission,
)
from game_market_intel.storage.postgresql.report_custody_upgrade import (
    install as install_components,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import prepare
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import canonical
from tools.verification.saved_visual_cases import adopt, configuration
from tools.verification.saved_visual_pg import ledger, seed


def age_fixture(admin, config, days):
    """Displace only fictional image dates, never auth clocks or production data."""
    shift = timedelta(days=days)
    aged = replace(
        config,
        starts_at=config.starts_at - shift,
        ends_at=config.ends_at - shift,
        display_ends_at=(
            config.display_ends_at - shift
            if config.display_ends_at is not None
            else None
        ),
    )
    with admin.begin() as connection:
        caches = connection.execute(
            text(
                "SELECT web_cache,pdf_cache FROM gmi.saved_report_visual_admissions "
                "WHERE admission_id=:id"
            ),
            dict(id=config.admission_id),
        ).one()
        encoded = []
        for payload in caches:
            bundle = decode_bundle(payload, config)
            images = tuple(
                replace(
                    image,
                    provenance=replace(
                        image.provenance,
                        fetched_at=(
                            datetime.fromisoformat(image.provenance.fetched_at) - shift
                        ).isoformat(),
                    ),
                )
                for image in bundle.images
            )
            encoded.append(encode_bundle(replace(bundle, images=images), aged))
        connection.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions "
                "SET configuration=CAST(:d AS jsonb),starts_at=:s,ends_at=:e,"
                "display_ends_at=:r,web_cache=:w,pdf_cache=:p WHERE admission_id=:id"
            ),
            dict(
                id=config.admission_id,
                d=json.dumps(aged.document()),
                s=aged.starts_at,
                e=aged.ends_at,
                r=aged.display_ends_at,
                w=encoded[0],
                p=encoded[1],
            ),
        )
    return aged


def verify(resources, output):
    admin, runtime, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )

    def predecessor(_resources, _output):
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6ar0064")

    try:
        proofs, *_ = prepare(resources, output, schema_preparation=predecessor)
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

        value = JointReportExport.model_validate_json(canonical("rich-artwork"))
        originals = []
        for index, owner in enumerate((owners[1], owners[0], owners[1])):
            run = uuid4()
            report = value.model_copy(
                update=dict(
                    report=value.report.model_copy(
                        update=dict(report_id="report-" + digest(str(run))[:12])
                    )
                )
            )
            originals.append(seed(admin, owner, report, run_id=run))
            if index:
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
                        text(
                            "INSERT INTO gmi.research_trial_manifests "
                            "VALUES(:m,:t,:revision)"
                        ),
                        dict(m=manifest.manifest_id, t=trial, revision=index),
                    )
        finite = replace(
            configuration(owners[1], originals[0]),
            version="saved-report-visual-v2",
            display_ends_at=datetime.now(UTC).replace(microsecond=0)
            + timedelta(days=2),
            use_basis="private-research-visual-v1",
        )
        adopt(runtime, finite)
        before = snapshot_data(admin)
        signature = "private_report_visual(uuid,text,text,integer)"
        with migration.connect() as c:
            previous = body(c, signature)
            c.rollback()
            tx = c.begin()
            install_components(c)
            assert body(c, signature) != previous
            tx.rollback()
            assert body(c, signature) == previous
        assert snapshot_data(admin) == before
        with admin.connect() as c:
            acl = c.execute(
                text(
                    "SELECT p.proname,p.proacl,p.proowner FROM pg_proc p "
                    "JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='gmi' ORDER BY p.oid"
                )
            ).all()
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6rc0065")
        after = snapshot_data(admin)
        assert all(
            after[name] == rows
            for name, rows in before.items()
            if name != "alembic_version"
        )
        with admin.connect() as c:
            assert (
                c.execute(
                    text(
                        "SELECT p.proname,p.proacl,p.proowner FROM pg_proc p "
                        "JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='gmi' ORDER BY p.oid"
                    )
                ).all()[: len(acl)]
                == acl
            )
        passed = ["atomic rollback, old rows and all function ACLs preserved"]
        configs = [finite]
        for candidate, proof in zip(originals[1:], proofs, strict=True):
            with authorization_scope(proof):
                admission = PrivateVisualAdmission(factory, trial)
                config = admission.configuration(
                    proof.owner,
                    candidate.report_id,
                    hashlib.sha256(candidate.report_json_bytes).hexdigest(),
                    int(candidate.research_object.canonical_source_id),
                )
                assert config is not None and config.version == "saved-report-visual-v3"
                assert config.display_ends_at is None
                configs.append(config)
        with authorization_scope(proofs[1]):
            assert (
                PrivateVisualAdmission(factory, trial).configuration(
                    finite.owner_user_id,
                    finite.report_id,
                    finite.canonical_sha256,
                    finite.game_id,
                )
                == finite
            )
        passed.append(
            "new private admissions are manual; old finite grant is not renewed"
        )
        accounting = ledger(admin)
        scenario = VisualScenario(game_id=finite.game_id)
        credentials = MagicMock(return_value=("synthetic-client", "synthetic-secret"))
        stored = {}
        for config, proof in zip(configs, (proofs[1], *proofs), strict=True):
            with authorization_scope(proof):
                delivery = SavedVisualDelivery(
                    config,
                    PrivateVisualAdmission(factory, trial),
                    credentials,
                    lambda: datetime.now(UTC),
                    lambda: httpx.MockTransport(scenario.wire),
                )
                try:
                    for use in ("web", "pdf"):
                        with delivery.lease(
                            use,
                            config.report_id,
                            config.canonical_sha256,
                            config.game_id,
                            proof.owner,
                            threading.Event(),
                        ) as work:
                            bundle = work.prepare()
                            assert len(bundle.images) == 3
                            stored[config.admission_id, use] = tuple(
                                image.provenance.safe_sha256 for image in bundle.images
                            )
                finally:
                    delivery.close()
        calls, credential_reads = tuple(scenario.calls), credentials.call_count
        passed.append("restricted claims store Web/PDF image bytes with mock providers")
        configs[0] = age_fixture(admin, configs[0], 40)
        configs[1] = age_fixture(admin, configs[1], 40)
        runtime.authenticated_engine.dispose()

        def reader(config, proof, use):
            admission = PrivateVisualAdmission(factory, trial)
            read, clear = admission.saved_reader(
                proof.owner,
                config.report_id,
                config.canonical_sha256,
                config.game_id,
                use,
            )
            return SavedImageRead(
                read,
                lambda: datetime.now(UTC),
                owner=proof.owner,
                report=config.report_id,
                digest=config.canonical_sha256,
                game=config.game_id,
                use=use,
                clear_read=clear,
            )

        for config, proof in zip(configs[1:], proofs, strict=True):
            with authorization_scope(proof):
                for use in ("web", "pdf"):
                    saved = reader(config, proof, use)
                    try:
                        assert saved.load() == "available"
                        assert saved.recheck() == "available"
                        assert (
                            tuple(
                                image.provenance.safe_sha256
                                for image in saved.bundle.images
                            )
                            == stored[config.admission_id, use]
                        )
                        if use == "web":
                            presentation = saved.presentation()
                            assert presentation.select(
                                config.game_id,
                                config.canonical_sha256,
                                datetime.now(UTC),
                                proof.owner,
                            )
                    finally:
                        saved.close()
        passed.append("fresh pools/readers reopen aged manual bytes beyond 30 days")
        with authorization_scope(proofs[1]):
            saved = reader(configs[0], proofs[1], "web")
            assert saved.load() == "expired"
            saved.close()
        with runtime.authenticated_engine.begin() as c:
            assert c.scalar(text("SELECT gmi.expire_private_report_visuals()")) == 1
        passed.append("old finite data still expires and only its bytes are cleaned")
        manual = configs[1]
        with transaction(runtime, proofs[1]) as session:
            result = session.execute(
                text(
                    "SELECT * FROM gmi.read_saved_report_image(:t,:r,:d,:g,'web',false)"
                ),
                dict(
                    t=trial,
                    r=manual.report_id,
                    d=manual.canonical_sha256,
                    g=manual.game_id,
                ),
            ).one()
            assert tuple(result) == ("not_saved", None, None)
        with authorization_scope(proofs[0]):
            saved = reader(manual, proofs[0], "web")
            assert saved.load() == "available"
            with runtime.operator_engine.begin() as c:
                assert (
                    c.scalar(
                        text("SELECT gmi.configure_private_research('revoke',:t,:o)"),
                        dict(t=trial, o=proofs[0].owner),
                    )["outcome"]
                    == "revoked"
                )
            assert saved.recheck() == "denied"
            saved.close()
            with runtime.operator_engine.begin() as c:
                assert (
                    c.scalar(
                        text("SELECT gmi.configure_private_research('grant',:t,:o)"),
                        dict(t=trial, o=proofs[0].owner),
                    )["outcome"]
                    == "authorized"
                )
            saved = reader(manual, proofs[0], "web")
            assert saved.load() == "available"
            saved.close()
        passed.append(
            "foreign owner denied; mid-read membership revocation blocks release"
        )
        adopt(runtime, manual, "close")
        with authorization_scope(proofs[0]):
            saved = reader(manual, proofs[0], "web")
            assert saved.load() == "denied"
            saved.close()
        with authorization_scope(proofs[1]), factory(proofs[1].owner) as unit:
            assert (
                unit.automatic_reports.stage_user_delete(
                    configs[2].report_id, datetime.now(UTC)
                ).outcome
                == "deleted"
            )
            unit.commit()
        with admin.connect() as c:
            rows = c.execute(
                text(
                    "SELECT closed,web_cache IS NULL,pdf_cache IS NULL,"
                    "claims ? 'web',claims ? 'pdf' "
                    "FROM gmi.saved_report_visual_admissions "
                    "WHERE admission_id IN (:a,:b)"
                ),
                dict(a=manual.admission_id, b=configs[2].admission_id),
            ).all()
            assert len(rows) == 2
            assert all(tuple(row) == (True, True, True, True, True) for row in rows)
        assert ledger(admin) == accounting
        assert (
            tuple(scenario.calls) == calls
            and credentials.call_count == credential_reads
        )
        passed.append(
            "close and report deletion clear bytes, retain claims and preserve fees"
        )
        result = dict(
            cases=passed,
            production_sql=0,
            live_calls=0,
            normal_http_startup="NOT EXERCISED BY COMPONENT VERIFIER",
            age_method="40-day fictional image timestamp displacement; real auth clock",
        )
        (output / "report-visual-retention.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()

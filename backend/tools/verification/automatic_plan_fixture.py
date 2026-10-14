"""Fresh SC32 candidate component fixture; no runtime admission bypass."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.automatic_research_install import (
    install_components,
)
from game_market_intel.storage.postgresql.competition_product_catalog import (
    admit_competition_product_catalog,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue
from tools.verification.session_idle60_pg import adoption
from tools.verification.strategy_cases import prepare as prepare_strategy


def canonical(value):
    return json.dumps(
        value.model_dump(mode="json"),
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def prepare(resources, output, *, schema_preparation=None, approved_costs=False):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, _, _, owners = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r6bp0063")
        root_cost = None
        configure_cost = configure_synthetic_cost
        if approved_costs:
            from game_market_intel.public_product_configuration import (
                APPROVED_STAGE_POLICIES,
            )
            from tools.verification.daily_product_pipeline_setup import (
                configure_local_cost,
            )

            root_cost = APPROVED_STAGE_POLICIES["extraction"]
            configure_cost = configure_local_cost
        _, originals, strategy, _ = prepare_strategy(
            resources, root_cost=root_cost, cost_configure=configure_cost
        )
        cost = strategy.cost

        def admission(enabled):
            with Session(runtime.operator_engine) as s:
                configure_cost(
                    s,
                    root_cost or cost,
                    limit=1000000,
                    concurrent=2,
                    enabled=enabled,
                )
                s.commit()

        admission(False)
        adoption(resources)
        gateway = gateway_for(resources, NEW, absent_first=False)
        proofs = []
        for index, owner in enumerate(owners):
            with admin.connect() as c:
                identity = c.scalar(
                    text(
                        "SELECT external_identity_id FROM gmi.external_identities "
                        "WHERE user_id=:o"
                    ),
                    dict(o=owner),
                )
            with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
                request, signed = issue(
                    runtime, owner, identity, 931 + index, V3, revalidate=gateway.ensure
                )
            proofs.append(
                BusinessSessionAuthorization(
                    owner,
                    signed.session_id,
                    request.session_token_hash,
                    signed.absolute_expires_at,
                    V3,
                    signed.idle_expires_at,
                )
            )
        before = snapshot_data(admin)
        if schema_preparation is not None:
            schema_preparation(resources, output)
        else:
            with migration.connect() as c:
                admit_competition_product_catalog(c)
                c.rollback()
                tx = c.begin()
                install_components(c)
                tx.rollback()
                admit_competition_product_catalog(c)
            assert snapshot_data(admin) == before
            with migration.begin() as c:
                admit_competition_product_catalog(c)
                install_components(c)
            with admin.connect() as c:
                try:
                    admit_competition_product_catalog(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Unfrozen component admitted as SC32.")
            after = snapshot_data(admin)
            assert all(after[name] == rows for name, rows in before.items())
            assert all(not after[name] for name in after.keys() - before.keys())
        now = datetime.now(UTC)
        permission = CollectionPermission(
            authorization_reference="synthetic-automatic-collection",
            expires_at=strategy.expires_at,
            retention_until=strategy.expires_at + timedelta(days=1),
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            synthetic=cost.synthetic,
        )
        policy = UniformResearchPolicy(
            revision=1,
            authorization_reference="synthetic-uniform-research",
            audience="all_admitted",
            starts_at=now - timedelta(minutes=1),
            expires_at=strategy.expires_at,
            strategy_cost=cost,
            source_grants=strategy.source_grants,
            profile_permission=permission,
            history_permission=permission,
            source_charge="explicitly-included-no-incremental-charge",
        )
        return proofs, originals, policy, cost, admission
    finally:
        migration.dispose()

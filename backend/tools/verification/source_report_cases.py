"""Native report permit paths through the async source scheduler and real UoW."""

import asyncio
from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.joint_contract import (
    JointIdentityManifest,
    JointStop,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceWork
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    JointRegistryConfiguration,
    JointSourceGrant,
    configure_joint_registry,
)
from game_market_intel.storage.postgresql.joint_sources import (
    JointRun,
    JointSourceAdmission,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.source_queue import PostgresqlSourceQueue
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tests.unit.test_joint_game_evidence import scope
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.source_unknown_cases import Case


def configure(runtime, owner):
    policy = current_cost_policy(synthetic=True)
    with Session(runtime.operator_engine) as s:
        configure_synthetic_cost(
            s, policy, limit=100_000_000_000, concurrent=2, enabled=False
        )
        configure_synthetic_cost(
            s,
            policy,
            limit=100_000_000_000,
            concurrent=2,
            enabled=False,
            owner=owner,
            owner_limit=100_000_000_000,
            eligible=True,
        )
        s.commit()
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(
            CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=4_000_000_000)
        )
    return policy


def verify(resources, proofs):
    admin, runtime, *_, owners = resources
    owner, proof = owners[0], proofs[0]
    policy = configure(runtime, owner)
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))

    def factory(account):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=account
        )

    costs = ResearchCostAdmission(
        factory, availability=True, queue=PostgresqlModelQueue(factory)
    )
    admission = JointSourceAdmission(factory)
    executor = BffWorkerExecutor()
    queue = PostgresqlSourceQueue(factory)

    async def reject_dispatch(callback):
        try:
            await executor.run(callback)
        except JointStop as error:
            assert error.reason == "internal_contract"
            cause = error.__context__
            assert isinstance(cause, DBAPIError) and cause.orig.sqlstate == "P0001"
            assert (
                str(cause.orig).splitlines()[0] == "Source dispatch turn unavailable."
            )
        else:
            raise AssertionError("Source dispatch without an exact turn was accepted.")

    passed = []
    shared = None

    for linked in (False, True):
        gate = SourceAcquisitionGate(
            scheduler=DurableSourceScheduler(queue.command, executor)
        )
        fixture = Case(resources, proofs)
        now = datetime.now(UTC)
        selected = scope(("igdb", "wikidata"), at=now)
        manifest = JointIdentityManifest(
            manifest_id=uuid4(),
            scope=selected,
            verified_at=now,
            expires_at=now + timedelta(hours=1),
        )
        grants = []
        for provider in ("igdb", "wikidata"):
            public = provider == "wikidata"
            grants.append(
                JointSourceGrant(
                    grant_id=uuid4(),
                    owner_user_id=owner,
                    provider=provider,
                    account_reference="not_applicable"
                    if public
                    else "synthetic:report",
                    window_reference=manifest.manifest_id,
                    starts_at=now - timedelta(seconds=1),
                    ends_at=now + timedelta(hours=1),
                    scope_sha256=selected.sha256,
                    request_limit=20,
                    byte_limit=20_000_000,
                    permission_snapshot=JointPermissionSnapshot(
                        entitlement="public_no_account" if public else "free_allowance",
                        plan="not_applicable" if public else "synthetic:free",
                        approval_reference="synthetic:report",
                        incremental_spend_ceiling=0,
                        overage_exposure=False,
                        use_versions={provider: "synthetic:use-v1"},
                    ),
                )
            )
        if shared is None:
            with Session(runtime.operator_engine) as s:
                configure_joint_registry(
                    s,
                    JointRegistryConfiguration(
                        owner_user_id=owner, manifest=manifest, grants=tuple(grants)
                    ),
                )
                s.commit()
            shared = manifest, selected, grants
        else:
            # Both report paths reuse the same source allowance; a second
            # overlapping grant must never mint a fresh supplier budget.
            manifest, selected, grants = shared
        if linked:
            with admin.begin() as c:
                c.execute(
                    text("INSERT INTO gmi.research_trial_manifests VALUES(:m,:t,1)"),
                    dict(m=manifest.manifest_id, t=fixture.trial),
                )
        grant_ids = {g.provider: g.grant_id for g in grants}
        before = snapshot_data(admin)
        observed = []

        async def exercise():
            with authorization_scope(proof):
                operation = await executor.run(
                    partial(costs.reserve, owner, policy.model)
                )
                run = JointRun(
                    owner, operation.operation_id, manifest.manifest_id, selected.sha256
                )
                try:
                    assert (
                        await executor.run(partial(admission.command, run, "admit"))
                    )["outcome"] == "admitted"
                    await reject_dispatch(
                        partial(
                            admission.command,
                            run,
                            "source",
                            grant=grant_ids["igdb"],
                            stream="igdb",
                        )
                    )
                    for provider, steps, service in (
                        (
                            "igdb",
                            (
                                ("token", 8192),
                                ("validate", 8192),
                                ("games", 262144),
                                ("revoke", 1024),
                            ),
                            24,
                        ),
                        ("wikidata", (("entity", 1572864), ("labels", 262144)), 20),
                    ):
                        item = SourceWork(
                            owner,
                            uuid4(),
                            provider,
                            "report",
                            asyncio.get_running_loop().time() + 120,
                            service,
                            operation=run.run_id,
                            step=provider,
                        )
                        async with gate.provider(item):
                            other = "wikidata" if provider == "igdb" else "igdb"
                            await reject_dispatch(
                                partial(
                                    admission.command,
                                    run,
                                    "source",
                                    grant=grant_ids[other],
                                    stream=other,
                                )
                            )
                            ready = await executor.run(
                                partial(
                                    admission.command,
                                    run,
                                    "source",
                                    grant=grant_ids[provider],
                                    stream=provider,
                                )
                            )
                            assert ready["outcome"] == "source_ready"
                            for key, cap in steps:
                                permit, _ = await executor.run(
                                    partial(
                                        admission.permit,
                                        run,
                                        grant_ids[provider],
                                        provider,
                                        key,
                                        cap,
                                    )
                                )
                                observed.append((provider, permit, cap))
                                assert await executor.run(
                                    partial(
                                        admission.command,
                                        run,
                                        "observe",
                                        permit=permit,
                                        maximum_bytes=0,
                                    )
                                ) == {"outcome": "observed"}
                finally:
                    await executor.run(partial(admission.command, run, "close"))
                    await executor.run(partial(costs.close, operation))

        asyncio.run(exercise())
        after = snapshot_data(admin)
        assert len(observed) == 6
        assert after["research_cost_control"] == before["research_cost_control"]
        assert after["research_cost_owners"] == before["research_cost_owners"]
        assert after["model_executions"] == before["model_executions"]
        assert after["research_trial_discovery"] == before["research_trial_discovery"]
        for row in before["joint_source_grants"]:
            actual = next(
                value
                for value in after["joint_source_grants"]
                if value["grant_id"] == row["grant_id"]
            )
            expected = dict(row)
            records = [record for record in observed if record[0] == row["provider"]]
            if str(row["grant_id"]) in {str(value) for value in grant_ids.values()}:
                expected["requests_occupied"] += len(records)
                expected["bytes_occupied"] += sum(record[2] for record in records)
            assert actual == expected
        for row in before["research_trial_sources"]:
            actual = next(
                value
                for value in after["research_trial_sources"]
                if (value["trial_id"], value["provider"])
                == (row["trial_id"], row["provider"])
            )
            expected = dict(row)
            if linked and str(row["trial_id"]) == str(fixture.trial):
                records = [
                    record for record in observed if record[0] == row["provider"]
                ]
                expected["requests_occupied"] += len(records)
                expected["bytes_occupied"] += sum(record[2] for record in records)
            assert actual == expected
        added = [
            row
            for row in after["joint_source_permits"]
            if row not in before["joint_source_permits"]
        ]
        assert {str(row["permit_id"]) for row in added} == {
            str(record[1]) for record in observed
        }
        assert all(row["completed"] and row["response_observed"] for row in added)
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.source_turns "
                        "WHERE state IN ('waiting','running')"
                    )
                )
                == 0
            )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM gmi.model_queue "
                        "WHERE state IN ('waiting','ready','running','recovering')"
                    )
                )
                == 0
            )
        passed.append(
            f"trial_linked_{linked}_native_report_permits_exact_usage_and_close"
        )
    return passed

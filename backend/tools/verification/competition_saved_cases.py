"""Real restricted DB + B model owner + protected read/completion, all synthetic."""

from __future__ import annotations

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from unittest.mock import patch

from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceError,
)
from game_market_intel.storage.postgresql import competition_saved_read as reader
from game_market_intel.storage.postgresql.competition_catalog import (
    admit_competition_catalog,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.model_risk_cases import CONFIGURE
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue
from tools.verification.strategy_fixtures import request_for
from tools.verification.strategy_wire import Wire


class SavedWire(Wire):
    def create(self, **request):
        result = super().create(**request)
        result["metadata"] = request["metadata"]
        result["id"] = "resp_competition_saved_" + str(len(self.requests))
        return result


def verify(resources, prepared):
    admin, runtime, *_ = resources
    proof, other, factory, run, report, plan, original_ids = prepared
    owner = proof.owner
    passed = []

    # Actual SC31 migration and frozen admission precede product registration.
    # The independent catalog verifier owns rollback and migration-drift checks.
    with admin.begin() as c:
        admit_competition_catalog(c)
        assert not c.scalar(
            text(
                "SELECT has_schema_privilege('gmi_auth_function_owner','gmi','CREATE')"
            )
        )
        assert not c.scalar(
            text(
                "SELECT has_table_privilege('gmi_authenticated_runtime',"
                "'gmi.competition_collection_runs','SELECT')"
            )
        )
        assert not c.scalar(
            text(
                "SELECT EXISTS(SELECT 1 FROM pg_proc p, "
                "LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a "
                "WHERE p.oid=to_regprocedure(:s) AND a.grantee=0)"
            ),
            dict(s="gmi." + reader.SIGNATURE),
        )
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(CONFIGURE, dict(digest=digest, active=2, unresolved=3, held=1_000_000))
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
        row = c.execute(
            text(
                "SELECT a.attempt_id,a.state->>'request_sha256' "
                "FROM gmi.daily_product_operations o "
                "JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id) "
                "WHERE o.kind='strategy' AND o.operation_id=:r"
            ),
            dict(r=run),
        ).one()
    context = ProductExecutionContext(owner, row[0], row[1])
    passed.append("read_function_preserves_function_only_least_privilege")
    with authorization_scope(proof), factory(owner) as u:
        originals = {
            key: u.automatic_reports.read_active(key).report_json_bytes
            for key in original_ids
        }
        u.rollback()
    request = CompetitionRequest.model_validate(
        request_for(tuple(originals.values()), datetime.now(UTC)).model_dump()
    )
    binding = fingerprint([str(owner), request.model_dump(mode="json"), plan.sha256])
    with authorization_scope(proof), factory(owner) as u:
        u.strategy.register_collection(
            report,
            run,
            context,
            original_sha256=hashlib.sha256(originals[report]).hexdigest(),
            binding=binding,
            plan=plan,
            translation_required=False,
        )
        receipt = u.strategy.collection_command(
            report, run, "release_unused", binding=binding, plan=plan
        )
        u.commit()
    base = build_bundle(
        request, originals, plan.model_plan.source_grants, now=datetime.now(UTC)
    )
    bundle = CompetitionBundle(
        base=base,
        collected_at=datetime.now(UTC),
        discovery=None,
        decisions=(),
        profiles=(),
        histories=(),
        collection_limitations=("Synthetic retained-source gaps; no live collection.",),
    )
    payload = collection_payload(
        bundle, receipt, expected_base=base, originals=originals, now=datetime.now(UTC)
    )
    with authorization_scope(proof), factory(owner) as u:
        receipt = u.strategy.publish_collection(receipt, payload)
        u.daily_products.bind_original(
            context, report, hashlib.sha256(originals[report]).hexdigest()
        )
        u.commit()
    with authorization_scope(proof), product_execution_scope(context):
        operation = ResearchCostOperation(
            run,
            owner,
            plan.model_plan.cost,
            authorization=proof,
            execution=BoundModelExecution(factory, "strategy", run, owner, proof),
        )
    client = SavedWire(admin)

    async def models():
        with authorization_scope(proof), product_execution_scope(context):
            return await OwnedCompetitionModels(
                factory, BffWorkerExecutor(), PostgresqlModelQueue(factory)
            ).execute(
                report,
                operation,
                request,
                CollectedCompetition(bundle, receipt),
                client=client,
            )

    completed = asyncio.run(models())
    assert len(client.requests) == 2
    with authorization_scope(proof), factory(owner) as u:
        attempt = u.daily_products.read(context.attempt_id)
        assert attempt.result is None and attempt.closed_at is None
        assert all(s.state == "settled" for s in attempt.stages)
        assert attempt.spent_units == 880 and attempt.held_units == 0
        captured, model_receipt = u.strategy.read_product_snapshot(report, run)
        u.rollback()
    assert isinstance(captured, StoredCompetitionSnapshot)
    assert captured.validate(report, model_receipt) == completed.saved
    assert captured.product == context
    passed.append("two_real_python_roles_save_then_reopen_before_product_success")

    # New sign-in creates a distinct stored session. Source execution commands
    # remain bound to the original session; saved reads use current authority.
    with admin.connect() as c:
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:o"
            ),
            dict(o=owner),
        )
    gateway = gateway_for(resources, NEW, absent_first=False)
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        login, signed = issue(
            runtime, owner, identity, 931, V2, revalidate=gateway.ensure
        )
    fresh = BusinessSessionAuthorization(
        owner,
        signed.session_id,
        login.session_token_hash,
        signed.absolute_expires_at,
        V2,
        signed.idle_expires_at,
    )
    assert fresh.session != proof.session
    with authorization_scope(fresh), factory(owner) as u:
        reread, rereceipt = u.strategy.read_product_snapshot(report, run)
        u.rollback()
    assert reread.validate(report, rereceipt) == completed.saved
    saved_state = snapshot_data(admin)
    with authorization_scope(fresh), factory(owner) as u:
        try:
            u.strategy.collection_command(
                report, run, "inspect", binding=binding, plan=plan
            )
        except DBAPIError as exc:
            assert exc.orig.sqlstate == "P0001"
            assert exc.orig.diag.message_primary == "Collection binding unavailable."
        else:
            raise AssertionError("New login acquired old execution authority.")
        u.rollback()
    assert snapshot_data(admin) == saved_state
    passed.append("fresh_login_reads_saved_bytes_but_cannot_resume_old_execution")
    with authorization_scope(other), factory(other.owner) as u:
        assert u.strategy.read_product_snapshot(report, run) is None
        assert (
            u._session.scalar(
                text("SELECT gmi.read_competition_publication(:o,:r,:run)"),
                dict(o=owner, r=report, run=run),
            )
            is None
        )
        u.rollback()
    passed.append("ordinary_other_owner_cannot_read_payload_or_source_receipt")

    completion = OwnedProductCompletionService(factory)
    injected = []

    def fault(connection, cursor, statement, parameters, ctx, many):
        if statement.startswith("INSERT INTO gmi.daily_product_events("):
            injected.append(True)
            connection.exec_driver_sql("SELECT 1/0")

    before = snapshot_data(admin)
    event.listen(runtime.authenticated_engine, "before_cursor_execute", fault)
    try:
        with authorization_scope(fresh):
            try:
                completion.finish(context, None)
            except PersistenceError:
                pass
            else:
                raise AssertionError("Faulted journal counted product completion.")
    finally:
        event.remove(runtime.authenticated_engine, "before_cursor_execute", fault)
    assert injected and snapshot_data(admin) == before
    passed.append("completion_journal_failure_rolls_back_success_and_preserves_fees")

    # Retention changing after full validation must be caught by the second
    # capture, before writing the product journal.
    with admin.connect() as c:
        retained = c.scalar(
            text(
                "SELECT retention_until FROM gmi.competition_collection_artifacts "
                "WHERE run_id=:r"
            ),
            dict(r=run),
        )
    validate = StoredCompetitionSnapshot.validate

    def expire_after_validate(self, *args, **kwargs):
        result = validate(self, *args, **kwargs)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_artifacts "
                    "SET retention_until=clock_timestamp()-interval '1 second' "
                    "WHERE run_id=:r"
                ),
                dict(r=run),
            )
        return result

    try:
        with (
            authorization_scope(fresh),
            patch.object(StoredCompetitionSnapshot, "validate", expire_after_validate),
        ):
            try:
                completion.finish(context, None)
            except ResearchCostUnavailable:
                pass
            else:
                raise AssertionError(
                    "Expired source was released as a complete product."
                )
    finally:
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_artifacts "
                    "SET retention_until=:t WHERE run_id=:r"
                ),
                dict(r=run, t=retained),
            )
    assert snapshot_data(admin) == before
    passed.append("retention_race_before_locked_recapture_cannot_complete")

    gate = Barrier(2)

    def simultaneous_validate(self, *args, **kwargs):
        result = validate(self, *args, **kwargs)
        gate.wait(timeout=10)
        return result

    def finish():
        with authorization_scope(fresh):
            try:
                return completion.finish(context, None)
            except PersistenceConflictError:
                return None

    with patch.object(StoredCompetitionSnapshot, "validate", simultaneous_validate):
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(finish) for _ in range(2)]
            results = [f.result(timeout=20) for f in futures]
    winners = [value for value in results if value is not None]
    assert len(winners) == 1 and winners[0].result is not None
    complete = winners[0]
    passed.append("concurrent_completion_has_one_journal_winner")
    before_replay = snapshot_data(admin)
    with authorization_scope(fresh):
        assert completion.finish(context, None) == complete
    assert snapshot_data(admin) == before_replay and len(client.requests) == 2
    passed.append("completion_replay_has_no_new_dispatch_charge_or_write")
    with admin.connect() as c:
        cost = c.execute(
            text(
                "SELECT held_units,spent_units,active_count "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        ).one()
        assert tuple(cost) == (0, 880, 0)
    passed.append("independent_accounting_readback_has_known_cost_and_no_hold_or_slot")

    # Retirement is last: production code must not reconstruct purged sources.
    retained_tables = (
        "daily_product_attempts",
        "daily_product_events",
        "daily_product_operations",
        "research_cost_owners",
        "strategy_attempts",
        "model_executions",
        "model_execution_releases",
        "competition_collection_runs",
        "competition_collection_events",
    )
    retained_receipts = {
        key: value
        for key, value in snapshot_data(admin).items()
        if key in retained_tables
    }
    assert set(retained_receipts) == set(retained_tables)
    with authorization_scope(fresh), factory(owner) as u:
        deletion = u.automatic_reports.stage_user_delete(
            original_ids[1], datetime.now(UTC)
        )
        assert deletion.outcome == "deleted"
        u.commit()
    with authorization_scope(fresh), factory(owner) as u:
        assert u.strategy.read_product_snapshot(report, run) is None
        u.rollback()
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.competition_collection_artifacts "
                    "WHERE run_id=:r"
                ),
                dict(r=run),
            )
            == 0
        )
    assert {
        key: value
        for key, value in snapshot_data(admin).items()
        if key in retained_tables
    } == retained_receipts
    passed.append("retired_input_removes_saved_bytes_but_preserves_accounting_receipts")
    return passed

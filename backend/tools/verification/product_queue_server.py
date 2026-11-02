"""Local Linux queue fixture server; never accepts production configuration.

The driver supplies only a freshly provisioned fictional database and identities.
Provider sockets/SDK clients stay blocked. Fault hooks pause at real boundaries;
only the driver may terminate this process/container to test restart behavior.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import socket
import traceback
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from threading import Event, Lock
from unittest.mock import patch

import httpx
import uvicorn
from sqlalchemy import make_url, text

from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from game_market_intel.storage.postgresql.product_job_worker import (
    PostgresqlProductJobWorkerStore,
)
from tools.verification.automatic_pipeline_fixture import Sources
from tools.verification.capacity_admission_observation import observe_admission
from tools.verification.capacity_sql_observation import observe_sql
from tools.verification.capacity_worker_observation import (
    observe_product_renewals,
    observe_workers,
)
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.issuer_cutover_pg import NEW
from tools.verification.offline_isolation import (
    attest_offline_cli_guards,
    installed_offline_cli_guards,
)
from tools.verification.offline_source_transport import source_transports
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.password_revalidation_cases import MANAGEMENT
from tools.verification.postgresql_foundation import create_postgresql_engine
from tools.verification.private_research_http import PrivateWikidata
from tools.verification.product_queue_capacity_observation import (
    CapacityObserver,
    failure_chain,
)
from tools.verification.product_queue_password_transport import password_transport
from tools.verification.product_queue_startup import StartupReadiness
from tools.verification.product_queue_transaction_probe import (
    observe_model_transactions,
    product_transaction_flow,
    require_no_model_transaction,
)
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_cost_runtime import closed_factories

_EVENT_LOCK = Lock()


def emit(event, **fields):
    # print writes content and newline separately; fixture workers share stdout.
    with _EVENT_LOCK:
        print(
            json.dumps(dict(event=event, at=datetime.now(UTC).isoformat(), **fields)),
            flush=True,
        )


class SqlEventSink:
    """Retain bounded synthetic statement timing, never query parameters."""

    def __init__(self, name=None):
        self.name = name

    def __truediv__(self, name):
        assert name in {"sql-timing.json", "sql-timing-summary.json"}
        return SqlEventSink(name)

    def write_text(self, value, *, encoding):
        assert encoding == "utf-8"
        if self.name == "sql-timing.json":
            emit("sql_trace", rows=json.loads(value))
        else:
            assert self.name == "sql-timing-summary.json"
            emit("sql_trace_summary", **json.loads(value))


def load_fixture(path):
    raw = path.read_bytes()
    assert len(raw) <= 65_536
    fixture = json.loads(raw)
    assert set(fixture) == {
        "scope",
        "suffix",
        "values",
        "admin_url",
        "password_profiles",
    }
    assert fixture["scope"] == "task-owned-offline-queue-server-v1"
    suffix = fixture["suffix"]
    assert isinstance(suffix, str) and re.fullmatch(r"[a-f0-9]{12}", suffix)
    values = fixture["values"]
    assert values["GMI_BFF_ISSUER"] == NEW
    assert values["GMI_BFF_EXPECTED_ORIGIN"] == ORIGIN
    assert values["GMI_BFF_PRODUCT_QUEUE_ENABLED"] == "true"
    assert values["GMI_BFF_RESEARCH_MODE"] == "joint_trial"
    urls = [fixture["admin_url"]] + [
        value for key, value in values.items() if key.endswith("_DATABASE_URL")
    ]
    for value in urls:
        url = make_url(value)
        assert url.host == "127.0.0.1" and url.port == 5432
        assert url.database == "gmi_g16w_" + suffix
        assert url.username.endswith(suffix)
        assert url.query.get("sslmode") == "disable"
    admin_url = make_url(fixture["admin_url"])
    assert admin_url.username == "gmi_g16w_admin_" + suffix
    return values, admin_url, fixture["password_profiles"]


def serve(path, fault):
    trace_capacity_sql = fault == "capacity_locks"
    if trace_capacity_sql:
        fault = "capacity"
    values, admin_url, password_profiles = load_fixture(path)
    admin = create_postgresql_engine(admin_url)
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT current_database()")) == admin_url.database
        )
        assert connection.scalar(text("SELECT current_user")) == admin_url.username
        admit_product_job_catalog(connection)

    class TimedSources(Sources):
        def transport(self, stream):
            original = super().transport(stream)

            async def delayed(request):
                if fault in {"sustained", "capacity"} and stream == "steam_store":
                    await asyncio.sleep(0.75)
                return await original.handle_async_request(request)

            async def observed(request):
                if capacity is None:
                    return await delayed(request)
                return await capacity.source_call(stream, lambda: delayed(request))

            return httpx.MockTransport(observed)

    sources, observations, clients = TimedSources(), [], []
    capacity = CapacityObserver(emit) if fault == "capacity" else None

    class Wire(ProductWire):
        def _assert_database_available(self):
            if fault in (
                "load",
                "load_baseline",
                "load_timing",
                "sustained",
                "capacity",
                "lease_contention",
            ):
                require_no_model_transaction()
                emit("model_io_transaction_check", passed=True)
            else:
                super()._assert_database_available()

        def create(self, **request):
            if capacity is None:
                return self._respond(**request)
            span = capacity.begin("model_call", stage=request["text"]["format"]["name"])
            outcome = "failed"
            try:
                response = self._respond(**request)
                outcome = "returned"
                return response
            finally:
                capacity.end(span, outcome)

        def _respond(self, **request):
            stage = request["text"]["format"]["name"]
            emit("model_boundary", stage=stage)
            if fault in ("load", "load_baseline", "load_timing"):
                # Declared synthetic latency, never a real-provider estimate.
                Event().wait(1)
            if fault in {"sustained", "capacity", "lease_contention"}:
                # Fixed stage variation for sensitivity tests, not hosted latency.
                seconds = {
                    "JointExtractionContent": 2,
                    "JointSynthesisContent": 1,
                    "StrategySynthesisContent": 4,
                    "StrategyReviewContent": 1,
                    "DraftSynthesis": 4,
                    "DraftReview": 1,
                    "JointTranslationContent": 2,
                }[stage]
                if fault == "lease_contention" and stage == "JointExtractionContent":
                    seconds = 8
                emit("synthetic_stage_delay", stage=stage, seconds=seconds)
                Event().wait(seconds)
            if fault == "model:" + stage:
                Event().wait(120)
                raise AssertionError("Unreleased synthetic fault boundary.")
            response = super().create(**request)
            if fault == "terminal_failed" and stage == "JointExtractionContent":
                # Keep the genuine synthetic usage envelope; reject only content.
                response["output"][0]["content"][0]["text"] = "{}"
            return response

    def model(_settings):
        wire = Wire(
            admin,
            observations,
            fault="correspondence"
            if fault in {"partial_extension", "terminal_partial"}
            else "",
        )
        clients.append(wire)
        return wire

    def deny(_request):
        raise AssertionError("Unrequested offline provider.")

    operation = BffProductJobOperation.__call__

    async def observed_operation(self, *args):
        # Heartbeat was created before this operation scope. Its independent
        # short transaction must not be attributed to the model caller.
        with (
            capacity.scope(args[0].context) if capacity is not None else nullcontext(),
            product_transaction_flow() as flow,
        ):
            try:
                return await operation(self, *args)
            except BaseException as error:
                frames = [
                    dict(
                        file=Path(frame.filename).name,
                        name=frame.name,
                        line=frame.lineno,
                    )
                    for frame in traceback.extract_tb(error.__traceback__)
                    if "/game_market_intel/" in frame.filename.replace("\\", "/")
                ]
                emit(
                    "operation_failure",
                    category=type(error).__name__,
                    request_id=str(args[0].lease.request_id),
                    cancelled=args[2].is_set(),
                    frames=frames[-8:],
                    chain=failure_chain(error),
                )
                raise
            finally:
                emit("operation_transaction_checks", checks=flow.checks)

    claim = PostgresqlProductJobWorkerStore.claim
    renew = PostgresqlProductJobWorkerStore.renew
    gated_renewals = set()

    def observed_renewal(self, claimed):
        if fault != "lease_contention":
            return renew(self, claimed)
        fields = dict(
            request_id=str(claimed.context.attempt_id),
            worker_id=str(claimed.lease.worker_id),
            fence=claimed.lease.fence,
        )
        emit("renewal_begin", **fields)
        request_id = fields["request_id"]
        gate = path.parent / ("renewal-gate-" + request_id)
        if gate.exists() and request_id not in gated_renewals:
            gated_renewals.add(request_id)
            emit("renewal_gate", **fields)
            release = path.parent / ("renewal-release-" + request_id)
            for _ in range(500):
                if release.exists():
                    break
                Event().wait(0.02)
            assert release.exists(), "Controlled renewal gate was not released."
        try:
            result = renew(self, claimed)
        except Exception as error:
            emit("renewal_unavailable", category=type(error).__name__, **fields)
            raise
        emit(
            "renewal_finished",
            accepted=result is not None,
            expires_at=result.expires_at.isoformat() if result else None,
            **fields,
        )
        return result

    checkpoint = BffProductJobOperation._checkpoint
    collect = OwnedCompetitionCollection.execute_automatic
    collect_extension = OwnedCompetitionCollection.execute

    def held_claim(self, worker):
        result = claim(self, worker)
        if result is not None and fault == "claim":
            emit("claim_committed")
            Event().wait(120)
            raise AssertionError("Unreleased synthetic claim boundary.")
        return result

    async def held_checkpoint(self, claimed, phase, report_id=None):
        await checkpoint(self, claimed, phase, report_id)
        if fault == "cancelled_original" and phase == "publication" and report_id:
            emit("cancel_after_original", request_id=str(claimed.lease.request_id))
            raise asyncio.CancelledError()
        saved = (
            fault == "saved_original"
            and phase == "publication"
            and report_id
            or fault == "saved_strategy"
            and phase == "translation"
            or fault == "saved_language"
            and phase == "publication"
            and not report_id
            or fault in {"completed_extension", "partial_extension"}
            and claimed.stored.command.kind in {"translation", "strategy"}
            and phase == "publication"
            and not report_id
        )
        if saved:
            emit("checkpoint_committed", checkpoint=fault)
            await asyncio.sleep(120)
            raise AssertionError("Unreleased synthetic saved boundary.")

    async def held_collection(self, *args, **kwargs):
        result = await collect(self, *args, **kwargs)
        if fault == "saved_collection":
            emit("checkpoint_committed", checkpoint=fault)
            await asyncio.sleep(120)
            raise AssertionError("Unreleased synthetic collection boundary.")
        return result

    async def held_extension_collection(self, *args, **kwargs):
        result = await collect_extension(self, *args, **kwargs)
        if fault == "saved_extension_collection":
            emit("checkpoint_committed", checkpoint=fault)
            await asyncio.sleep(120)
            raise AssertionError("Unreleased synthetic source checkpoint.")
        return result

    factories = replace(
        closed_factories(),
        management_transport=lambda: password_transport(password_profiles, MANAGEMENT),
        igdb_transport=lambda: HttpxIgdbIdentityTransport(
            transport=sources.transport("igdb")
        ),
        wikidata_identity=PrivateWikidata,
        joint_transport=None,
        joint_synthetic=False,
        private_visual_transport=lambda: httpx.MockTransport(deny),
        model_client=model,
    )
    try:
        with (
            installed_offline_cli_guards(),
            observe_model_transactions(),
            capacity.installed() if capacity is not None else nullcontext(),
            observe_product_renewals(emit) if capacity is not None else nullcontext(),
            patch.object(BffProductJobOperation, "__call__", observed_operation),
            (
                observe_admission(
                    lambda rows, dropped: emit(
                        "admission_timing", rows=rows, dropped=dropped
                    ),
                    GENERATE,
                )
                if fault == "load_timing"
                else nullcontext()
            ) as wrap_admission,
            observe_sql(SqlEventSink())
            if fault == "load" or trace_capacity_sql
            else nullcontext(),
            observe_workers(
                lambda rows, dropped: emit("worker_timing", rows=rows, dropped=dropped)
            )
            if fault == "load_timing"
            else nullcontext(),
            source_transports(sources),
            patch.object(PostgresqlProductJobWorkerStore, "claim", held_claim),
            patch.object(PostgresqlProductJobWorkerStore, "renew", observed_renewal),
            patch.object(BffProductJobOperation, "_checkpoint", held_checkpoint),
            patch.object(
                OwnedCompetitionCollection, "execute_automatic", held_collection
            ),
            patch.object(
                OwnedCompetitionCollection, "execute", held_extension_collection
            ),
        ):
            attest_offline_cli_guards()
            app = create_protected_app(
                values, factories=factories, controlled_account_activation=True
            )
            ready_app = StartupReadiness(app)
            wrapped = RenderFreeIngress(
                ready_app,
                ready=lambda: ready_app.ready,
                host=ORIGIN.removeprefix("https://"),
                research_mode="joint_trial",
                research_families=("joint_game_evidence",),
            )
            if wrap_admission is not None:
                wrapped = wrap_admission(wrapped)
            # An explicit listener avoids DNS under the fail-closed socket guard.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind(("0.0.0.0", 18080))
                listener.listen(128)
                server = uvicorn.Server(
                    uvicorn.Config(
                        wrapped,
                        workers=1,
                        proxy_headers=False,
                        access_log=False,
                        timeout_graceful_shutdown=25,
                        log_level="warning",
                    )
                )
                emit("server_start", fault=fault)
                server.run(sockets=[listener])
    finally:
        admin.dispose()
        emit(
            "server_exit",
            model_stages=observations,
            clients_closed=all(client.closed for client in clients),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument(
        "--fault",
        choices=(
            "none",
            "load",
            "load_baseline",
            "load_timing",
            "sustained",
            "capacity",
            "capacity_locks",
            "lease_contention",
            "claim",
            "saved_original",
            "saved_strategy",
            "saved_language",
            "saved_collection",
            "saved_extension_collection",
            "completed_extension",
            "partial_extension",
            "terminal_partial",
            "terminal_failed",
            "cancelled_original",
            "model:JointExtractionContent",
        ),
        default="none",
    )
    args = parser.parse_args()
    serve(args.fixture, args.fault)


if __name__ == "__main__":
    main()

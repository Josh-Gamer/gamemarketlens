"""Real TCP/process-death client on an isolated task-only Linux network.

The app receives one CPU/two GiB. This separate one-CPU/one-GiB driver requests
bounded lifecycle actions from the host; it has no Docker socket or outside route.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from sqlalchemy import make_url, text

from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.storage.postgresql.engine import create_postgresql_engine
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_terminal_cases import write_fixture
from tools.verification.product_queue_readback import record as record_readback
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_trial_http import PREPARE, SEARCH


def event_records(content):
    """Read every complete event, including adjacent pre-fix JSON records.

    Reject truncated or mixed event data; never discard a failed event to make a
    completed workload pass. Ordinary server log lines are outside this stream.
    """
    decoder = json.JSONDecoder()
    records = []
    for line in content.splitlines():
        if not line.startswith('{"event":'):
            continue
        remaining = line
        while remaining:
            value, end = decoder.raw_decode(remaining)
            if type(value) is not dict or type(value.get("event")) is not str:
                raise ValueError("Invalid queue verification event.")
            records.append(value)
            remaining = remaining[end:].lstrip()
    return records


class Fixture:
    def __init__(self, suffix, directory, cases="base"):
        assert cases in (
            "base",
            "terminal_readback",
            "cancelled_original",
            "checkpoints",
            "uncertain",
            "collection",
            "collection_auth",
            "original_auth",
            "extensions",
            "partial_extensions",
            "strategy_extension",
            "source_extension",
            "source_extension_auth",
            "translation_extension_auth",
            "strategy_extension_auth",
        )
        self.cases = cases
        assert re.fullmatch(r"[a-f0-9]{12}", suffix)
        self.suffix = suffix
        self.directory = directory.resolve(strict=True)
        raw = (self.directory / "driver-fixture.json").read_bytes()
        assert len(raw) < 65_536
        fixture = json.loads(raw)
        assert fixture["scope"] == "task-owned-offline-queue-driver-v1"
        assert fixture["suffix"] == suffix
        self.owners = [UUID(owner) for owner in fixture["owners"]]
        self.headers = fixture["headers"]
        self.reauth_headers = fixture["reauth_headers"]
        self.port = 18080
        self.base = "http://127.0.0.1:18080"
        for key in ("admin_url", "operator_url"):
            url = make_url(fixture[key])
            assert url.host == "127.0.0.1" and url.port == 5432
            assert url.database == "gmi_g16w_" + suffix
            assert url.username.endswith(suffix) and url.query["sslmode"] == "disable"
        self.admin = create_postgresql_engine(make_url(fixture["admin_url"]))
        self.operator = create_postgresql_engine(make_url(fixture["operator_url"]))
        with self.admin.connect() as c:
            self.contract = admit_product_job_catalog(c)
        self.sequence, self.active, self.receipts = 0, False, []
        self.results = []
        self.checkpoint_guards = []

    def command(self, action, value):
        self.sequence += 1
        name = "control-request-" + str(self.sequence) + ".json"
        destination = self.directory / name
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(dict(sequence=self.sequence, action=action, value=value)),
            encoding="utf-8",
        )
        temporary.replace(destination)
        response = self.directory / ("control-response-" + str(self.sequence) + ".json")
        deadline = time.monotonic() + 50
        while time.monotonic() < deadline:
            if response.exists():
                raw = response.read_bytes()
                assert len(raw) < 2048
                return json.loads(raw)
            time.sleep(0.1)
        raise AssertionError("Bounded host control response was not received.")

    def start(self, fault="none", *, startup_wait=30):
        assert not self.active
        assert self.command("start", fault)["started"]
        self.active = True
        started = time.monotonic()
        deadline = started + startup_wait
        probes = []
        while time.monotonic() < deadline:
            try:
                status = self.request("GET", "/api/v1/session", owner=1).status_code
                probes.append(dict(status=status, elapsed=time.monotonic() - started))
                if status == 200:
                    print(json.dumps(dict(startup_probes=probes)), flush=True)
                    return
            except httpx.TransportError as error:
                probes.append(
                    dict(error=type(error).__name__, elapsed=time.monotonic() - started)
                )
            time.sleep(0.5)
        raise AssertionError(
            "Protected Linux HTTP startup was not established: " + json.dumps(probes)
        )

    def stop(self, *, kill=False):
        if self.active:
            receipt = self.command("stop", kill)
            assert receipt["stopped"]
            self.receipts.append(receipt)
            self.active = False

    def request(self, method, path, *, owner=1, body=None, request=None, client=None):
        headers = dict(self.headers[owner], Host=ORIGIN.removeprefix("https://"))
        if request is not None:
            headers["Idempotency-Key"] = str(request)
        if client is not None:
            return client.request(method, path, headers=headers, json=body)
        with httpx.Client(base_url=self.base, trust_env=False, timeout=15) as owned:
            return owned.request(method, path, headers=headers, json=body)

    def control(self, claiming):
        with self.operator.begin() as c:
            current = c.scalar(text(CONTROL), dict(request=uuid4()))
            assert isinstance(current, dict)
            value = dict(current, revision=current["revision"] + 1, claiming=claiming)
            observed = c.scalar(
                text(CONFIGURE),
                dict(
                    request=uuid4(),
                    expected=current["revision"],
                    value=json.dumps(value),
                ),
            )
            assert observed == value

    def counts(self):
        with self.admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count,"
                        "(SELECT count(*) FROM gmi.daily_product_attempts),"
                        "(SELECT count(*) FROM gmi.automatic_research_plans) "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def select(self, owner):
        search = self.request(
            "POST",
            SEARCH,
            owner=owner,
            body=dict(game_name="Clockwork Orchard", language="en"),
        )
        assert search.status_code == 200, search.status_code
        selected = self.request(
            "POST",
            PREPARE,
            owner=owner,
            body=dict(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        )
        assert selected.status_code == 200, selected.status_code
        return dict(
            selection=selected.json()["data"]["selection"], report_language="en"
        )

    def state(self, request, owner):
        result = self.request(
            "GET", "/api/v1/research-products/" + str(request), owner=owner
        )
        assert result.status_code in (200, 202), result.status_code
        return result.json()["data"]

    def wait_event(self, event):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if self.command("event", event)["observed"]:
                return
            time.sleep(0.5)
        raise AssertionError("Expected fault boundary was not observed: " + event)

    def complete(self, request, owner, before, kind="report", expected="completed"):
        deadline = time.monotonic() + 90
        states = []
        while time.monotonic() < deadline:
            state = self.state(request, owner)
            states.append((state["state"], state["phase"]))
            if state["state"] in (
                "completed",
                "partial",
                "failed",
                "cancelled",
                "expired",
            ):
                break
            time.sleep(1)
        if kind == "report" and state["state"] in {"completed", "partial", "failed"}:
            # Capture independently before disposal, even if a later gate fails.
            record_readback(
                self.admin,
                [request],
                self.suffix,
                self.directory / ("readback-" + str(request) + ".json"),
            )
        assert state["state"] == expected, states[-12:]
        report = state["report_id"]
        with self.admin.connect() as c:
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            )
            attempt = ProductAttempt.model_validate_json(json.dumps(raw))
            assert attempt.closed_at is not None
            assert (attempt.result is not None) == (expected == "completed")
            assert attempt.kind == kind
            assert attempt.successful_report is (
                kind == "report" and expected == "completed"
            )
            assert attempt.original.report_id == report and attempt.held_units == 0
            assert c.scalar(
                text(
                    "SELECT command_content IS NULL AND quote_content IS NULL "
                    "AND credential_digest IS NULL AND worker_id IS NULL "
                    "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            )
        after = self.counts()
        assert after[1:3] == (0, 0)
        assert after[3:5] == (
            before[3] + 1,
            before[4] + (kind == "report" and expected == "completed"),
        )
        detail = self.request("GET", "/api/v1/reports/" + report, owner=owner)
        assert detail.status_code == 200
        assert (
            self.request(
                "GET",
                "/api/v1/research-products/" + str(request),
                owner=(owner + 1) % 3,
            ).status_code
            == 404
        )
        return state

    def reauthenticate(self, request, owner):
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            status = self.state(request, owner)
            if status["state"] == "awaiting_auth":
                break
            assert status["state"] not in ("completed", "partial", "failed")
            time.sleep(0.5)
        else:
            raise AssertionError("Expired authentication was not projected.")
        self.control(False)
        session = self.request("GET", "/api/v1/session", owner=owner)
        assert session.status_code == 200
        self.headers[owner]["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
        response = self.request(
            "POST",
            "/api/v1/research-products/" + str(request) + "/reauthorize",
            owner=owner,
            body={},
        )
        assert response.status_code == 202, response.status_code
        restored = response.json()["data"]
        assert restored["state"] == "recovering"
        for field in (
            "request_id",
            "accepted_at",
            "wait_deadline",
            "execution_started_at",
            "execution_deadline",
        ):
            assert restored[field] == status[field]
        self.control(True)

    def collection_checkpoint(self, request, owner):
        with self.admin.connect() as c:
            rows = c.execute(
                text(
                    "SELECT r.run_id,r.binding_sha256,r.plan,r.collection_receipts,"
                    "r.revision,r.created_at,r.closed_at,r.bundle_sha256,b.sha256,"
                    "encode(sha256(b.content),'hex'),"
                    "(SELECT count(*) FROM gmi.competition_collection_events e "
                    "WHERE e.owner_user_id=r.owner_user_id AND e.run_id=r.run_id) "
                    "FROM gmi.competition_collection_runs r JOIN "
                    "gmi.competition_collection_artifacts b "
                    "USING(owner_user_id,run_id) "
                    "WHERE r.owner_user_id=:o AND r.product_attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            ).all()
            assert len(rows) == 1
            return rows[0]

    def inspect_checkpoint(self, request, owner):
        # Exercise the actual function-owner role with an unrelated ambient
        # owner. No RLS/grant is relaxed and no production data is involved.
        query = text(
            "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
            "WHERE owner_user_id=:o AND request_id=:r"
        )
        values = dict(o=self.owners[owner], r=request)
        foreign = str(self.owners[(owner + 1) % len(self.owners)])
        with self.admin.connect() as c:
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            c.execute(
                text("SELECT set_config('app.current_user_id',:o,true)"),
                dict(o=foreign),
            )
            assert c.scalar(query, values) is True
            assert (
                c.scalar(text("SELECT current_setting('app.current_user_id')"))
                == foreign
            )
            invalid = text(
                "SELECT gmi.product_job_resumable(jsonb_populate_record(j,"
                "CAST(:patch AS jsonb))) FROM gmi.product_jobs j "
                "WHERE owner_user_id=:o AND request_id=:r"
            )
            for patch in (
                {"owner_user_id": foreign},
                {"request_sha256": "f" * 64},
                {"execution_deadline": "2000-01-01T00:00:00Z"},
                {"cancellation_requested_at": "2000-01-01T00:00:00Z"},
                {"report_id": "report-ffffffffffff"},
            ):
                assert c.scalar(invalid, dict(values, patch=json.dumps(patch))) is False
                assert (
                    c.scalar(text("SELECT current_setting('app.current_user_id')"))
                    == foreign
                )
            c.rollback()
        with self.admin.connect() as c:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            assert c.scalar(query, values) is False
            c.rollback()
        with self.admin.connect() as c:
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            c.execute(
                text(
                    "SELECT set_config('app.current_user_id',owner_user_id::text,true),"
                    "set_config('app.password_session_id',session_id::text,true),"
                    "set_config('app.password_credential_digest',"
                    "encode(credential_digest,'hex'),true),"
                    "set_config('app.password_policy_version',session_policy,true),"
                    "set_config('app.password_deadline',session_deadline::text,true),"
                    "set_config('app.product_job_worker',worker_id::text,true),"
                    "set_config('app.product_job_fence',fence::text,true) "
                    "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                ),
                values,
            )
            plan_session = (
                "SELECT gmi.product_job_plan_session(p) "
                "FROM gmi.automatic_research_plans p "
                "WHERE owner_user_id=:o AND attempt_id=:r"
            )
            assert c.scalar(text(plan_session), values) is True
            for setting, invalid in (
                ("app.current_user_id", foreign),
                ("app.password_session_id", str(uuid4())),
                ("app.product_job_worker", str(uuid4())),
                ("app.product_job_fence", "2147483647"),
            ):
                savepoint = c.begin_nested()
                c.execute(
                    text("SELECT set_config(:setting,:invalid,true)"),
                    dict(setting=setting, invalid=invalid),
                )
                rejected(c, plan_session, values, "P0001")
                savepoint.rollback()
            assert c.scalar(text(plan_session), values) is True
            c.rollback()
        with self.admin.connect() as c:
            run = c.execute(
                text(
                    "SELECT run_id,report_id,binding_sha256,plan FROM "
                    "gmi.competition_collection_runs WHERE owner_user_id=:o "
                    "AND product_attempt_id=:r AND state='collected'"
                ),
                values,
            ).first()
            if run is not None:
                c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                c.execute(
                    text("SELECT set_config('app.current_user_id',:o,true)"),
                    dict(o=str(self.owners[owner])),
                )
                rejected(
                    c,
                    "SELECT gmi.competition_collection_command("
                    ":o,:report,:run,'inspect',NULL,:binding,"
                    "CAST(:plan AS jsonb),NULL)",
                    dict(
                        o=self.owners[owner],
                        report=run[1],
                        run=run[0],
                        binding=run[2],
                        plan=json.dumps(run[3]),
                    ),
                    "P0001",
                )
                c.rollback()
                for mutation in (
                    "DELETE FROM gmi.competition_collection_artifacts "
                    "WHERE owner_user_id=:o AND run_id=:run",
                    "UPDATE gmi.competition_collection_artifacts "
                    "SET retention_until='2000-01-01Z' "
                    "WHERE owner_user_id=:o AND run_id=:run",
                ):
                    c.execute(text(mutation), dict(o=self.owners[owner], run=run[0]))
                    c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                    assert c.scalar(query, values) is False
                    c.rollback()
        return [
            "stored-owner RLS and ambient-context restoration",
            "owner/request/deadline/cancellation/report mismatch refusal",
            "revoked uniform policy refuses continuation",
            "plan session requires exact owner/session/current worker and fence",
            *(
                ["missing lease or unavailable/expired source checkpoint refused"]
                if run is not None
                else []
            ),
        ]

    def observed_stages(self):
        stages = []
        logs = sorted(
            self.directory.glob("gmi-queue-app-*.log"),
            key=lambda path: int(path.stem.rsplit("-", 1)[1]),
        )
        for log in logs:
            for event in event_records(log.read_text(encoding="utf-8")):
                if event["event"] == "model_boundary":
                    stages.append(event["stage"])
        return stages

    def source_extension(self):
        fresh_auth = self.cases == "source_extension_auth"
        owner, root_request = (0 if fresh_auth else 1), uuid4()
        self.control(False)
        body, before = self.select(owner), self.counts()
        assert (
            self.request(
                "POST", GENERATE, owner=owner, body=body, request=root_request
            ).status_code
            == 202
        )
        self.control(True)
        root = self.complete(root_request, owner, before)
        report = root["report_id"]
        endpoint = "/api/v1/reports/" + report + "/strategy"
        previous = self.request("GET", endpoint, owner=owner)
        assert previous.status_code == 200
        with self.admin.connect() as c:
            raw_plan, content = c.execute(
                text(
                    "SELECT r.plan,b.content FROM gmi.competition_collection_runs r "
                    "JOIN gmi.competition_collection_artifacts b "
                    "USING(owner_user_id,run_id) "
                    "WHERE r.owner_user_id=:o AND r.product_attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=root_request),
            ).one()
            legacy_plan = c.scalar(
                text("SELECT plan FROM gmi.strategy_control WHERE owner_user_id=:o"),
                dict(o=self.owners[0]),
            )
        collected_plan = CompetitionPlan.model_validate_json(json.dumps(raw_plan))
        model = StrategyPlan.model_validate_json(json.dumps(legacy_plan)).model_copy(
            update={"owner_user_id": self.owners[owner]}
        )
        uses = (*collected_plan.profiles, *(h.use for h in collected_plan.histories))
        # A request-scoped automatic plan cannot be adopted through the legacy
        # standalone configuration. Reuse that entry's existing finite model
        # policy and the exact synthetic source targets, with its valid format.
        plan = CompetitionPlan.model_validate(
            {
                **collected_plan.model_dump(),
                "version": (
                    "strategic-competition-plan-v3"
                    if any(u.retention_until is None for u in uses)
                    else "strategic-competition-plan-v2"
                ),
                "model_plan": model,
                "deadline_seconds": CompetitionBudget(
                    len(collected_plan.profiles), len(collected_plan.histories)
                ).strategy_seconds,
            }
        )
        bundle = CompetitionBundle.model_validate_json(bytes(content))
        selection = bundle.base.scope.subjects[0]
        with self.operator.begin() as c:
            assert c.scalar(
                text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
                dict(o=self.owners[owner], p=plan.model_plan.model_dump_json()),
            )
            assert c.scalar(
                text(
                    "SELECT gmi.configure_competition_collection("
                    ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
                ),
                dict(
                    o=self.owners[owner],
                    p=plan.model_dump_json(),
                    r=json.dumps(
                        [
                            CollectionReceipt(call=call).model_dump(mode="json")
                            for call in plan.calls
                        ]
                    ),
                ),
            )
        self.control(False)
        request = uuid4()
        body = dict(
            prior_attempt=previous.json()["data"]["attempt_id"],
            request=dict(
                version="strategic-competition-request-v1",
                purpose="Synthetic saved source continuation",
                platform=bundle.base.scope.platform,
                region=bundle.base.scope.region,
                as_of=bundle.base.scope.as_of.isoformat(),
                selections=[
                    dict(
                        report_id=report,
                        original_sha256=selection.original_sha256,
                        role="target",
                        selection_reason="Synthetic target",
                    )
                ],
            ),
        )
        before = self.counts()
        accepted = self.request(
            "POST", endpoint, owner=owner, body=body, request=request
        )
        assert accepted.status_code == 202, accepted.status_code
        assert self.counts() == before
        self.stop()
        self.start("saved_extension_collection")
        self.control(True)
        self.wait_event("checkpoint_committed")
        self.control(False)
        checkpoint = self.collection_checkpoint(request, owner)
        with self.admin.connect() as c:
            raw, started, deadline = c.execute(
                text(
                    "SELECT a.state,j.execution_started_at,j.execution_deadline "
                    "FROM gmi.daily_product_attempts a JOIN gmi.product_jobs j "
                    "ON j.owner_user_id=a.owner_user_id AND j.request_id=a.attempt_id "
                    "WHERE a.owner_user_id=:o AND a.attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            ).one()
            attempt = ProductAttempt.model_validate_json(json.dumps(raw))
            assert all(s.state == "planned" for s in attempt.stages)
            assert attempt.closed_at is None
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            query = text(
                "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
                "WHERE owner_user_id=:o AND request_id=:r"
            )
            values = dict(o=self.owners[owner], r=request)
            assert c.scalar(query, values) is True
            c.rollback()
            # Revoked exact source authority must prevent continuation even
            # though the complete saved bundle is still retained.
            c.execute(
                text(
                    "UPDATE gmi.competition_collection_control SET enabled=false "
                    "WHERE owner_user_id=:o"
                ),
                values,
            )
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            assert c.scalar(query, values) is False
            c.rollback()
            # A saved collection remains inspectable by the current fenced
            # worker after reservation, but must not authorize another restart.
            # Use the existing permit and accounting commands; rollback before
            # the HTTP run. A direct row insert is intentionally forbidden.
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            c.execute(
                text(
                    "SELECT set_config('app.current_user_id',owner_user_id::text,true),"
                    "set_config('app.password_session_id',session_id::text,true),"
                    "set_config('app.password_credential_digest',"
                    "encode(credential_digest,'hex'),true),"
                    "set_config('app.password_policy_version',session_policy,true),"
                    "set_config('app.password_deadline',session_deadline::text,true),"
                    "set_config('app.product_job_worker',worker_id::text,true),"
                    "set_config('app.product_job_fence',fence::text,true) "
                    "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                ),
                values,
            )
            model_values = dict(values, run=checkpoint[0])
            assert (
                c.scalar(
                    text("SELECT gmi.model_queue_command(:o,'strategy',:run,'enter')"),
                    model_values,
                )
                == "ready"
            )
            reserved = c.scalar(
                text(
                    "SELECT gmi.strategy_command(r.owner_user_id,r.report_id,"
                    "r.run_id,'reserve',NULL,"
                    "(SELECT s.run_id FROM gmi.strategy_attempts s "
                    "WHERE s.owner_user_id=r.owner_user_id AND s.report_id=r.report_id "
                    "ORDER BY s.created_at DESC,s.run_id DESC LIMIT 1),"
                    "r.binding_sha256,r.plan->'model_plan',"
                    "(SELECT jsonb_agg(jsonb_build_object('report_id',i.report_id,"
                    "'original_sha256',i.original_sha256) ORDER BY i.report_id) "
                    "FROM gmi.competition_collection_inputs i "
                    "WHERE i.owner_user_id=r.owner_user_id AND i.run_id=r.run_id),"
                    "NULL,NULL) FROM gmi.competition_collection_runs r "
                    "WHERE r.owner_user_id=:o AND r.run_id=:run"
                ),
                model_values,
            )
            assert reserved["state"] == "reserved"
            assert c.scalar(query, values) is False
            assert (
                c.scalar(
                    text(
                        "SELECT gmi.product_job_collection_checkpoint(j) "
                        "FROM gmi.product_jobs j WHERE owner_user_id=:o "
                        "AND request_id=:r"
                    ),
                    values,
                )
                == checkpoint[0]
            )
            c.rollback()
            c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
            assert c.scalar(query, values) is True
            c.rollback()
        self.stop(kill=True)
        expected = [
            "JointExtractionContent",
            "JointSynthesisContent",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
        assert self.observed_stages() == expected
        if fresh_auth:
            with self.admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.application_sessions "
                        "SET revoked_at=clock_timestamp() "
                        "WHERE session_id=(SELECT session_id FROM gmi.product_jobs "
                        "WHERE owner_user_id=:o AND request_id=:r)"
                    ),
                    dict(o=self.owners[owner], r=request),
                )
            self.headers[owner] = self.reauth_headers
        self.start()
        self.control(True)
        if fresh_auth:
            self.reauthenticate(request, owner)
        finished = self.complete(request, owner, before, "strategy")
        assert finished["report_id"] == report
        assert self.collection_checkpoint(request, owner) == checkpoint
        with self.admin.connect() as c:
            recovered, fresh_start, fresh_end = c.execute(
                text(
                    "SELECT a.state,j.execution_started_at,j.execution_deadline "
                    "FROM gmi.daily_product_attempts a JOIN gmi.product_jobs j "
                    "ON j.owner_user_id=a.owner_user_id AND j.request_id=a.attempt_id "
                    "WHERE a.owner_user_id=:o AND a.attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            ).one()
            recovered = ProductAttempt.model_validate_json(json.dumps(recovered))
            assert recovered.original == attempt.original
            assert (fresh_start, fresh_end) == (started, deadline)
            assert all(s.state == "settled" for s in recovered.stages)
        settled = self.counts()
        replay = self.request("POST", endpoint, owner=owner, body=body, request=request)
        assert replay.status_code == 200 and replay.json()["data"] == finished
        assert self.counts() == settled
        self.stop()
        assert self.observed_stages() == expected + [
            "StrategySynthesisContent",
            "StrategyReviewContent",
        ]
        self.results.append(
            dict(
                kind="strategy",
                fault="saved_extension_collection",
                killed=True,
                completed=True,
                collection_receipts_unchanged=True,
                execution_clock_unchanged=True,
                exact_plan_revocation_checked=True,
                fresh_authentication=fresh_auth,
                duplicate_dispatch=False,
                input_purged=True,
                replay_and_owner_isolation=True,
                cumulative_model_boundaries=7,
            )
        )
        return self.results

    def partial_projection_guards(self, request, owner, attempt, kind):
        values = dict(owner=self.owners[owner], request=request)
        artifact = (
            "gmi.report_translation_artifacts"
            if kind == "translation"
            else "gmi.strategy_artifacts"
        )
        key = "attempt_id" if kind == "translation" else "run_id"
        operation = attempt.stages[0].execution.request.operation_id
        for change in (
            "intact",
            "no_owner",
            "foreign_owner",
            "missing",
            "changed_bytes",
        ):
            with self.admin.connect() as c:
                # Only fixed task-fixture identifiers above enter this SQL.
                if change == "missing":
                    c.execute(
                        text("DELETE FROM " + artifact + " WHERE " + key + "=:id"),
                        dict(id=operation),
                    )
                elif change == "changed_bytes":
                    statement = (
                        "UPDATE "
                        + artifact
                        + " SET content=content||decode('20','hex'),"
                        "sha256=encode(sha256(content||decode('20','hex')),'hex') "
                        "WHERE " + key + "=:id"
                    )
                    c.execute(text(statement), dict(id=operation))
                c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                ambient = (
                    ""
                    if change == "no_owner"
                    else str(self.owners[(owner + 1) % len(self.owners)])
                    if change == "foreign_owner"
                    else str(self.owners[owner])
                )
                c.execute(
                    text("SELECT set_config('app.current_user_id',:owner,true)"),
                    dict(owner=ambient),
                )
                now = c.scalar(text("SELECT clock_timestamp()"))
                closed = attempt.fail_after_fencing(now)
                usage = write_fixture(c, values, closed)
                assert (
                    c.scalar(text("SELECT current_setting('app.current_user_id',true)"))
                    == ambient
                )
                c.execute(text("RESET ROLE"))
                projected = c.execute(
                    text(
                        "SELECT state,command_content IS NULL FROM gmi.product_jobs "
                        "WHERE owner_user_id=:owner AND request_id=:request"
                    ),
                    values,
                ).one()
                assert projected == (
                    ("failed" if change in {"missing", "changed_bytes"} else "partial"),
                    True,
                )
                assert usage.successful_reports == 1  # Only the earlier root.
                c.rollback()
        self.checkpoint_guards.append(
            dict(
                kind=kind,
                intact_partial=True,
                missing_and_changed_artifacts_refused=True,
                absent_and_foreign_ambient_owner_restored=True,
            )
        )

    def completed_extensions(self):
        partial_flow = self.cases == "partial_extensions"
        fresh_auth = self.cases in {
            "translation_extension_auth",
            "strategy_extension_auth",
        }
        owner, request = (0 if fresh_auth else 1), uuid4()
        self.control(False)
        body, before = self.select(owner), self.counts()
        assert (
            self.request(
                "POST", GENERATE, owner=owner, body=body, request=request
            ).status_code
            == 202
        )
        self.control(True)
        root = self.complete(request, owner, before)
        report = root["report_id"]
        prior = self.request(
            "GET", "/api/v1/reports/" + report + "/strategy", owner=owner
        )
        assert prior.status_code == 200
        prior_strategy = prior.json()["data"]["attempt_id"]
        with self.admin.connect() as c:
            original = c.scalar(
                text(
                    "SELECT state#>>'{original,content_sha256}' FROM "
                    "gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            )
            raw_plan = c.scalar(
                text("SELECT plan FROM gmi.strategy_control WHERE owner_user_id=:o"),
                dict(o=self.owners[0]),
            )
        plan = StrategyPlan.model_validate_json(json.dumps(raw_plan)).model_copy(
            update={"owner_user_id": self.owners[owner]}
        )
        # Only the synthetic legacy saved-strategy entry needs this separate
        # plan. Normal root A/B above uses the automatic admitted-account policy.
        with self.operator.begin() as c:
            assert c.scalar(
                text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
                dict(o=self.owners[owner], p=plan.model_dump_json()),
            )
        self.stop()
        expected = self.observed_stages()
        assert expected == [
            "JointExtractionContent",
            "JointSynthesisContent",
            "DraftSynthesis",
            "DraftReview",
            "JointTranslationContent",
        ]
        kinds = (
            ("translation",)
            if self.cases == "translation_extension_auth"
            else ("strategy",)
            if self.cases in {"strategy_extension", "strategy_extension_auth"}
            else ("translation", "strategy")
        )
        for kind in kinds:
            self.start()
            self.control(False)
            with self.admin.connect() as c:
                recent, wait, limit = c.execute(
                    text(
                        "SELECT count(*),greatest(0,extract(epoch FROM "
                        "min(accepted_at)+interval '60 seconds'-clock_timestamp())),"
                        "(SELECT accepted_per_owner_minute "
                        "FROM gmi.product_queue_control) "
                        "FROM gmi.product_jobs WHERE owner_user_id=:o "
                        "AND accepted_at>clock_timestamp()-interval '60 seconds'"
                    ),
                    dict(o=self.owners[owner]),
                ).one()
            if recent >= limit:
                assert 0 <= wait <= 60
                time.sleep(float(wait) + 0.05)
            request = uuid4()
            endpoint = "/api/v1/reports/" + report + "/" + kind
            body = dict(mode="add", prior_attempt=None)
            if kind == "translation":
                endpoint += "?language=zh-CN"
            else:
                body = dict(
                    prior_attempt=prior_strategy,
                    request=dict(
                        purpose="Synthetic saved-report strategy",
                        platform="Windows",
                        region="US",
                        as_of=datetime.now(UTC).isoformat(),
                        selections=[
                            dict(
                                report_id=report,
                                original_sha256=original,
                                role="target",
                                selection_reason="Synthetic target",
                            )
                        ],
                    ),
                )
            before = self.counts()
            accepted = self.request(
                "POST", endpoint, owner=owner, body=body, request=request
            )
            assert accepted.status_code == 202, (kind, accepted.status_code)
            assert accepted.json()["data"]["state"] == "queued"
            assert self.counts() == before
            self.stop()
            self.start(
                "partial_extension"
                if partial_flow and kind == "translation"
                else "completed_extension"
            )
            self.control(True)
            self.wait_event("checkpoint_committed")
            self.control(False)
            with self.admin.connect() as c:
                raw = c.scalar(
                    text(
                        "SELECT state FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:o AND attempt_id=:r"
                    ),
                    dict(o=self.owners[owner], r=request),
                )
                attempt = ProductAttempt.model_validate_json(json.dumps(raw))
                assert attempt.closed_at is None and attempt.result is None
                assert all(s.state == "settled" for s in attempt.stages)
                frozen = c.execute(
                    text(
                        "SELECT execution_started_at,execution_deadline FROM "
                        "gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                    ),
                    dict(o=self.owners[owner], r=request),
                ).one()
                c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                query = text(
                    "SELECT gmi.product_job_resumable(jsonb_populate_record(j,"
                    "CAST(:patch AS jsonb))) FROM gmi.product_jobs j "
                    "WHERE owner_user_id=:o AND request_id=:r"
                )
                values = dict(o=self.owners[owner], r=request)
                assert c.scalar(query, dict(values, patch="{}")) is True
                for patch in (
                    {"owner_user_id": str(self.owners[(owner + 1) % len(self.owners)])},
                    {"request_sha256": "f" * 64},
                    {"command_content": None},
                    {"report_id": "report-ffffffffffff"},
                    {"execution_deadline": "2000-01-01T00:00:00Z"},
                    {"cancellation_requested_at": "2000-01-01T00:00:00Z"},
                ):
                    assert (
                        c.scalar(query, dict(values, patch=json.dumps(patch))) is False
                    )
                c.rollback()
            view = self.request("GET", endpoint, owner=owner)
            assert view.status_code == 200
            revision_key = "current_revision" if kind == "translation" else "attempt_id"
            revision = view.json()["data"][revision_key]
            assert revision
            if partial_flow:
                self.partial_projection_guards(request, owner, attempt, kind)
                if kind == "translation":
                    with self.admin.connect() as c:
                        document = c.scalar(
                            text(
                                "SELECT convert_from(content,'UTF8')::jsonb "
                                "FROM gmi.report_translation_artifacts "
                                "WHERE attempt_id=:id"
                            ),
                            dict(id=revision),
                        )
                    presentation = document["presentation"]
                    assert presentation["coverage"] == "partial"
                    assert presentation["translations"]
                    assert presentation["untranslated_unit_ids"]
            settled = self.counts()
            self.stop(kill=True)
            expected += (
                ["JointTranslationContent"]
                if kind == "translation"
                else ["StrategySynthesisContent", "StrategyReviewContent"]
            )
            assert self.observed_stages() == expected
            if fresh_auth:
                with self.admin.begin() as c:
                    c.execute(
                        text(
                            "UPDATE gmi.application_sessions "
                            "SET revoked_at=clock_timestamp() "
                            "WHERE session_id=(SELECT session_id FROM gmi.product_jobs "
                            "WHERE owner_user_id=:o AND request_id=:r)"
                        ),
                        dict(o=self.owners[owner], r=request),
                    )
                self.headers[owner] = self.reauth_headers
            self.start()
            if partial_flow and kind == "strategy":
                cancelled = self.request(
                    "POST",
                    "/api/v1/research-products/" + str(request) + "/cancel",
                    owner=owner,
                    body={},
                )
                assert cancelled.status_code == 202
            self.control(True)
            if fresh_auth:
                self.reauthenticate(request, owner)
            finished = self.complete(
                request,
                owner,
                before,
                kind,
                expected="partial" if partial_flow else "completed",
            )
            assert finished["report_id"] == report and self.counts() == settled
            with self.admin.connect() as c:
                raw = c.scalar(
                    text(
                        "SELECT state FROM gmi.daily_product_attempts "
                        "WHERE owner_user_id=:o AND attempt_id=:r"
                    ),
                    dict(o=self.owners[owner], r=request),
                )
                recovered = ProductAttempt.model_validate_json(json.dumps(raw))
                assert recovered.stages == attempt.stages
                assert recovered.original == attempt.original
                assert (
                    c.execute(
                        text(
                            "SELECT execution_started_at,execution_deadline FROM "
                            "gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                        ),
                        dict(o=self.owners[owner], r=request),
                    ).one()
                    == frozen
                )
            view = self.request("GET", endpoint, owner=owner)
            assert view.status_code == 200
            assert view.json()["data"][revision_key] == revision
            replay = self.request(
                "POST", endpoint, owner=owner, body=body, request=request
            )
            assert replay.status_code == 200 and replay.json()["data"] == finished
            assert self.counts() == settled
            self.stop()
            assert self.observed_stages() == expected
            self.results.append(
                dict(
                    kind=kind,
                    fault="partial_extension"
                    if partial_flow
                    else "completed_extension",
                    killed=True,
                    completed=not partial_flow,
                    partial=partial_flow,
                    fresh_authentication=fresh_auth,
                    duplicate_dispatch=False,
                    fee_receipts_unchanged=True,
                    saved_revision_unchanged=True,
                    execution_clock_unchanged=True,
                    input_purged=True,
                    replay_and_owner_isolation=True,
                    cumulative_model_boundaries=len(expected),
                )
            )
            print(json.dumps(dict(case=kind, state=finished["state"])), flush=True)
        return self.results

    def uncertain(self):
        owner, request = 1, uuid4()
        self.control(False)
        body, before = self.select(owner), self.counts()
        accepted = self.request(
            "POST", GENERATE, owner=owner, body=body, request=request
        )
        assert accepted.status_code == 202
        self.stop()
        self.start("model:JointExtractionContent")
        self.control(True)
        self.wait_event("model_boundary")
        with self.admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT gmi.next_model_recovery()<=q.deadline "
                        "FROM gmi.model_queue q JOIN gmi.daily_product_operations o "
                        "ON o.kind=q.kind AND o.operation_id=q.operation_id "
                        "WHERE o.owner_user_id=:o AND o.attempt_id=:r "
                        "AND o.kind='research' AND q.state='running'"
                    ),
                    dict(o=self.owners[owner], r=request),
                )
                is True
            )
        self.stop(kill=True)
        self.start()
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            state = self.state(request, owner)
            if state["state"] == "recovering":
                break
            assert state["state"] not in ("completed", "partial", "failed")
            time.sleep(1)
        assert state["state"] == "recovering" and state["report_id"] is None
        time.sleep(5)
        assert self.state(request, owner)["state"] == "recovering"
        with self.admin.connect() as c:
            raw = c.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts "
                    "WHERE owner_user_id=:o AND attempt_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            )
            attempt = ProductAttempt.model_validate_json(json.dumps(raw))
            assert not attempt.successful_report and attempt.held_units > 0
            assert attempt.stages[0].state in {
                "claimed",
                "dispatched",
                "uncertain",
                "unconfirmed",
            }
            assert c.scalar(
                text(
                    "SELECT worker_id IS NULL AND command_content IS NOT NULL "
                    "FROM gmi.product_jobs WHERE owner_user_id=:o AND request_id=:r"
                ),
                dict(o=self.owners[owner], r=request),
            )
        after = self.counts()
        assert after[0] == before[0] and after[1] > before[1]
        assert after[3:5] == (before[3] + 1, before[4] + 1)
        assert (
            self.request(
                "GET", "/api/v1/research-products/" + str(request), owner=0
            ).status_code
            == 404
        )
        # Wait for the real, unchanged model permit deadline. Do not advance
        # timestamps or invoke an operator cost override to obtain closure.
        with self.admin.connect() as c:
            remaining = c.scalar(
                text(
                    "SELECT extract(epoch FROM (q.deadline-clock_timestamp())) "
                    "FROM gmi.model_queue q JOIN gmi.daily_product_operations o "
                    "ON o.kind=q.kind AND o.operation_id=q.operation_id "
                    "WHERE o.owner_user_id=:o AND o.attempt_id=:r "
                    "AND o.kind='research' AND q.state='running'"
                ),
                dict(o=self.owners[owner], r=request),
            )
        assert remaining is not None and 0 < remaining <= 300
        final_deadline = time.monotonic() + float(remaining) + 45
        while time.monotonic() < final_deadline:
            state = self.state(request, owner)
            if state["state"] == "failed":
                break
            assert state["state"] == "recovering", state["state"]
            time.sleep(2)
        assert state["state"] == "failed" and state["report_id"] is None
        record_readback(
            self.admin,
            [request],
            self.suffix,
            self.directory / ("readback-" + str(request) + ".json"),
        )
        with self.admin.connect() as c:
            values = dict(o=self.owners[owner], r=request)
            final, inputs_cleared = c.execute(
                text(
                    "SELECT a.state,j.command_content IS NULL AND "
                    "j.quote_content IS NULL AND j.credential_digest IS NULL "
                    "AND j.worker_id IS NULL FROM gmi.daily_product_attempts a "
                    "JOIN gmi.product_jobs j ON j.owner_user_id=a.owner_user_id "
                    "AND j.request_id=a.attempt_id "
                    "WHERE a.owner_user_id=:o AND a.attempt_id=:r"
                ),
                values,
            ).one()
            closed = ProductAttempt.model_validate_json(json.dumps(final))
            assert inputs_cleared and closed.closed_at is not None
            assert closed.closed_at < closed.expires_at
            assert not closed.successful_report and closed.result is None
            assert closed.stages[0].state in {"uncertain", "unconfirmed"}
            assert all(s.state == "cancelled" for s in closed.stages[1:])
            assert closed.held_units == attempt.stages[0].reserved_units > 0
            assert closed.spent_units == attempt.spent_units == 0
            usage = DailyUsage.model_validate_json(
                json.dumps(
                    c.scalar(
                        text(
                            "SELECT usage FROM gmi.daily_product_days "
                            "WHERE owner_user_id=:o AND day=:day"
                        ),
                        dict(values, day=closed.window.day),
                    )
                )
            )
            # The process vanished inside the client before a retained response
            # observation. Keep the liability; do not invent invocation proof.
            assert closed.stages[0].state == "unconfirmed"
            assert not closed.dispatched
            assert usage.paid_attempts == usage.successful_reports == 0
            assert usage.reserved_attempts == usage.reserved_reports == 0
            assert usage.spent_units == 0 and usage.held_units == closed.held_units
            unresolved = c.execute(
                text(
                    "SELECT i.held_units,q.state,r.retained_unknown,"
                    "r.released_undispatched FROM gmi.model_risk_isolations i "
                    "JOIN gmi.model_queue q USING(kind,operation_id) "
                    "JOIN gmi.model_queue_recoveries r USING(kind,operation_id) "
                    "JOIN gmi.daily_product_operations o "
                    "ON o.kind=i.kind AND o.operation_id=i.operation_id "
                    "WHERE o.owner_user_id=:o AND o.attempt_id=:r "
                    "AND i.resolved_at IS NULL"
                ),
                values,
            ).one()
            assert unresolved == (
                closed.held_units,
                "expired",
                closed.held_units,
                attempt.stages[1].reserved_units,
            )
        final_counts = self.counts()
        assert final_counts == (before[0], closed.held_units, 0, *after[3:])
        replay = self.request("POST", GENERATE, owner=owner, body=body, request=request)
        assert replay.status_code == 200 and replay.json()["data"] == state
        assert self.counts() == final_counts
        time.sleep(5)
        assert self.state(request, owner) == state and self.counts() == final_counts
        self.stop()
        assert self.observed_stages() == ["JointExtractionContent"]
        self.results.append(
            dict(
                fault="model:JointExtractionContent",
                completed=False,
                terminal_state="failed",
                duplicate_dispatch=False,
                retained_risk=True,
                execution_slot_released=True,
                unused_risk_released=True,
                input_purged=True,
                terminal_recovery_verified=True,
                real_deadline_wait_seconds=float(remaining),
            )
        )
        return self.results

    def terminal_readback(self):
        """Genuine synthetic outcomes; retain rows before database shutdown."""
        requests = []
        cancellation_only = self.cases == "cancelled_original"
        cases = (
            ((1, "cancelled_original", "partial"),)
            if cancellation_only
            else (
                (0, "none", "completed"),
                (1, "terminal_partial", "partial"),
                (2, "terminal_failed", "failed"),
            )
        )
        for owner, fault, expected in cases:
            self.control(False)
            body, request, before = self.select(owner), uuid4(), self.counts()
            accepted = self.request(
                "POST", GENERATE, owner=owner, body=body, request=request
            )
            assert accepted.status_code == 202, accepted.status_code
            assert accepted.json()["data"]["state"] == "queued"
            assert self.counts() == before
            self.stop()
            self.start(fault)
            self.control(True)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                state = self.state(request, owner)
                if state["state"] in {"completed", "partial", "failed"}:
                    break
                time.sleep(1)
            observed = record_readback(
                self.admin,
                [request],
                self.suffix,
                self.directory / ("readback-" + str(request) + ".json"),
            )
            assert state["state"] == expected, state["state"]
            assert observed["complete_report_successes"] == (expected == "completed")
            with self.admin.connect() as c:
                raw, cleared = c.execute(
                    text(
                        "SELECT a.state,j.command_content IS NULL AND "
                        "j.quote_content IS NULL AND j.credential_digest IS NULL "
                        "AND j.worker_id IS NULL FROM gmi.daily_product_attempts a "
                        "JOIN gmi.product_jobs j ON j.owner_user_id=a.owner_user_id "
                        "AND j.request_id=a.attempt_id "
                        "WHERE a.owner_user_id=:o AND a.attempt_id=:r"
                    ),
                    dict(o=self.owners[owner], r=request),
                ).one()
            attempt = ProductAttempt.model_validate_json(json.dumps(raw))
            assert cleared and attempt.closed_at is not None
            assert attempt.dispatched and attempt.held_units == 0
            assert attempt.spent_units > 0
            report = state["report_id"]
            if expected == "failed":
                assert report is None and attempt.original is None
            else:
                assert attempt.original is not None
                assert report == attempt.original.report_id
                assert (
                    self.request(
                        "GET", "/api/v1/reports/" + report, owner=owner
                    ).status_code
                    == 200
                )
            settled = self.counts()
            assert settled[1:3] == (0, 0)
            assert settled[3] == before[3] + 1
            replay = self.request(
                "POST", GENERATE, owner=owner, body=body, request=request
            )
            assert replay.status_code == 200 and replay.json()["data"] == state
            assert self.counts() == settled
            assert (
                self.request(
                    "GET",
                    "/api/v1/research-products/" + str(request),
                    owner=(owner + 1) % 3,
                ).status_code
                == 404
            )
            requests.append(request)
            self.results.append(dict(outcome=expected, independent_readback=observed))
            print(json.dumps(dict(terminal=expected, readback=True)), flush=True)
        combined = record_readback(
            self.admin,
            requests,
            self.suffix,
            self.directory / "independent-terminal-readback.json",
        )
        if cancellation_only:
            # The host persists application events on stop; inspect after drain.
            self.stop()
            events = [
                event
                for log in self.directory.glob("gmi-queue-app-*.log")
                for event in event_records(log.read_text(encoding="utf-8"))
            ]
            injected = [e for e in events if e["event"] == "cancel_after_original"]
            failures = [e for e in events if e["event"] == "operation_failure"]
            assert len(injected) == len(failures) == 1
            assert (
                injected[0]["request_id"]
                == failures[0]["request_id"]
                == str(requests[0])
            )
            assert failures[0]["category"] == "CancelledError"
            assert combined["complete"] == combined["failed"] == 0
            assert combined["partial"] == combined["saved_reports_checked"] == 1
            assert (
                combined["complete_report_successes"]
                == combined["daily_successes"]
                == 0
            )
            assert self.observed_stages() == [
                "JointExtractionContent",
                "JointSynthesisContent",
            ]
        else:
            assert (
                combined["complete"] == combined["partial"] == combined["failed"] == 1
            )
            assert (
                combined["complete_report_successes"]
                == combined["daily_successes"]
                == 1
            )
            assert combined["saved_reports_checked"] == 2
        self.results.append(dict(combined_independent_readback=combined))
        return self.results

    def run(self):
        self.start()
        # Reuse the existing synthetic owner/session and saved-capacity setup.
        for index, owner in enumerate(self.owners):
            result = self.request("GET", "/api/v1/session", owner=index)
            assert result.status_code == 200, result.status_code
            self.headers[index]["X-GMI-CSRF"] = result.json()["data"]["csrf_token"]
            with self.admin.connect() as c:
                reports = tuple(
                    c.scalars(
                        text(
                            "SELECT report_id FROM gmi.automatic_reports "
                            "WHERE owner_user_id=:o AND lifecycle_state='active'"
                        ),
                        dict(o=owner),
                    )
                )
            for report in reports:
                assert (
                    self.request(
                        "DELETE", "/api/v1/reports/" + report, owner=index, body={}
                    ).status_code
                    == 200
                )
        if self.cases == "uncertain":
            return self.uncertain()
        if self.cases in {"terminal_readback", "cancelled_original"}:
            return self.terminal_readback()
        if self.cases in {
            "extensions",
            "partial_extensions",
            "strategy_extension",
            "translation_extension_auth",
            "strategy_extension_auth",
        }:
            return self.completed_extensions()
        if self.cases in {"source_extension", "source_extension_auth"}:
            return self.source_extension()
        scenarios = (
            ((1, "none", True), (0, "claim", True), (2, "saved_original", True))
            if self.cases == "base"
            else (
                (1, "saved_strategy", True),
                (0, "saved_language", True),
                (2, "saved_original", False),
            )
        )
        if self.cases == "collection":
            scenarios = ((1, "saved_collection", True),)
        elif self.cases == "collection_auth":
            scenarios = ((0, "saved_collection", True),)
        elif self.cases == "original_auth":
            scenarios = ((0, "saved_original", True),)
        expected_stages = []
        for owner, fault, kill in scenarios:
            if not self.active:
                self.start()
            self.control(False)
            frozen = None
            collected = None
            body, request = self.select(owner), uuid4()
            before = self.counts()
            if fault == "none":
                # Send the complete request and deliberately never read its response.
                headers = dict(
                    self.headers[owner],
                    Host=ORIGIN.removeprefix("https://"),
                    **{
                        "Idempotency-Key": str(request),
                        "Content-Type": "application/json",
                    },
                )
                connection = http.client.HTTPConnection(
                    "127.0.0.1", self.port, timeout=10
                )
                connection.request("POST", GENERATE, json.dumps(body).encode(), headers)
                connection.close()
            accepted = self.request(
                "POST", GENERATE, owner=owner, body=body, request=request
            )
            assert accepted.status_code == 202, (fault, accepted.status_code)
            assert accepted.json()["data"]["state"] == "queued"
            assert self.counts() == before
            self.stop(kill=True)
            if fault != "none":
                self.start(fault)
                self.control(True)
                self.wait_event(
                    "claim_committed" if fault == "claim" else "checkpoint_committed"
                )
                if fault == "claim":
                    assert self.counts() == before
                else:
                    checkpoint = self.state(request, owner)
                    assert checkpoint["report_id"] is not None
                    self.checkpoint_guards = self.inspect_checkpoint(request, owner)
                    with self.admin.connect() as c:
                        frozen = c.execute(
                            text(
                                "SELECT p.plan,j.execution_started_at,"
                                "j.execution_deadline "
                                "FROM gmi.automatic_research_plans p "
                                "JOIN gmi.product_jobs j "
                                "ON j.owner_user_id=p.owner_user_id "
                                "AND j.request_id=p.attempt_id "
                                "WHERE p.owner_user_id=:o AND p.attempt_id=:r"
                            ),
                            dict(o=self.owners[owner], r=request),
                        ).one()
                if fault == "saved_collection":
                    collected = self.collection_checkpoint(request, owner)
                self.stop(kill=kill)
                if self.cases in {"collection_auth", "original_auth"}:
                    with self.admin.begin() as c:
                        c.execute(
                            text(
                                "UPDATE gmi.application_sessions "
                                "SET revoked_at=clock_timestamp() "
                                "WHERE session_id=(SELECT session_id "
                                "FROM gmi.product_jobs "
                                "WHERE owner_user_id=:o AND request_id=:r)"
                            ),
                            dict(o=self.owners[owner], r=request),
                        )
                    self.headers[owner] = self.reauth_headers
            self.start()
            self.control(True)
            if self.cases in {"collection_auth", "original_auth"}:
                self.reauthenticate(request, owner)
            finished = self.complete(request, owner, before)
            settled = self.counts()
            replay = self.request(
                "POST", GENERATE, owner=owner, body=body, request=request
            )
            assert replay.status_code == 200 and replay.json()["data"] == finished
            assert self.counts() == settled
            if frozen is not None:
                with self.admin.connect() as c:
                    assert (
                        c.execute(
                            text(
                                "SELECT p.plan,j.execution_started_at,"
                                "j.execution_deadline "
                                "FROM gmi.automatic_research_plans p "
                                "JOIN gmi.product_jobs j "
                                "ON j.owner_user_id=p.owner_user_id "
                                "AND j.request_id=p.attempt_id "
                                "WHERE p.owner_user_id=:o AND p.attempt_id=:r"
                            ),
                            dict(o=self.owners[owner], r=request),
                        ).one()
                        == frozen
                    )
            if collected is not None:
                assert self.collection_checkpoint(request, owner) == collected
            self.stop()
            expected_stages += [
                "JointExtractionContent",
                "JointSynthesisContent",
                "DraftSynthesis",
                "DraftReview",
                "JointTranslationContent",
            ]
            observed_stages = self.observed_stages()
            assert observed_stages == expected_stages, observed_stages
            self.results.append(
                dict(
                    fault=fault,
                    killed=kill,
                    completed=True,
                    duplicate_dispatch=False,
                    cumulative_model_boundaries=len(observed_stages),
                    saved_plan_and_deadline_unchanged=frozen is not None,
                    saved_collection_and_receipts_unchanged=collected is not None,
                    fresh_authentication=self.cases
                    in {"collection_auth", "original_auth"},
                )
            )
            print(json.dumps(dict(case=fault, completed=True)), flush=True)
        return self.results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suffix", required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument(
        "--cases",
        choices=(
            "base",
            "terminal_readback",
            "cancelled_original",
            "checkpoints",
            "uncertain",
            "collection",
            "collection_auth",
            "original_auth",
            "extensions",
            "partial_extensions",
            "strategy_extension",
            "source_extension",
            "source_extension_auth",
            "translation_extension_auth",
            "strategy_extension_auth",
        ),
        default="base",
    )
    args = parser.parse_args()
    fixture = Fixture(args.suffix, args.fixture, args.cases)
    passed = False
    try:
        fixture.run()
        passed = True
    finally:
        fixture.stop()
        fixture.admin.dispose()
        fixture.operator.dispose()
        (args.fixture / "linux-lifecycle.json").write_text(
            json.dumps(
                dict(
                    passed=passed,
                    cases=fixture.results,
                    containers=fixture.receipts,
                    checkpoint_guards=fixture.checkpoint_guards,
                    application_cpus=1,
                    application_memory_bytes=2 * 1024**3,
                    driver="separate Linux container, one CPU/one GiB",
                    database="isolated PostgreSQL 18.6, outside application budget",
                    live_provider_calls=0,
                    production_operations=0,
                    load_acceptance=False,
                ),
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()

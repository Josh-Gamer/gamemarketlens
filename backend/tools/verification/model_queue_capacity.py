"""Local protected BFF capacity with real restricted PG and blocked synthetic IO."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import tracemalloc
from dataclasses import replace
from threading import Event, Lock
from unittest.mock import patch

import httpx
from sqlalchemy import insert, select, text

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import ISSUER, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.report_translation_execution_cases import Wire
from tools.verification.research_cost_runtime import closed_factories


def verify(
    resources,
    output,
    prepared,
    *,
    active_limit=2,
    read_batches=0,
    response_delay=0.0,
    trace_allocations=True,
):
    assert active_limit in (1, 2) and read_batches in (0, 4)
    assert response_delay in (0.0, 3.0)
    admin, runtime, url, roles, receiver, checker, owners = resources
    document, originals = prepared
    original = originals[2]
    report_id = json.loads(original)["report"]["report_id"]
    for owner in owners[1:]:
        with admin.begin() as c:
            row = dict(
                c.execute(
                    select(AutomaticReportRow.__table__).where(
                        AutomaticReportRow.owner_user_id == owners[0],
                        AutomaticReportRow.report_id == report_id,
                    )
                )
                .mappings()
                .one()
            )
            row["owner_user_id"] = owner
            c.execute(insert(AutomaticReportRow.__table__).values(**row))
            for artifact in c.execute(
                select(AutomaticReportArtifactRow.__table__).where(
                    AutomaticReportArtifactRow.owner_user_id == owners[0],
                    AutomaticReportArtifactRow.report_id == report_id,
                )
            ).mappings():
                copy = dict(artifact)
                copy["owner_user_id"] = owner
                c.execute(insert(AutomaticReportArtifactRow.__table__).values(**copy))

    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/")]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                {
                    "trial_id": str(document.trial_id),
                    "owner_user_id": str(owners[0]),
                }
            ),
        }
    )
    configuration = load_bff_application_configuration(values)
    assert configuration is not None
    gateway = gateway_for(resources, NEW, absent_first=False)
    tokens = []
    for index, owner in enumerate(owners):
        token = ApplicationSessionTokenCodec(configuration.session_keys).issue()
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                dict(o=owner),
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            issue(
                runtime,
                owner,
                identity,
                931 + index,
                V2,
                revalidate=gateway.ensure,
                digest=token.session_digest,
            )
        tokens.append(token)

    release = Event()
    lock = Lock()
    observations = []
    active = 0
    peak = 0

    class BlockedWire(Wire):
        def create(self, **request):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
                observations.append(request["metadata"]["gml_operation_id"])
            try:
                if not release.wait(timeout=25):
                    raise TimeoutError("Synthetic capacity release did not arrive.")
                assert request["text"]["format"]["name"] == "JointTranslationContent"
                if response_delay:
                    time.sleep(response_delay)
                result = self.response_content(request)
                result["id"] = "resp_" + request["metadata"][
                    "gml_operation_id"
                ].replace("-", "")
                result["metadata"] = request["metadata"]
                return result
            finally:
                with lock:
                    active -= 1

        def close(self):
            pass

    def deny(_request):
        raise AssertionError("No external provider IO is permitted.")

    factories = replace(
        closed_factories(),
        management_transport=lambda: httpx.MockTransport(deny),
        joint_transport=lambda _stream: httpx.MockTransport(deny),
        joint_synthetic=True,
        model_client=lambda _settings: BlockedWire(admin),
    )
    app = create_protected_app(
        values, factories=factories, controlled_account_activation=True
    )
    path = "/api/v1/reports/" + report_id
    measurements = {}

    def counts():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT (SELECT active_count FROM gmi.research_cost_control),"
                    "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting')"
                )
            ).one()

    async def run():
        async with diagnostic_lifespan(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app),
                base_url=ORIGIN,
            ) as client:
                headers = []
                for token in tokens:
                    item = {
                        "Origin": ORIGIN,
                        "Sec-Fetch-Site": "same-origin",
                        "Cookie": "__Host-gmi_session=" + token.wire_token,
                    }
                    response = await client.get("/api/v1/session", headers=item)
                    assert response.status_code == 200
                    assert response.json()["data"]["authenticated"]
                    item["X-GMI-CSRF"] = response.json()["data"]["csrf_token"]
                    headers.append(item)
                pending = [
                    asyncio.create_task(
                        client.post(path + "/translation", headers=item, json={})
                    )
                    for item in headers
                ]
                try:
                    deadline = time.monotonic() + 15
                    while (
                        counts() != (active_limit, 3 - active_limit)
                        or len(observations) != active_limit
                    ) and time.monotonic() < deadline:
                        assert not any(task.done() for task in pending), [
                            task.result().status_code for task in pending if task.done()
                        ]
                        await asyncio.sleep(0.05)
                    assert counts() == (active_limit, 3 - active_limit), counts()
                    assert len(observations) == peak == active_limit
                    with admin.begin() as c:
                        c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
                        for table in ("research_cost_control", "research_cost_owners"):
                            c.exec_driver_sql(
                                "SELECT 1 FROM gmi." + table + " FOR UPDATE NOWAIT"
                            )
                    started = time.perf_counter()
                    response = await client.get(path, headers=headers[2])
                    measurements["saved_read_ms"] = (
                        time.perf_counter() - started
                    ) * 1000
                    assert response.status_code == 200
                    assert response.headers["cache-control"] == "no-store"
                    read_times = []

                    async def measured_read(item):
                        before = time.perf_counter()
                        reply = await client.get(path, headers=item)
                        duration = (time.perf_counter() - before) * 1000
                        assert reply.status_code == 200
                        assert reply.headers["cache-control"] == "no-store"
                        read_times.append(duration)

                    for _ in range(read_batches):
                        await asyncio.gather(*(measured_read(item) for item in headers))
                    measurements["concurrent_saved_read_ms"] = read_times
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app), base_url=ORIGIN
                    ) as anonymous:
                        denied = await anonymous.get(
                            path,
                            headers={"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"},
                        )
                    assert denied.status_code == 401, denied.status_code
                    started = time.perf_counter()
                    if read_batches:
                        render_started = Event()
                        real_render = PdfEngine.render

                        def observed_render(*args, **kwargs):
                            render_started.set()
                            return real_render(*args, **kwargs)

                        with patch.object(PdfEngine, "render", observed_render):
                            pdf_task = asyncio.create_task(
                                client.post(path + "/pdf", headers=headers[2], json={})
                            )
                            try:
                                assert await asyncio.to_thread(render_started.wait, 5)
                                assert not pdf_task.done()
                                probe_started = time.perf_counter()
                                during = await client.get(path, headers=headers[0])
                                measurements["read_during_pdf_ms"] = (
                                    time.perf_counter() - probe_started
                                ) * 1000
                                assert during.status_code == 200
                                assert during.headers["cache-control"] == "no-store"
                                assert not pdf_task.done()
                                busy = await client.post(
                                    path + "/pdf", headers=headers[1], json={}
                                )
                                assert busy.status_code == 409, busy.status_code
                                assert b"pdf_busy" in busy.content.lower()
                                measurements["second_pdf_rejected_busy"] = True
                            finally:
                                pdf = await pdf_task
                    else:
                        pdf = await client.post(
                            path + "/pdf", headers=headers[2], json={}
                        )
                    measurements["pdf_during_saturation_ms"] = (
                        time.perf_counter() - started
                    ) * 1000
                    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
                    (output / "capacity-original.pdf").write_bytes(pdf.content)
                    measurements["pdf_bytes"] = len(pdf.content)
                    measurements["pdf_sha256"] = hashlib.sha256(pdf.content).hexdigest()
                    release.set()
                    replies = await asyncio.wait_for(
                        asyncio.gather(*pending), timeout=30
                    )
                    assert [reply.status_code for reply in replies] == [200, 200, 200]
                    assert len(observations) == len(set(observations)) == 3
                    assert peak == active_limit
                    assert counts() == (0, 0)
                    with admin.connect() as c:
                        completed = c.scalar(
                            text(
                                "SELECT count(*) FROM gmi.report_translation_attempts "
                                "WHERE report_id=:r AND progress='completed'"
                            ),
                            dict(r=report_id),
                        )
                    assert completed == 3
                    for item in headers:
                        reopened = await client.get(path + "/translation", headers=item)
                        assert reopened.status_code == 200
                    measurements["completed_translations"] = completed
                finally:
                    release.set()
                    await asyncio.gather(*pending, return_exceptions=True)

    if trace_allocations:
        tracemalloc.start()
    started, cpu = time.perf_counter(), time.process_time()
    try:
        asyncio.run(run())
        measurements["wall_seconds"] = time.perf_counter() - started
        measurements["cpu_seconds"] = time.process_time() - cpu
        measurements["python_traced_peak_bytes"] = (
            tracemalloc.get_traced_memory()[1] if trace_allocations else None
        )
    finally:
        if trace_allocations:
            tracemalloc.stop()
        release.set()
    measurements.update(
        scope="local Windows ASGI + restricted PostgreSQL + synthetic blocking model",
        users=3,
        maximum_model_overlap=peak,
        active_limit=active_limit,
        synthetic_response_delay_seconds=response_delay,
        real_provider_calls=0,
        production_sql=0,
        includes="application startup, sessions, queue, read, PDF and completion",
        excludes="hosted network, provider latency, native allocations and OS RSS",
        hosted_capacity="NOT_TESTED",
    )
    (output / "capacity-results.json").write_text(
        json.dumps(measurements, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(measurements), flush=True)

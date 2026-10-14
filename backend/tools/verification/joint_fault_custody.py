"""Joint failure custody after old-mode retirement, on fresh SC32 PostgreSQL only.

All source and model transports are fictional; no production access or live IO.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.daily_product_usage import ProductAttempt
from tools.verification.competition_pipeline_fixture import install
from tools.verification.daily_product_pipeline_setup import mock_source_sockets, prepare
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    attest_offline_cli_guards,
    build_offline_child_environment,
    installed_offline_cli_guards,
)
from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.private_research_failures import PrivateFixtures
from tools.verification.private_research_http import diagnostic_lifespan
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.r6_browser_database import database
from tools.verification.research_trial_http import PREPARE

BACKEND = Path(__file__).resolve().parents[2]
STREAMS = ("igdb", "steam_store", "itad")


class FaultSources(PrivateFixtures):
    def __init__(self):
        super().__init__()
        self.identity_only = False

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            # Identity was verified during preparation. Only collection changes.
            if request.url.host == "api.igdb.com" and b"summary" in request.content:
                if "igdb" in self.failures:
                    self.requests.append((stream, request.method, request.url.path))
                    return httpx.Response(self.failures["igdb"])
                if self.identity_only:
                    self.requests.append((stream, request.method, request.url.path))
                    return httpx.Response(
                        200,
                        json=[
                            dict(
                                id=1950,
                                name="Clockwork Orchard",
                                game_type={"type": "Main Game"},
                                external_games=self.itad.bound_payload()[0][
                                    "external_games"
                                ],
                                url="https://www.igdb.com/games/clockwork-orchard",
                            )
                        ],
                    )
            return await original.handle_async_request(request)

        return httpx.MockTransport(wire)


def verify(resources, output):
    install(resources, output)
    admin, _, *_, owners = resources
    source = FaultSources()
    app, headers, _, observations, clients, _ = prepare(
        resources,
        source_fixture=source,
        session_policy=V3,
        source_streams=STREAMS,
        capacity_wire=ProductWire,
    )

    def attempt(identity):
        with admin.connect() as connection:
            raw = connection.scalar(
                text(
                    "SELECT state FROM gmi.daily_product_attempts WHERE attempt_id=:a"
                ),
                dict(a=identity),
            )
        return ProductAttempt.model_validate_json(json.dumps(raw))

    def custody():
        with admin.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT spent_units,held_units,active_count,"
                    "(SELECT count(*) FROM gmi.automatic_reports),"
                    "(SELECT count(*) FROM gmi.model_queue WHERE state='waiting'),"
                    "(SELECT count(*) FROM gmi.source_turns WHERE state!='finished') "
                    "FROM gmi.research_cost_control"
                )
            ).one()
            products = connection.scalars(
                text("SELECT state FROM gmi.daily_product_attempts")
            ).all()
        records = [ProductAttempt.model_validate_json(json.dumps(p)) for p in products]
        return (
            *tuple(row),
            sum(p.successful_report for p in records),
            sum(p.dispatched for p in records),
        )

    async def run():
        results = []
        async with diagnostic_lifespan(app):
            for item in headers:
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app), base_url=ORIGIN
                ) as session_client:
                    session = await session_client.get("/api/v1/session", headers=item)
                    assert session.status_code == 200, session.text
                    item["X-GMI-CSRF"] = session.json()["data"]["csrf_token"]
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url=ORIGIN
            ) as client:
                prepared = await client.post(
                    PREPARE,
                    headers=headers[0],
                    json=dict(
                        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
                    ),
                )
                assert prepared.status_code == 200, prepared.text
                selection = prepared.json()["data"]["selection"]
                first_submission = asyncio.get_running_loop().time()
                for name, failures, identity_only, valid in (
                    (
                        "one_source_failure",
                        {"itad": 503},
                        False,
                        {"igdb", "steam_store"},
                    ),
                    (
                        "one_valid_source",
                        {"itad": 503, "steam_store": 503},
                        False,
                        {"igdb"},
                    ),
                    ("all_sources_failed", dict.fromkeys(STREAMS, 503), False, set()),
                    ("identity_only", {"itad": 503, "steam_store": 503}, True, set()),
                ):
                    if name == "identity_only":
                        # Respect the unchanged three-new-requests/minute guard.
                        elapsed = asyncio.get_running_loop().time() - first_submission
                        await asyncio.sleep(max(0, 61 - elapsed))
                    source.failures = failures
                    source.identity_only = identity_only
                    identity = uuid4()
                    owned = dict(headers[0], **{"Idempotency-Key": str(identity)})
                    before, before_calls = custody(), len(observations)
                    response = await client.post(
                        GENERATE,
                        headers=owned,
                        json=dict(selection=selection, report_language="en"),
                    )
                    assert response.status_code == 200, (name, response.text)
                    data = response.json()["data"]
                    current = attempt(identity)
                    assert current.closed_at is not None and current.held_units == 0
                    after = custody()
                    assert after[1:3] == (0, 0) and after[4:6] == (0, 0), after
                    if valid:
                        assert (
                            current.original is not None and current.successful_report
                        )
                        assert current.dispatched and current.spent_units > 0
                        report_id = current.original.report_id
                        artifact = await client.get(
                            "/api/v1/reports/" + report_id + "/artifacts/json",
                            headers=headers[0],
                        )
                        assert artifact.status_code == 200, artifact.text
                        saved = artifact.json()
                        assert {
                            r["stream"] for r in saved["report"]["source_records"]
                        } == valid
                        assert saved["coverage"] == (
                            "limited" if len(valid) == 1 else "partial"
                        )
                        sections = saved["report"]["sections"]
                        assert len(sections) == 14
                        assert any(
                            s["status"] == "insufficient_evidence" for s in sections
                        )
                        outcomes = {r["stream"]: r for r in saved["outcomes"]}
                        assert all(
                            outcomes[s]["reason"] == "upstream_unavailable"
                            for s in failures
                        )
                        assert after[3] == before[3] + 1
                        assert after[6:] == (before[6] + 1, before[7] + 1)
                        assert observations[before_calls:][:2] == [
                            "JointExtractionContent",
                            "JointSynthesisContent",
                        ]
                        assert all(
                            s.state in {"settled", "native_language"}
                            for s in current.stages
                        )
                        denied = await client.get(
                            "/api/v1/reports/" + report_id, headers=headers[1]
                        )
                        assert denied.status_code == 404
                    else:
                        assert data["status"] == "insufficient_evidence"
                        assert data["provider_call_count"] == 0
                        outcomes = {r["stream"]: r for r in data["outcomes"]}
                        assert all(
                            outcomes[s]["reason"] == "upstream_unavailable"
                            for s in failures
                        ), (name, {s: outcomes[s]["reason"] for s in STREAMS})
                        if identity_only:
                            assert outcomes["igdb"]["reason"] == "identity_only"
                        assert (
                            current.original is None and not current.successful_report
                        )
                        assert not current.dispatched and current.spent_units == 0
                        assert all(s.state == "cancelled" for s in current.stages)
                        assert len(observations) == before_calls
                        assert after == before, (name, before, after)
                    results.append(
                        dict(
                            case=name,
                            saved=current.original is not None,
                            full_success=current.successful_report,
                            dispatched=current.dispatched,
                            model_stages=observations[before_calls:],
                            spent_units=current.spent_units,
                            held_units=current.held_units,
                            accounting_and_occupation_verified=True,
                        )
                    )
        return results

    with mock_source_sockets(source):
        results = asyncio.run(run())
    assert all(client.closed for client in clients)
    result = dict(
        scope="fresh SC32 protected joint_trial + synthetic source/model wires",
        cases=results,
        real_provider_calls=0,
        production_sql=0,
    )
    (output / "joint-fault-custody.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if not args.child:
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.joint_fault_custody",
                "--container",
                args.container,
                "--output",
                str(args.output),
                "--child",
            ],
            cwd=BACKEND,
            env=build_offline_child_environment(BACKEND),
            timeout=240,
        )
        raise SystemExit(result.returncode)
    assert_canonical_offline_child_environment(os.environ, BACKEND)
    assert not args.output.exists()
    with (
        installed_offline_cli_guards(),
        database(args.container, owner_seeds=(931, 932, 933)) as resources,
    ):
        attest_offline_cli_guards()
        verify(resources, args.output)


if __name__ == "__main__":
    main()

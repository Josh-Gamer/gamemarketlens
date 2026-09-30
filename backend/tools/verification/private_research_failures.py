"""Synthetic source faults through actual private HTTP and PostgreSQL custody."""

from __future__ import annotations

import httpx
from sqlalchemy import text

from tools.verification.opencritic_pg_flow import GENERATE
from tools.verification.research_trial_http import PREPARE, SEARCH, TrialFixtures


class PrivateFixtures(TrialFixtures):
    def __init__(self):
        super().__init__()
        self.network_failure = False

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            if self.network_failure and stream == "itad":
                self.requests.append((stream, request.method, request.url.path))
                raise httpx.ReadError("synthetic provider network interruption")
            return await original.handle_async_request(request)

        return httpx.MockTransport(wire)


async def verify(admin, client, post, headers, fixture, selected, trial):
    def custody():
        with admin.connect() as c:
            counters = c.execute(
                text(
                    "SELECT provider,requests_occupied,bytes_occupied "
                    "FROM gmi.research_trial_sources "
                    "WHERE trial_id=:t ORDER BY provider"
                ),
                {"t": trial},
            ).all()
            assert not c.scalar(
                text(
                    "SELECT EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs "
                    "WHERE trial_id=:t AND (NOT closed OR failed))"
                ),
                {"t": trial},
            )
        return {row[0]: (row[1], row[2]) for row in counters}

    before = custody()
    # Ordinary preparation errors close the durable discovery operation normally.
    for mode, reason in (
        ("permission", "provider_permission"),
        ("network", "upstream_unavailable"),
    ):
        fixture.failures = {"itad": 401} if mode == "permission" else {}
        fixture.network_failure = mode == "network"
        prepared = await post(
            PREPARE,
            {"igdb_id": 1950, "selected_title": "Clockwork Orchard", "language": "en"},
        )
        assert prepared.status_code == 200, prepared.text
        data = prepared.json()["data"]
        assert {"stream": "itad", "reason": reason} in data["binding_exclusions"]
        custody()

    # Use the earlier verified binding so failure occurs during collection.
    fixture.network_failure = False
    fixture.failures = {"itad": 401}
    partial = await post(GENERATE, {"selection": selected[0]})
    assert partial.status_code == 200, partial.text
    data = partial.json()["data"]
    assert data["history_capture"]["status"] == "saved"
    report = data["result"]["json_export"]
    excluded = next(row for row in report["outcomes"] if row["stream"] == "itad")
    assert excluded["reason"] == "provider_permission"
    assert excluded["authorized_dispatch_count"] > 0
    assert all(row["stream"] != "itad" for row in report["report"]["source_records"])
    assert all(row["stream"] != "itad" for row in report["report"]["structured_facts"])
    target = data["history_capture"]["report_id"]
    for tail in ("/artifacts/json", "/artifacts/markdown"):
        own = await client.get("/api/v1/reports/" + target + tail, headers=headers[0])
        assert own.status_code == 200, own.text
        assert "provider_permission" in own.text
        other = await client.get("/api/v1/reports/" + target + tail, headers=headers[1])
        assert other.status_code == 404
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.private_research_exclusions e "
                    "JOIN gmi.joint_runs r USING(run_id) "
                    "JOIN gmi.research_trial_manifests m USING(manifest_id) "
                    "WHERE m.trial_id=:t AND e.stream='itad' "
                    "AND e.reason='provider_permission'"
                ),
                {"t": trial},
            )
            == 1
        )
    removed = await client.request(
        "DELETE", "/api/v1/reports/" + target, headers=headers[0], json={}
    )
    assert removed.status_code == 200
    fixture.failures = {}
    for index in (0, 1):
        found = await post(
            SEARCH, {"game_name": "Clockwork Orchard", "language": "en"}, index
        )
        assert found.status_code == 200, found.text
    after = custody()
    assert all(
        after[p][0] >= before[p][0] and after[p][1] >= before[p][1] for p in before
    )
    assert after["itad"][0] > before["itad"][0]
    print(
        "Private faults: partial save/export, both owners continue, "
        "charged permits retained PASS",
        flush=True,
    )

"""Private images exercise actual owner routes and finite durable custody offline."""

from __future__ import annotations

import hashlib
import io

from pypdf import PdfReader
from sqlalchemy import text

from tools.verification.saved_visual_pg import receipt


async def verify(
    admin,
    runtime,
    client,
    post,
    headers,
    saved,
    scenario,
    trial,
    *,
    report_indices=(1, 0),
):
    path = "/api/v1/reports/"
    originals = {}
    for index in (0, 1):
        report = saved[index][report_indices[index]]
        originals[report] = (
            await client.get(path + report + "/artifacts/json", headers=headers[index])
        ).content
        before = tuple(scenario.calls)
        foreign = await post(path + report + "/presentation", {}, 1 - index)
        assert foreign.status_code == 404 and before == tuple(scenario.calls)
        first = await post(path + report + "/presentation", {}, index)
        assert first.status_code == 200, (first.status_code, first.text[:300])
        proof = receipt(first)
        assert len(proof["images"]) == 3 and not proof["cache_reused"]
        assert first.headers["cache-control"] == "no-store"
        assert proof["delivered_sha256"] == hashlib.sha256(first.content).hexdigest()
        before = tuple(scenario.calls)
        # Every private lease builds a fresh delivery object; reuse is durable.
        cached = await post(path + report + "/presentation", {}, index)
        assert cached.status_code == 200 and receipt(cached)["cache_reused"]
        assert not receipt(cached)["requests"] and before == tuple(scenario.calls)

    report = saved[0][report_indices[0]]
    pdf = await post(path + report + "/pdf", {})
    assert pdf.status_code == 200, (pdf.status_code, pdf.text[:200])
    assert len(receipt(pdf)["images"]) == 3
    assert len(PdfReader(io.BytesIO(pdf.content)).pages[0].images) > 0
    assert scenario.calls.count("token") == 3
    assert scenario.calls.count("revoke") == 3

    with admin.connect() as c:
        grants = (
            c.execute(
                text(
                    "SELECT admission_id,owner_user_id,report_id,configuration,claims "
                    "FROM gmi.saved_report_visual_admissions "
                    "WHERE configuration->>'use_basis'='private-research-visual-v1' "
                    "ORDER BY report_id"
                )
            )
            .mappings()
            .all()
        )
    assert len(grants) == 2
    own = next(g for g in grants if g["report_id"] == report)
    before = tuple(scenario.calls)
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text("SELECT gmi.configure_private_research('revoke',:t,:u)"),
                {"t": trial, "u": own["owner_user_id"]},
            )["outcome"]
            == "revoked"
        )
    unavailable = await post(path + report + "/presentation", {})
    assert unavailable.status_code == 404 and before == tuple(scenario.calls)
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text("SELECT gmi.configure_private_research('grant',:t,:u)"),
                {"t": trial, "u": own["owner_user_id"]},
            )["outcome"]
            == "authorized"
        )
    reused = await post(path + report + "/presentation", {})
    assert reused.status_code == 200 and receipt(reused)["cache_reused"]
    assert before == tuple(scenario.calls)

    # Close one exact grant. No request can reopen it or acquire replacements.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.saved_report_visual_admissions SET closed=true "
                "WHERE admission_id=:a"
            ),
            {"a": own["admission_id"]},
        )
    denied = await post(path + report + "/presentation", {})
    assert denied.status_code == 404 and before == tuple(scenario.calls)
    with runtime.authenticated_engine.begin() as c:
        removed = c.scalar(text("SELECT gmi.expire_private_report_visuals()"))
        assert removed == 1
    with admin.connect() as c:
        rows = (
            c.execute(
                text(
                    "SELECT admission_id,claims,web_cache,pdf_cache "
                    "FROM gmi.saved_report_visual_admissions"
                )
            )
            .mappings()
            .all()
        )
    assert len(rows) == 2
    closed = next(g for g in rows if g["admission_id"] == own["admission_id"])
    assert closed["claims"] == own["claims"]
    assert closed["web_cache"] is None and closed["pdf_cache"] is None
    assert next(g for g in rows if g["admission_id"] != own["admission_id"])[
        "web_cache"
    ]
    for index in (0, 1):
        report = saved[index][report_indices[index]]
        original = await client.get(
            path + report + "/artifacts/json", headers=headers[index]
        )
        assert original.status_code == 200 and original.content == originals[report]
    print(
        "Private images: A/B Web, PDF, foreign denial, durable reuse, membership "
        "revocation, no reopening and exact expired-byte cleanup PASS",
        flush=True,
    )

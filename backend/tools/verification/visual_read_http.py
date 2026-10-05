"""Restricted HTTP regression for owner-lock-free existing visual reads."""

from __future__ import annotations

from sqlalchemy import text

from tools.verification.private_research_visuals import verify as existing_visuals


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
    report_indices,
    upgrade_after_cache=None,
):
    await existing_visuals(
        admin,
        runtime,
        client,
        post,
        headers,
        saved,
        scenario,
        trial,
        report_indices=report_indices,
    )
    if upgrade_after_cache is not None:
        upgrade_after_cache()
    report = saved[1][report_indices[1]]
    path = "/api/v1/reports/" + report + "/presentation"
    with admin.connect() as c:
        owner = c.scalar(
            text(
                "SELECT owner_user_id FROM gmi.saved_report_visual_admissions "
                "WHERE report_id=:r"
            ),
            {"r": report},
        )

    def snapshot():
        with admin.connect() as c:
            return c.execute(
                text(
                    "SELECT admission_id,configuration,claims,closed,"
                    "md5(web_cache),md5(pdf_cache) "
                    "FROM gmi.saved_report_visual_admissions "
                    "ORDER BY admission_id"
                )
            ).all()

    before = snapshot()
    calls = tuple(scenario.calls)
    with admin.begin() as blocker:
        blocker.execute(
            text(
                "SELECT 1 FROM gmi.private_research_members "
                "WHERE trial_id=:t AND owner_user_id=:o FOR UPDATE"
            ),
            {"t": trial, "o": owner},
        )
        response = await post(path, {}, 1)
        assert response.status_code == 200, response.status_code
        assert (await post(path, {}, 0)).status_code == 404
    assert snapshot() == before and tuple(scenario.calls) == calls
    with runtime.operator_engine.begin() as c:
        result = c.scalar(
            text("SELECT gmi.configure_private_research('revoke',:t,:o)"),
            {"t": trial, "o": owner},
        )
        assert result["outcome"] == "revoked"
    assert (await post(path, {}, 1)).status_code == 404
    assert snapshot() == before and tuple(scenario.calls) == calls
    print(
        "Existing cached image under held owner membership lock: 200; "
        "foreign/revoked: 404; unchanged grants, claims and cache bytes PASS",
        flush=True,
    )

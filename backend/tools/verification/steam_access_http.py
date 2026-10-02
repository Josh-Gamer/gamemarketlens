"""Pre-report Steam choices over the actual private BFF and isolated task PG."""

from __future__ import annotations

from sqlalchemy import text

from tools.verification.opencritic_pg_flow import GENERATE, RUN, ledger


async def root_choice(admin, client, post, headers, fixture, model, selection, owner):
    history = await client.get("/api/v1/reports", headers=headers[0])
    before = len(fixture.requests), len(model.requests), ledger(admin)
    prompted = await post(GENERATE, dict(selection=selection))
    assert prompted.status_code == 200, prompted.text
    assert prompted.json()["data"] == dict(
        operation="research_report_joint_game_evidence_run",
        status="steam_access_required",
        selection=selection,
        steam_app_id=123456,
        reason="age_gate",
        provider_call_count=0,
        report_generated=False,
    )
    assert len(model.requests) == before[1]
    assert ledger(admin)[1:3] == (0, 0)
    assert ledger(admin)[0] == before[2][0]
    current = await client.get("/api/v1/reports", headers=headers[0])
    assert current.json()["data"] == history.json()["data"]
    calls = fixture.requests[before[0] :]
    assert sum(s == "steam_store" for s, _, _ in calls) == 1
    assert {s for s, _, _ in calls} <= {"steam_store", "wikidata"}
    proceed = dict(selection=selection, steam_access_decision="continue_without_store")
    settled = len(fixture.requests), len(model.requests), ledger(admin)
    anonymous = await client.post(
        GENERATE,
        json=proceed,
        headers={k: v for k, v in headers[0].items() if k != "Cookie"},
    )
    assert anonymous.status_code == 401
    foreign = await post(GENERATE, proceed, 1)
    assert foreign.status_code != 200
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled

    # Synthetic owner-only revocation between the choice and the fresh attempt.
    # No production membership or retained provider data is touched.
    with admin.begin() as c:
        assert (
            c.execute(
                text(
                    "UPDATE gmi.private_research_members SET enabled=false "
                    "WHERE owner_user_id=:u AND enabled"
                ),
                dict(u=owner),
            ).rowcount
            == 1
        )
    try:
        denied = await post(GENERATE, proceed)
        assert denied.status_code != 200
        assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled
    finally:
        with admin.begin() as c:
            assert (
                c.execute(
                    text(
                        "UPDATE gmi.private_research_members SET enabled=true "
                        "WHERE owner_user_id=:u AND NOT enabled"
                    ),
                    dict(u=owner),
                ).rowcount
                == 1
            )
    generated = await post(GENERATE, proceed)
    assert generated.status_code == 200, generated.text
    assert generated.json()["data"]["history_capture"]["status"] == "saved"
    outcomes = generated.json()["data"]["result"]["json_export"]["outcomes"]
    assert outcomes[2]["reason"] == "age_gate"
    assert outcomes[3]["disposition"] == "acquired"
    assert len(model.requests) == before[1] + 2
    assert ledger(admin)[1:3] == (0, 0)
    print(
        "Age choice: zero model/save/held task; fresh auth/member checks; "
        "explicit partial report and independent Reviews PASS",
        flush=True,
    )
    return generated


async def child_choice(admin, client, post, headers, fixture, model, parent_id):
    path = "/api/v1/reports/" + parent_id
    original = (await client.get(path, headers=headers[0])).json()["data"]
    listing = (await client.get("/api/v1/reports", headers=headers[0])).json()["data"]
    first = await post(path + "/regeneration-intents", {})
    assert first.status_code == 200, first.text
    first_id = first.json()["data"]["regeneration_intent_id"]
    before = len(model.requests)
    prompted = await post(RUN, dict(regeneration_intent_id=first_id))
    assert prompted.status_code == 200, prompted.text
    assert prompted.json()["data"]["status"] == "steam_access_required"
    assert len(model.requests) == before and ledger(admin)[1:3] == (0, 0)
    assert (await client.get("/api/v1/reports", headers=headers[0])).json()[
        "data"
    ] == listing
    settled = len(fixture.requests), len(model.requests), ledger(admin)
    consumed = await post(
        RUN,
        dict(
            regeneration_intent_id=first_id,
            steam_access_decision="continue_without_store",
        ),
    )
    assert consumed.status_code == 409
    foreign = await post(path + "/regeneration-intents", {}, 1)
    assert foreign.status_code == 409
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled
    second = await post(path + "/regeneration-intents", {})
    assert second.status_code == 200, second.text
    second_id = second.json()["data"]["regeneration_intent_id"]
    assert first_id != second_id
    generated = await post(
        RUN,
        dict(
            regeneration_intent_id=second_id,
            steam_access_decision="continue_without_store",
        ),
    )
    assert generated.status_code == 200, generated.text
    child_id = generated.json()["data"]["history_capture"]["report_id"]
    child = (
        await client.get("/api/v1/reports/" + child_id, headers=headers[0])
    ).json()["data"]
    assert child["summary"]["parent_report_id"] == parent_id
    assert child["summary"]["generation_number"] == 1
    assert child["json_export"]["descriptor"] == original["json_export"]["descriptor"]
    assert child_id != parent_id and len(model.requests) == before + 2
    assert (await client.get(path, headers=headers[0])).json()["data"] == original
    assert ledger(admin)[1:3] == (0, 0)
    # Release only this verifier-created child through the normal owned API.
    # The existing migration-preservation report and both roots are retained.
    retired = await client.request(
        "DELETE", "/api/v1/reports/" + child_id, headers=headers[0], json={}
    )
    assert retired.status_code == 200, retired.text
    assert retired.json()["data"] == dict(
        outcome="completed", operation="delete", report_id=child_id
    )
    assert (await client.get("/api/v1/reports", headers=headers[0])).json()[
        "data"
    ] == listing
    assert (await client.get(path, headers=headers[0])).json()["data"] == original
    print(
        "Child age decision: consumed intent, fresh explicit continuation, "
        "cross-owner refusal and unchanged original PASS",
        flush=True,
    )

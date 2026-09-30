"""Private dynamic child runtimes preserve owner-bound C17 pairings."""

from tools.verification.opencritic_pg_flow import GENERATE, ledger


async def verify(admin, client, post, headers, fixture, model, selected):
    before = (len(fixture.requests), len(model.requests), ledger(admin))
    base = dict(fixture.store.selected_store(), **selected[1])
    begin = {
        "selection": selected[1],
        "steam_supplement": {"handoff": dict(base, handoff_stage="begin")},
    }
    result = await post(GENERATE, begin, 1)
    assert result.status_code == 200, result.text
    pair = result.json()["data"]
    assert pair["operation"] == "joint_steam_supplement_pairing"
    tokens = {key: pair[key] for key in ("pairing_id", "pairing_token", "bridge_nonce")}
    cancel = dict(
        base, **tokens, handoff_stage="cancel", cancel_reason="user_cancelled"
    )
    foreign = await post(
        GENERATE,
        {
            "selection": selected[0],
            "steam_supplement": {
                "handoff": dict(cancel, **selected[0]),
            },
        },
    )
    assert foreign.status_code == 409, foreign.text
    cancelled = await post(
        GENERATE,
        {"selection": selected[1], "steam_supplement": {"handoff": cancel}},
        1,
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["data"]["operation"] == "joint_steam_supplement_cancelled"
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == before

    paired = await post(GENERATE, begin, 1)
    assert paired.status_code == 200, paired.text
    pair = paired.json()["data"]
    submitted = {
        "selection": selected[1],
        "steam_supplement": {
            "handoff": dict(fixture.store.submission(pair), **selected[1]),
        },
    }
    fixture.failures["steam_store"] = 503
    response = await post(GENERATE, submitted, 1)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["history_capture"]["status"] == "saved"
    report = data["history_capture"]["report_id"]
    exported = data["result"]["json_export"]
    store = next(o for o in exported["outcomes"] if o["stream"] == "steam_store")
    assert store["disposition"] == "acquired" and store["attempt_count"] == 0
    assert not any(row[0] == "steam_store" for row in fixture.requests[before[0] :])
    assert len(model.requests) == before[1] + 2
    assert pair["pairing_token"] not in response.text
    settled = (len(fixture.requests), len(model.requests), ledger(admin))
    replay = await post(GENERATE, submitted, 1)
    assert replay.status_code == 409, replay.text
    assert (len(fixture.requests), len(model.requests), ledger(admin)) == settled
    deleted = await client.request(
        "DELETE", "/api/v1/reports/" + report, headers=headers[1], json={}
    )
    assert deleted.status_code == 200, deleted.text
    fixture.failures.pop("steam_store")
    print(
        "Private C17: dynamic begin/cancel/submit, owner isolation, "
        "zero server Store GET and consumed replay denial PASS",
        flush=True,
    )

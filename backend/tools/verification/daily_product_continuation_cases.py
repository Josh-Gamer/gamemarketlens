"""Native child generation inherits required stages and preserves its parent."""

from __future__ import annotations

import hashlib
from uuid import uuid4

from game_market_intel.research_reports.joint_report import JointReportExport

STAGES = [
    "JointExtractionContent",
    "JointSynthesisContent",
    "StrategySynthesisContent",
    "StrategyReviewContent",
    "JointTranslationContent",
]


async def verify_continuation(
    client, headers, report_id, state, counters, observations, fixtures, faults
):
    parent_path = "/api/v1/reports/" + report_id
    original = await client.get(parent_path + "/artifacts/json", headers=headers[0])
    assert original.status_code == 200, original.text
    original_bytes = original.content
    before = counters(), len(observations), len(fixtures.requests)
    intent = await client.post(
        parent_path + "/regeneration-intents", headers=headers[0], json={}
    )
    assert intent.status_code == 200, intent.text
    assert before == (counters(), len(observations), len(fixtures.requests))
    body = {"regeneration_intent_id": intent.json()["data"]["regeneration_intent_id"]}
    request_id = uuid4()
    owned = dict(headers[0], **{"Idempotency-Key": str(request_id)})
    faults[0] = ""
    endpoint = "/api/v1/research-reports/regeneration-intents/run"
    result = await client.post(endpoint, headers=owned, json=body)
    assert result.status_code == 200, result.text
    assert observations[before[1] :] == STAGES, observations[before[1] :]
    attempt = state(request_id)
    assert attempt.successful_report and attempt.result is not None
    assert attempt.original is not None
    child_id = attempt.original.report_id
    assert child_id != report_id
    path = "/api/v1/reports/" + child_id
    reopened = await client.get(path, headers=headers[0])
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["data"]["summary"]["parent_report_id"] == report_id
    assert reopened.json()["data"]["summary"]["generation_number"] == 1
    exported = await client.get(path + "/artifacts/json", headers=headers[0])
    assert exported.status_code == 200, exported.text
    child = JointReportExport.model_validate_json(exported.content)
    assert child.descriptor.report_language == "zh-CN"
    for suffix in ("/strategy", "/translation?language=zh-CN"):
        saved = await client.get(path + suffix, headers=headers[0])
        assert saved.status_code == 200, saved.text
        assert saved.json()["data"]["state"] == "completed"
    before_replay = counters(), len(observations), len(fixtures.requests)
    replay = await client.post(endpoint, headers=owned, json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["data"]["state"] == "completed"
    assert replay.json()["data"]["report_id"] == child_id
    denied = await client.get(
        "/api/v1/research-products/" + str(request_id), headers=headers[1]
    )
    assert denied.status_code == 404
    retained = await client.get(parent_path + "/artifacts/json", headers=headers[0])
    assert retained.content == original_bytes
    assert before_replay == (counters(), len(observations), len(fixtures.requests))
    assert counters()[1:3] == (0, 0) and counters()[4] == 0
    return {
        "request_id": str(request_id),
        "parent_report": report_id,
        "parent_sha256": hashlib.sha256(original_bytes).hexdigest(),
        "saved_child": child_id,
        "actual_synthetic_stages": STAGES,
        "saved_reopen": True,
        "inherited_language": "zh-CN",
        "parent_unchanged": True,
        "consumed_intent_replay_no_dispatch": True,
        "cross_owner_denied": True,
    }

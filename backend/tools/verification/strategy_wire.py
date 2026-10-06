"""Original fictional responses through the accounted structured Responses wire."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from game_market_intel.research_reports.strategy_contract import (
    StrategyReviewContent,
    StrategySynthesisContent,
)


def word(en: str, cn: str, tw: str) -> dict[str, str]:
    return dict(en=en, zh_cn=cn, zh_tw=tw)


def content(
    payload: dict[str, Any], review: bool
) -> StrategySynthesisContent | StrategyReviewContent:
    if review:
        return StrategyReviewContent.model_validate_json(
            json.dumps(
                {
                    "decisions": [
                        {
                            "finding_id": row["finding_id"],
                            "status": "reject"
                            if row["finding_id"] == "unsupported"
                            else "limited",
                            "reason": word(
                                "Product descriptions support a hypothesis, "
                                "not proven demand.",
                                "产品描述支持假设，但不能证明需求。",
                                "產品描述支持假設，但不能證明需求。",
                            ),
                            "checked_evidence_ids": [
                                *row["supports"],
                                *row["counterevidence"],
                            ],
                        }
                        for row in payload["draft"]["findings"]
                    ],
                    "limitations": word(
                        "Only selected synthetic product descriptions were reviewed.",
                        "仅审查了所选合成产品描述。",
                        "僅審查了所選合成產品描述。",
                    ),
                }
            )
        )
    evidence = payload["evidence"]
    ids = [
        next(
            row["evidence_id"]
            for row in evidence
            if row["subject_id"] == "subject-" + str(index)
            and "sessions" in row["statement"]
        )
        for index in range(3)
    ]
    base = dict(
        finding_id="positioning",
        section="product_positioning",
        kind="analysis_judgement",
        text=word(
            "Short cooperative sessions offer a positioning hypothesis.",
            "短时合作体验提供了一项定位假设。",
            "短時合作體驗提供了一項定位假設。",
        ),
        rationale=word(
            "Orchard Relay contrasts with longer factory sessions "
            "and competitive play.",
            "Orchard Relay 与较长的工厂玩法及竞争玩法形成对照。",
            "Orchard Relay 與較長的工廠玩法及競爭玩法形成對照。",
        ),
        subject_ids=["subject-0", "subject-1", "subject-2"],
        supports=ids[:2],
        counterevidence=ids[2:],
        confidence="limited",
        limitations=word(
            "The selected descriptions do not measure willingness to pay.",
            "所选描述不能衡量付费意愿。",
            "所選描述不能衡量付費意願。",
        ),
        condition=None,
        validation_metric=None,
        stop_condition=None,
        priority=None,
    )
    action = {
        **base,
        "finding_id": "validate-positioning",
        "section": "opportunities_and_risks",
        "kind": "recommendation",
        "text": word(
            "Test the short cooperative proposition "
            "before committing release resources.",
            "投入发行资源前，先验证短时合作这一主张。",
            "投入發行資源前，先驗證短時合作這一主張。",
        ),
        "condition": word(
            "If a representative prototype and recruitment resources are available.",
            "如果具备代表性原型与招募资源。",
            "如果具備代表性原型與招募資源。",
        ),
        "validation_metric": word(
            "Observe voluntary return sessions and interview reasons "
            "for choosing the game.",
            "观察自愿回访体验，并访谈选择该游戏的原因。",
            "觀察自願回訪體驗，並訪談選擇該遊戲的原因。",
        ),
        "stop_condition": word(
            "Stop this positioning claim if participants cannot distinguish its value.",
            "如果参与者无法辨别其价值，则停止使用这一定位主张。",
            "如果參與者無法辨別其價值，則停止使用這一定位主張。",
        ),
        "priority": "high",
    }
    rejected = {
        **base,
        "finding_id": "unsupported",
        "text": word(
            "The game will dominate its market.",
            "该游戏将主导市场。",
            "該遊戲將主導市場。",
        ),
    }
    return StrategySynthesisContent.model_validate_json(
        json.dumps(
            {
                "findings": [base, action, rejected],
                "executive_finding_ids": [
                    "positioning",
                    "validate-positioning",
                    "unsupported",
                ],
            }
        )
    )


class Wire:
    def __init__(self, admin: Any = None, fault: str = "") -> None:
        self.admin, self.fault = admin, fault
        self.requests: list[dict[str, Any]] = []
        self.closed = 0

    @property
    def responses(self) -> Wire:
        return self

    def close(self) -> None:
        self.closed += 1

    def parse(self, **_request: Any) -> None:
        raise AssertionError("Strategic calls must use the accounted wire.")

    def create(self, **request: Any) -> dict[str, Any]:
        self.requests.append(request)
        name = request["text"]["format"]["name"]
        assert name in {"StrategySynthesisContent", "StrategyReviewContent"}
        assert request["store"] is True and request["max_output_tokens"] == 512
        assert request["tools"] == [] and request["tool_choice"] == "none"
        if self.admin is not None:
            with self.admin.begin() as c:
                c.exec_driver_sql("SET LOCAL lock_timeout='1s'")
                c.exec_driver_sql(
                    "SELECT 1 FROM gmi.research_cost_control FOR UPDATE NOWAIT"
                )
                c.exec_driver_sql(
                    "SELECT 1 FROM gmi.research_cost_owners FOR UPDATE NOWAIT"
                )
                assert (
                    c.scalar(
                        text(
                            "SELECT count(*) FROM gmi.strategy_attempts WHERE "
                            "synthesis_state='dispatched' OR review_state='dispatched'"
                        )
                    )
                    == 1
                )
        if self.fault == "transport":
            raise TimeoutError("Original synthetic timeout.")
        parsed = content(json.loads(request["input"]), name == "StrategyReviewContent")
        output = parsed.model_dump_json()
        if self.fault == "invalid":
            output = "{}"
        return {
            "id": "resp_strategy_synthetic",
            "object": "response",
            "created_at": 0,
            "model": request["model"],
            "status": "completed",
            "service_tier": "default",
            "parallel_tool_calls": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                {
                    "id": "msg_strategy_synthetic",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": output,
                            "annotations": [],
                        }
                    ],
                }
            ],
            "usage": {
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            },
        }

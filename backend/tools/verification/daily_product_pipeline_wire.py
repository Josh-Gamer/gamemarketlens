"""Five-stage synthetic wire: real request construction, zero provider traffic."""

from __future__ import annotations

import json

import httpx

from tools.verification.joint_fixtures import JointSdkMock
from tools.verification.report_translation_execution_cases import Wire as LanguageWire
from tools.verification.semantic_product_wire import semantic_content
from tools.verification.strategy_wire import content as review_content
from tools.verification.strategy_wire import word


class ProductWire(JointSdkMock):
    """Only the transport seam is synthetic; all five callers and ledgers are real."""

    def __init__(self, admin, observations, *, fault=""):
        self.admin = admin
        self.requests = []
        self.background = True
        self.closed = False
        self.observations = observations
        self.fault = fault

    def close(self):
        self.closed = True

    def _assert_database_available(self):
        with self.admin.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='1s'")
            connection.exec_driver_sql("SET LOCAL statement_timeout='2s'")
            # Respect the same order as concurrent expiry/fee transactions.
            # A caller holding these locks across model IO still times out;
            # a brief unrelated transaction is not evidence of that defect.
            connection.exec_driver_sql("SELECT gmi.password_policy_lock()")
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
            for table in (
                "research_cost_control",
                "users",
                "research_cost_owners",
                "daily_product_control",
                "daily_product_attempts",
            ):
                connection.exec_driver_sql("SELECT 1 FROM gmi." + table + " FOR UPDATE")

    def create(self, **request):
        name = request["text"]["format"]["name"]
        self.observations.append(name)
        assert request["store"] and request["background"]
        assert request["tools"] == [] and request["tool_choice"] == "none"
        self._assert_database_available()
        if self.fault == "unknown:" + name:
            raise httpx.ReadTimeout("Synthetic lost model response.")
        if name in {"JointExtractionContent", "JointSynthesisContent"}:
            response = self.wire(
                httpx.Request(
                    "POST",
                    "https://api.openai.com/v1/responses",
                    json={k: v for k, v in request.items() if k != "extra_headers"},
                )
            ).json()
        else:
            self.requests.append(request)
            payload = json.loads(request["input"])
            if name == "JointTranslationContent":
                response = LanguageWire.response_content(self, request)
            else:
                assert request["model"] == "gpt-6-luna"
                assert request["max_output_tokens"] == (
                    8192 if name in {"StrategyReviewContent", "DraftReview"} else 16384
                )
                if name in {"DraftSynthesis", "DraftReview"}:
                    parsed = semantic_content(name, payload, self.fault)
                elif name == "StrategyReviewContent":
                    parsed = review_content(payload, True).model_dump(mode="json")
                else:
                    assert name == "StrategySynthesisContent"
                    evidence = payload["evidence"][0]
                    finding = dict(
                        finding_id="bounded-context",
                        section="product_positioning",
                        kind="analysis_judgement",
                        text=word(
                            "The selected metadata provides limited product context.",
                            "所选元数据仅提供有限产品背景。",
                            "所選中繼資料僅提供有限產品背景。",
                        ),
                        rationale=word(
                            "This is one dated source observation, "
                            "not measured demand.",
                            "这是一条有日期的来源观察，不能证明需求。",
                            "這是一條有日期的來源觀察，不能證明需求。",
                        ),
                        subject_ids=[evidence["subject_id"]],
                        supports=[evidence["evidence_id"]],
                        counterevidence=[],
                        confidence="limited",
                        limitations=word(
                            "Original synthetic fixture; no market inference.",
                            "原创合成样本；不推断市场表现。",
                            "原創合成樣本；不推斷市場表現。",
                        ),
                        condition=None,
                        validation_metric=None,
                        stop_condition=None,
                        priority=None,
                    )
                    parsed = {
                        "findings": [finding],
                        "executive_finding_ids": ["bounded-context"],
                    }
                if self.fault == name:
                    parsed = {}
                # Reuse only the documented response envelope, not a language call.
                response = LanguageWire(self.admin).response_content(
                    {**request, "input": '{"translation_units":[]}'}
                )
                response["output"][0]["content"][0]["text"] = json.dumps(parsed)
        operation = request["metadata"]["gml_operation_id"].replace("-", "")
        response["id"] = "resp_" + operation + "_" + name
        response["metadata"] = request["metadata"]
        return response

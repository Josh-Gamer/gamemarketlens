"""Only the bound account may use a fixed study case with current session and CSRF."""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from game_market_intel.api import bff_quality_study
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.services.experiment_deployment import EnrollmentMismatch

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import (
        SAME_ORIGIN,
        ReportMemory,
        report_client,
        secure,
        signed_in,
    )
    from tests.integration.test_bff_report_history_api import key as key


def test_three_comment_submission_requires_its_own_route_owner_hash_and_csrf(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    from game_market_intel.research_reports.model_recovery import canonical_sha256
    from game_market_intel.research_reports.quality_pair import (
        valley_quote_readings,
        valley_quote_review_manifest,
    )
    from game_market_intel.services import valley_quote_study
    from game_market_intel.services.paired_followup_study import PairedFollowupStudy

    original_endpoint = "/api/v1/quality-study"
    endpoint = original_endpoint + "/valley-quotes"
    paired = Mock(spec=PairedFollowupStudy)
    preview = Mock(return_value={"ordinal": 0, "state": "preview"})
    monkeypatch.setattr(valley_quote_study, "run_quotes", preview)
    passages = {
        key: {lang: "one saved wording " * 12 for lang in ("en", "zh-CN", "zh-TW")}
        for key, _ in valley_quote_review_manifest.CLAIMS
    }
    monkeypatch.setattr(
        valley_quote_readings, "READER_MATERIAL_SHA256", canonical_sha256(passages)
    )

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(), Mock(), paired_followup=paired, valley_quotes=True
                ),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            body = {"ordinal": "0", "experiment": "valley_quotes", "passages": passages}
            assert (
                await client.post(endpoint, json=body, headers=headers)
            ).status_code == 403
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            assert (
                await client.post(endpoint, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            assert (
                await client.post(original_endpoint, json=body, headers=headers)
            ).status_code == 413
            wrong = {**body, "ordinal": "100", "experiment": "followup"}
            assert (
                await client.post(endpoint, json=wrong, headers=headers)
            ).status_code == 400
            preview.assert_not_called()
            response = await client.post(endpoint, json=body, headers=headers)
            assert response.status_code == 200
            secure(response)
            assert response.json()["data"] == preview.return_value
            assert preview.call_args.args[:5] == (paired, owner, 0, None, passages)
            paired.run.assert_not_called()

    asyncio.run(run())


def test_reader_accepts_only_the_opted_in_redelivery_flag(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Single-file redelivery preserves the original protected session path."""
    from starlette.responses import Response

    from game_market_intel.research_reports.quality_pair.valley_review_manifest import (
        REDELIVERY_EDITION,
    )
    from game_market_intel.services.paired_followup_study import PairedFollowupStudy

    endpoint = "/api/v1/quality-study"
    service = Mock(spec=PairedFollowupStudy)
    deliver = Mock(return_value=Response(status_code=200))
    direct = Mock(
        return_value=Response(b"%PDF-synthetic", media_type="application/pdf")
    )
    monkeypatch.setattr(bff_quality_study, "deliver_single_pdf", direct)
    monkeypatch.setattr(bff_quality_study, "study_reading", deliver)
    request_id = "925b2470-efb2-4314-bddd-94485bc3e920"

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(),
                    Mock(),
                    paired_followup=service,
                    valley_review=True,
                    valley_redelivery=True,
                    valley_pdf_delivery=True,
                ),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            web = {
                "arm": "baseline",
                "language": "zh-CN",
                "view": "reading",
                "redelivery": True,
            }
            pdf = {**web, "view": "pdf", "edition_sha256": REDELIVERY_EDITION}
            valid = [
                await client.post(endpoint, json=body, headers=headers)
                for body in (web, pdf)
            ]
            invalid_bodies = (
                *({**web, "redelivery": value} for value in (False, None, 1, "true")),
                {**web, "language": True},
                {**web, "language": "x" * 129},
                {**web, "unknown": True},
                {**web, "arm": "candidate"},
                {**pdf, "edition_sha256": "0" * 64},
                {"ordinal": "1", "redelivery": True},
            )
            invalid = [
                await client.post(endpoint, json=body, headers=headers)
                for body in invalid_bodies
            ]
            single = {
                "view": "redelivery_pdf_only",
                "arm": "baseline",
                "language": "zh-CN",
                "edition_sha256": REDELIVERY_EDITION,
            }
            bound = {**headers, "X-GML-Request-ID": request_id}
            for bad_id in ("", request_id.upper(), "bad", "0" * 32):
                bad = await client.post(
                    endpoint,
                    json=single,
                    headers={**headers, "X-GML-Request-ID": bad_id},
                )
                assert bad.status_code == 400
            for extra in (
                {"redelivery": True},
                {"arm": "candidate"},
                {"language": "en"},
                {"edition_sha256": "0" * 64},
                {"edition_sha256": None},
            ):
                assert (
                    await client.post(endpoint, json=single | extra, headers=bound)
                ).status_code == 400
            assert (
                await client.post(endpoint, json=single, headers=headers)
            ).status_code == 400
            assert (
                await client.post(
                    endpoint,
                    json=single,
                    headers=SAME_ORIGIN | {"X-GML-Request-ID": request_id},
                )
            ).status_code == 403
            direct.assert_not_called()
            assert (
                await client.post(endpoint, json=single, headers=bound)
            ).content == b"%PDF-synthetic"
            assert direct.call_args.args[2] == owner
            assert direct.call_args.args[4] == request_id
            assert direct.call_args.args[5].model_dump(exclude_unset=True) == single
            raw_headers = {"Content-Type": "application/json", **headers}
            duplicate = (
                '{"view":"reading","arm":"baseline","language":"zh-CN",'
                '"redelivery":true,"redelivery":true}'
            )
            invalid.append(
                await client.post(endpoint, content=duplicate, headers=raw_headers)
            )
            oversized = await client.post(
                endpoint, content=duplicate + " " * 1024, headers=raw_headers
            )
        assert [result.status_code for result in valid] == [200, 200]
        assert all(result.status_code == 400 for result in invalid)
        assert oversized.status_code == 413
        assert deliver.call_count == 2
        for call, body in zip(deliver.call_args_list, (web, pdf), strict=True):
            assert call.args[1:3] == (service, owner)
            assert call.args[3].model_dump(exclude_unset=True) == body
        service.run.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("coverage", [False, True])
def test_coverage_reading_checks_catalog_before_delivery(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, coverage: bool
) -> None:
    from starlette.responses import Response

    from game_market_intel.api import bff_scoped_reading
    from game_market_intel.services.paired_followup_study import PairedFollowupStudy

    reader = Mock(return_value=Response(status_code=200))
    monkeypatch.setattr(bff_scoped_reading, "deliver", reader)
    service = Mock(spec=PairedFollowupStudy)

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(),
                    Mock(),
                    paired_followup=service,
                    scoped_reading=True,
                    remaining_finals=True,
                    first_editions=True,
                    attribution_finals=True,
                    save_feedback=True,
                    remaining_editions=True,
                    blind_editions=True,
                    after_final=True,
                    edition_scope=True,
                    prepublication=True,
                    saved_reading_amendment=True,
                    reading_continuation=True,
                    verified_reading=True,
                    reading_recovery=True,
                    coverage_editions=coverage,
                ),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            for ordinal, language in (("259", "zh-CN"), ("265", "en")):
                web = {
                    "view": "reading",
                    "ordinal": ordinal,
                    "language": language,
                    "arm": "candidate",
                    "confirmation": "925b2470-efb2-4314-bddd-94485bc3e920",
                }
                pdf = {**web, "view": "pdf", "edition_sha256": "c" * 64}
                for body in (web, pdf):
                    reader.reset_mock()
                    response = await client.post(
                        "/api/v1/quality-study", json=body, headers=headers
                    )
                    if ordinal == "259" or coverage:
                        assert response.status_code == 200
                        reader.assert_called_once()
                        assert reader.call_args.args[5] == int(ordinal)
                    else:
                        reader.assert_not_called()
                        assert response.status_code == 403
                        assert response.json()["errors"][0]["code"] == "forbidden"
            service.run.assert_not_called()

    asyncio.run(run())


def test_restricted_study_requires_session_csrf_and_specific_host(
    key: rsa.RSAPrivateKey,
) -> None:
    endpoint = "/api/v1/quality-study"
    body = {
        "experiment": "controlled-pair-v1",
        "registration": "a" * 64,
        "action": "read",
    }
    controlled = Mock()
    legacy = Mock()

    class Memory(ReportMemory):
        def app_for(self, transport: ProtocolTransport) -> FastAPI:
            app = super().app_for(transport)
            app.add_middleware(RequestDiagnostics, sink=lambda _: None)
            return app

        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(), Mock(), quality_study=legacy, controlled_study=controlled
                ),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            assert (
                await client.post(endpoint, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            assert (
                await client.post(
                    endpoint,
                    json=body,
                    headers={**headers, "Origin": "https://other.invalid"},
                )
            ).status_code == 403
            for extra in (
                {"permission": None},
                {"action": "enter"},
                {"action": "inventory"},
                {"action": "advance", "expected": "b" * 64},
                {"experiment": "followup"},
                {"ordinal": "0"},
                {"owner": str(owner)},
            ):
                assert (
                    await client.post(endpoint, json=body | extra, headers=headers)
                ).status_code == 400
            controlled.handle.assert_not_called()
            reading = {
                "experiment": body["experiment"],
                "registration": body["registration"],
                "expected": "b" * 64,
                "lane": "1",
                "arm": "candidate",
                "language": "zh-TW",
                "view": "reading",
            }
            for extra in (
                {"action": "read"},
                {"view": "pdf"},
                {"language": "raw"},
                {"lane": "0"},
                {"ordinal": "1"},
                {"confirmation": str(owner)},
            ):
                assert (
                    await client.post(endpoint, json=reading | extra, headers=headers)
                ).status_code == 400
            assert (
                await client.post(endpoint, json=reading, headers=SAME_ORIGIN)
            ).status_code == 403
            controlled.bind.assert_not_called()
            controlled.bind.side_effect = PermissionError("hidden-sentinel")
            for selected in (
                reading,
                reading | {"view": "pdf", "edition_sha256": "c" * 64},
            ):
                rejected = await client.post(endpoint, json=selected, headers=headers)
                assert rejected.status_code == 403
                assert "hidden-sentinel" not in rejected.text
                assert controlled.bind.call_args.args[0] == owner
            assert controlled.bind.call_count == 2
            controlled.handle.assert_not_called()

            def answer(
                command: Any,
                subject: Any,
                session: Any,
                verify: Any,
                cancelled: Any,
            ) -> dict[str, str]:
                assert subject == owner and session.int
                assert command.action == "read" and not cancelled()
                verify()
                return {"status": "complete"}

            controlled.handle.side_effect = answer
            response = await client.post(endpoint, json=body, headers=headers)
            assert response.status_code == 200
            secure(response)
            assert response.json()["data"] == {"status": "complete"}
            controlled.handle.assert_called_once()
            from unittest.mock import patch

            records: list[str] = []
            with patch.object(bff_quality_study._OBSERVATION, "_sink", records.append):
                for error, code, reason in (
                    (PermissionError, 403, "permission"),
                    (TimeoutError, 503, "timeout"),
                ):
                    records.clear()
                    controlled.handle.side_effect = error("sensitive-sentinel")
                    response = await client.post(endpoint, json=body, headers=headers)
                    assert response.status_code == code
                    assert "sensitive-sentinel" not in response.text
                    assert "study_failure" not in response.text
                    if code == 403:
                        assert "x-gml-error-class" not in response.headers
                    secure(response)
                    assert all("sensitive-sentinel" not in row for row in records)
                    failure, timeline = map(json.loads, records)
                    request_id = response.headers["X-GML-Request-ID"]
                    assert failure["request_id"] == timeline["request_id"] == request_id
                    assert failure["event"] == "study_failure"
                    assert failure["reason"] == timeline["first_reason"] == reason
                    assert timeline["event"] == "study_request"
                    assert timeline["action"] == "read"
                    assert timeline["first_stop"] == "operation"
                    assert timeline["response_status"] == code
                    assert timeline["response_reason"] == (
                        "http_error" if code == 403 else "outcome_unknown"
                    )
            assert response.headers["x-gml-error-class"] == "outcome_unknown"
            controlled.handle.side_effect = EnrollmentMismatch("sensitive-sentinel")
            link = "11111111-1111-4111-8111-111111111111"
            refused = await client.post(
                endpoint, json=body, headers={**headers, "X-GML-Request-ID": link}
            )
            assert refused.status_code == 403
            assert refused.headers["X-GML-Error-Class"] == "binding_mismatch"
            assert refused.headers["X-GML-Request-ID"] == link
            assert "sensitive-sentinel" not in refused.text
            assert "set-cookie" not in refused.headers
            assert controlled.handle.call_count == 4
            assert (
                await client.post(endpoint, json={"ordinal": "1"}, headers=headers)
            ).status_code == 403
            legacy.run.assert_not_called()

    asyncio.run(run())


def test_study_requires_account_csrf_and_fixed_command(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check account binding before dispatching a study command."""
    study = Mock()
    paired = Mock()
    endpoint = "/api/v1/quality-study"

    class Memory(ReportMemory):
        async def build(
            self, transport: ProtocolTransport, **changes: Any
        ) -> BffReportHistoryRuntime:
            return await super().build(
                transport,
                strategy=BffStrategyRuntime(
                    Mock(), Mock(), quality_study=study, paired_report=paired
                ),
                **changes,
            )

    async def run() -> None:
        memory = Memory()
        provider = ProtocolTransport(key, memory)
        async with report_client(memory, provider) as client:
            owner, csrf = await signed_in(client, provider)
            headers = {**SAME_ORIGIN, "X-GMI-CSRF": csrf}
            disabled = {
                "experiment": "controlled-pair-v1",
                "registration": "a" * 64,
                "action": "read",
            }
            assert (
                await client.post(endpoint, json=disabled, headers=headers)
            ).status_code == 403
            body = {"ordinal": "1"}
            assert (
                await client.post(endpoint, json=body, headers=headers)
            ).status_code == 403
            paired_body = {"ordinal": "22", "experiment": "paired"}
            assert (
                await client.post(endpoint, json=paired_body, headers=headers)
            ).status_code == 403
            paired.run.assert_not_called()
            monkeypatch.setattr(
                bff_quality_study,
                "OWNER_SHA256",
                hashlib.sha256(str(owner).encode()).hexdigest(),
            )
            assert (
                await client.post(endpoint, json=body, headers=SAME_ORIGIN)
            ).status_code == 403
            reader = {"ordinal": "19", "experiment": "followup"}
            assert (
                await client.post(endpoint, json=reader, headers=headers)
            ).status_code == 403
            for ordinal in (
                "22",
                "23",
                "24",
                "33",
                "34",
                "37",
                "38",
                "48",
                "49",
                "59",
                "60",
                "61",
                "62",
                "63",
                "64",
                "65",
                "66",
                "67",
                "68",
                "69",
                "70",
                "71",
                "72",
                "73",
                "90",
                "91",
                "92",
                "93",
                "94",
                "95",
                "96",
                "97",
                "98",
                "99",
                "100",
                "111",
                "114",
                "115",
                "118",
                "119",
                "122",
                "123",
                "126",
                "127",
                "144",
                "145",
                "147",
            ):
                assert (
                    await client.post(
                        endpoint,
                        json={"ordinal": ordinal, "experiment": "followup"},
                        headers=headers,
                    )
                ).status_code == 403
            for invalid in (
                {"ordinal": "101", "experiment": "followup"},
                {"ordinal": "110", "experiment": "followup"},
                {"ordinal": "148", "experiment": "followup"},
                {
                    "ordinal": "145",
                    "experiment": "followup",
                    "confirmation": "172ba3be-cce5-427f-bd53-2375fbb20a0d",
                },
                {
                    "ordinal": "123",
                    "experiment": "followup",
                    "confirmation": "00000000-0000-0000-0000-000000000000",
                },
                {
                    "ordinal": "115",
                    "experiment": "followup",
                    "confirmation": "00000000-0000-0000-0000-000000000000",
                },
                {
                    "ordinal": "100",
                    "experiment": "followup",
                    "confirmation": "00000000-0000-0000-0000-000000000000",
                },
                {"ordinal": "18"},
                {"ordinal": "23", "experiment": "paired"},
                {**paired_body, "model": "arbitrary"},
                {"ordinal": "1", "prompt": "new input"},
                {"ordinal": "1", "confirmation": "invalid"},
            ):
                assert (
                    await client.post(endpoint, json=invalid, headers=headers)
                ).status_code == 400
            study.run.assert_not_called()
            study.run.return_value = {"ordinal": 1, "state": "reserved"}
            result = await client.post(endpoint, json=body, headers=headers)
            assert result.status_code == 200
            secure(result)
            assert result.json()["data"] == study.run.return_value
            study.run.assert_called_once()
            assert study.run.call_args.args[:3] == (owner, 1, None)
            assert (
                await client.post(endpoint, json=paired_body, headers=SAME_ORIGIN)
            ).status_code == 403
            paired.run.assert_not_called()
            paired.run.return_value = {"ordinal": 22, "state": "reserved"}
            result = await client.post(endpoint, json=paired_body, headers=headers)
            assert result.status_code == 200
            secure(result)
            assert result.json()["data"] == paired.run.return_value
            paired.run.assert_called_once()
            assert paired.run.call_args.args[:3] == (owner, 22, None)
            study.run.assert_called_once()

    asyncio.run(run())

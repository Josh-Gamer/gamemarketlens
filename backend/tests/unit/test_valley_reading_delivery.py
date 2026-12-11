"""Verify that a bounded browser view and its actual PDF share one cited edition."""

import asyncio
import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from pydantic import ValidationError
from pypdf import PdfReader
from starlette.requests import Request

from game_market_intel.api import bff_http_common as common
from game_market_intel.api import bff_quality_study as route
from game_market_intel.api import bff_scoped_reading as scoped
from game_market_intel.api import bff_study_reading as delivery
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.publication.study_reading import as_publication, project_reading
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair import (
    hike_reading_repair,
    passage_vote,
    saved_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.quality_pair.content import (
    Row,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.cohort_study import ValleyReadings
from game_market_intel.services.scoped_reading_cache import ComparisonCache
from tools.verification.publication_fixtures import NOW, canonical


def material(*, moved_claim: bool = False) -> tuple[JointReportExport, ValleyReadings]:
    raw = canonical("rich-artwork")
    original = JointReportExport.model_validate_json(raw)
    fact = next(f for f in original.report.structured_facts if f.kind == "player_text")
    src = next(
        s for s in original.report.source_records if s.source_id == fact.source_id
    )
    key = (
        next(
            claim.claim_id
            for claim in original.report.report_claims
            if claim.section_id == "strengths" and claim.fact_ids == (fact.fact_id,)
        )
        if moved_claim
        else "f-player"
    )
    unit = {
        "unit_id": key,
        "section": "player_feedback_themes",
        "support": [fact.fact_id],
        "contrary": [],
    }
    row = fact.model_dump(
        mode="json",
        include={
            "stream",
            "kind",
            "statement",
            "source_id",
            "locator",
            "section_id",
            "language",
            "polarity",
        },
    ) | {
        "url": src.canonical_url,
        "attribution": src.attribution,
        "retrieved_at": src.model_dump(mode="json")["retrieved_at"],
    }
    baseline: Row = {}
    candidate: Row = {}
    final: Row = {}
    for lang, text, credit, limit in (
        (
            "en",
            "One player describes the pace.",
            "One Steam reviewer",
            "One review only.",
        ),
        ("zh-CN", "一位玩家描述了游戏节奏。", "一位 Steam 玩家", "仅代表这条评论。"),
        ("zh-TW", "一位玩家描述了遊戲節奏。", "一位 Steam 玩家", "僅代表這則評論。"),
    ):
        base_words = {"text": text, "limitations": limit}
        baseline[lang] = {
            "language": lang,
            "units": [
                {
                    "unit_id": key,
                    "fact_ids": [fact.fact_id],
                    "reading": {
                        "text": {
                            "en": "Comments on pace.",
                            "zh-CN": "关于节奏的评论。",
                            "zh-TW": "關於節奏的評論。",
                        }[lang],
                        "limitations": limit,
                    },
                    "reader_visible_source_credit": credit,
                }
            ],
        }
        candidate[lang] = {
            key: {**unit, "draft": base_words, "reader_visible_source_credit": credit}
        }
        final[lang] = {
            "locations": {key: {"action": "retain", "section": unit["section"]}},
            "decisions": {key: {"action": "accept", "evidence_ids": [fact.fact_id]}},
        }
    return original, ValleyReadings(
        raw,
        {"baseline": baseline, "candidate": candidate},
        {"final": final},
        {key: unit},
        {fact.fact_id: row},
    )


@pytest.mark.parametrize("arm", ["baseline", "candidate"])
@pytest.mark.parametrize("lang", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("linked_appendix", [False, True])
def test_web_paragraph_credit_details_and_original_resolve_in_download(
    arm: Any, lang: ReportLanguage, linked_appendix: bool, tmp_path: Path
) -> None:
    original, result = material(moved_claim=True)
    reading = project_reading(
        original,
        hashlib.sha256(result.canonical).hexdigest(),
        arm,
        lang,
        result.editions,
        result.proof,
        result.units,
        result.evidence,
    )
    (chapter,) = (s for s in reading.sections if s.paragraphs)
    expected_section = "strengths" if arm == "baseline" else "player_feedback_themes"
    assert chapter.key == expected_section
    (row,) = chapter.paragraphs
    (fact,) = reading.evidence
    assert row.supporting == (fact.key,)
    assert fact.text == result.evidence[fact.key]["statement"]
    publication = as_publication(result.canonical, original, reading, NOW)
    assert publication.sections[0].status == "chapter_guide"
    if linked_appendix:
        publication = type(publication).model_validate(
            publication.model_dump()
            | {
                "saved_evidence_url": (
                    f"https://reports.example.test/reports/{reading.report_id}#evidence"
                )
            }
        )
    artifact = tmp_path / f"{arm}-{lang}.pdf"
    artifact.write_bytes(render_pdf(publication, AssetBundle()))
    doc = PdfReader(artifact)
    text = ["".join(p.extract_text().split()) for p in doc.pages]
    title = "".join(publication.sections[0].title.split())
    assert any(title in page for page in text)
    body = next(i for i, page in enumerate(text) if "".join(row.text.split()) in page)
    assert "".join(row.credit.split()) in text[body]
    assert "".join(row.details[0].text.split()) in text[body]
    appendix = next(
        i for i, page in enumerate(text) if "".join(fact.text.split()) in page
    )
    assert body != appendix
    location = {
        "en": f"Cited in {chapter.title}",
        "zh-CN": f"正文引用章节：{chapter.title}",
        "zh-TW": f"正文引用章節：{chapter.title}",
    }[lang]
    assert "".join(location.split()) in text[appendix]

    def baseline(page: int, label: str) -> float:
        lines: dict[float, list[str]] = {}

        def collect(value: str, cm: Any, tm: Any, font: Any, size: float) -> None:
            if value.strip():
                lines.setdefault(float(tm[5]), []).append(value)

        doc.pages[page].extract_text(visitor_text=collect)
        (y,) = [y for y, parts in lines.items() if "".join(parts).strip() == label]
        return y

    link_y = baseline(appendix, location)
    credit_y = baseline(body, row.credit)
    (backlink,) = [
        a.get_object()["/Dest"]
        for a in doc.pages[appendix].get("/Annots", [])
        if a.get_object()["/Rect"][1] <= link_y <= a.get_object()["/Rect"][3]
        and "/Dest" in a.get_object()
    ]
    assert backlink[0] == doc.pages[body].indirect_reference
    assert 0 < float(backlink[3]) - credit_y < 30
    assert any(
        a.get_object().get("/Dest", [None])[0] == doc.pages[appendix].indirect_reference
        for a in doc.pages[body].get("/Annots", [])
    )
    links = [
        a.get_object().get("/A", {}).get("/URI")
        for p in doc.pages
        for a in p.get("/Annots", [])
    ]
    assert fact.source_url in links


@pytest.mark.parametrize(
    "change", ["none", "wording", "limit", "speaker", "target", "section"]
)
def test_reader_checks_the_final_destination_of_a_removed_copy(change: str) -> None:
    original, result = material()
    lang: ReportLanguage = "en"
    published = result.editions["candidate"][lang]
    key, row = next(iter(published.items()))
    copy = "f-summary"
    result.units[copy] = {
        **result.units[key],
        "unit_id": copy,
        "section": "executive_summary",
    }
    locations = result.proof["final"][lang]["locations"]
    locations[copy] = dict(
        action="duplicate",
        retained=key,
        section=row["section"],
        reading_sha256=passage_vote.duplicate_reading_digest(row),
    )
    if change == "wording":
        row["draft"]["text"] = "A different claim with the same reference."
    elif change == "limit":
        row["draft"].pop("limitations")
    elif change == "speaker":
        row["reader_visible_source_credit"] = "All players"
    elif change == "target":
        locations[copy]["retained"] = copy
    elif change == "section":
        locations[copy]["section"] = "executive_summary"

    def read() -> list[str]:
        reading = project_reading(
            original,
            hashlib.sha256(result.canonical).hexdigest(),
            "candidate",
            lang,
            result.editions,
            result.proof,
            result.units,
            result.evidence,
        )
        return [p.unit_id for section in reading.sections for p in section.paragraphs]

    if change == "none":
        assert read() == [key]
    else:
        with pytest.raises(ValueError, match="retained citation|merged reading"):
            read()


def test_baseline_claim_rejects_evidence_rebound_in_both_study_inputs() -> None:
    original, result = material(moved_claim=True)
    (key,) = result.units
    other = next(
        f.fact_id
        for f in original.report.structured_facts
        if f.fact_id not in result.evidence
    )
    result.units[key]["support"] = [other]
    result.editions["baseline"]["en"]["units"][0]["fact_ids"] = [other]
    with pytest.raises(ValueError, match="Baseline evidence binding"):
        project_reading(
            original,
            hashlib.sha256(result.canonical).hexdigest(),
            "baseline",
            "en",
            result.editions,
            result.proof,
            result.units,
            result.evidence,
        )


@pytest.mark.parametrize("field", ["vote", "section", "fact", "url", "reading"])
def test_changed_review_decision_or_source_is_rejected(field: str) -> None:
    original, result = material()
    unit = result.editions["candidate"]["en"]["f-player"]
    source = next(iter(result.evidence.values()))
    if field == "vote":
        result.proof["final"]["en"]["decisions"]["f-player"]["action"] = "revise"
    elif field == "section":
        unit["section"] = "executive_summary"
    elif field == "fact":
        unit["support"] = ["fact-wrong-source"]
    elif field == "url":
        source["url"] = "https://example.org/different"
    else:
        unit["draft"]["private_field"] = "Unexpected hidden wording."
    with pytest.raises(ValueError):
        project_reading(
            original,
            hashlib.sha256(result.canonical).hexdigest(),
            "candidate",
            "en",
            result.editions,
            result.proof,
            result.units,
            result.evidence,
        )


class FakeStudy:
    def __init__(self, material: ValleyReadings) -> None:
        self.material = material
        self.claims: list[tuple[str, str, str]] = []
        self.deny_release = False
        self.deadline = datetime.now(UTC) + timedelta(hours=3)

    def read_valley_editions(
        self, owner: UUID, report: str, authorize: Any
    ) -> ValleyReadings:
        authorize()
        return self.material

    def claim_valley_pdf(
        self, owner: UUID, arm: str, lang: str, sha: str, authorize: Any
    ) -> None:
        authorize()
        if (arm, lang, sha) in self.claims:
            raise ValueError("Already claimed.")
        self.claims.append((arm, lang, sha))

    def authorize_valley_reading(
        self, owner: UUID, report: str, authorize: Any
    ) -> datetime:
        authorize()
        if self.deny_release:
            raise SessionAuthorizationRequired()
        return self.deadline


@pytest.mark.parametrize(("ordinal", "language"), [(249, "zh-TW"), (250, "zh-CN")])
def test_chinese_amendment_returns_the_language_and_evidence_shown_on_the_web(
    ordinal: int,
    language: ReportLanguage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original, source = material()
    original = original.model_copy(
        update={
            "report": original.report.model_copy(
                update={"report_id": hike_reading_repair.HIKE.report}
            )
        }
    )
    raw = original.model_dump_json().encode()

    def project(arm: Any) -> Any:
        return project_reading(
            original,
            hashlib.sha256(raw).hexdigest(),
            arm,
            language,
            source.editions,
            source.proof,
            source.units,
            source.evidence,
            study_root=hike_reading_repair.ROOT,
        )

    end = datetime.now(UTC) + timedelta(minutes=5)
    baseline, candidate = project("baseline"), project("candidate")
    app = MagicMock()
    app.node_for.return_value = next(
        n for n in hike_reading_repair.NODES if n.ordinal == ordinal
    )
    app.comparison_cache = ComparisonCache()
    app.comparison_cache.pairs[ordinal] = (raw, baseline, candidate, end)
    ledger = app.factory.return_value.__enter__.return_value.paired_followup
    permit = ledger.scoped_reading_permit
    permit.return_value = SimpleNamespace(allowed=True, deadline=end)
    engine = PdfEngine()
    monkeypatch.setattr(
        engine, "render", lambda pub, *_args, **_kwargs: render_pdf(pub, AssetBundle())
    )
    runtime = cast(Any, SimpleNamespace(pdf=engine))

    def deliver(pdf: bool, digest: str | None, lang: str = language) -> Any:
        return scoped.deliver(
            runtime,
            app,
            UUID(int=1),
            UUID(int=2),
            UUID(int=3),
            ordinal,
            "candidate",
            lang,
            pdf,
            digest,
            lambda: None,
            end,
        )

    other = "zh-TW" if language == "zh-CN" else "zh-CN"
    with pytest.raises(ValueError, match="registered language"):
        deliver(False, None, other)
    permit.assert_not_called()
    web = deliver(False, None)
    shown = json.loads(web.body)["data"]
    version = web.headers["X-GML-Reviewed-Edition"]
    assert shown["language"] == language and version == shown["edition_sha256"]
    assert deliver(True, "0" * 64).status_code == 409
    pdf = deliver(True, version)
    assert pdf.status_code == 200 and pdf.headers["X-GML-Reviewed-Edition"] == version
    assert hashlib.sha256(pdf.body).hexdigest() == pdf.headers["X-GML-PDF-SHA256"]
    doc = PdfReader(BytesIO(pdf.body))
    (paragraph,) = [p for chapter in shown["sections"] for p in chapter["paragraphs"]]
    (evidence,) = shown["evidence"]
    assert paragraph["supporting"] == [evidence["key"]]
    contents = ["".join(page.extract_text().split()) for page in doc.pages]
    body = next(
        i
        for i, page in enumerate(contents)
        if "".join(paragraph["text"].split()) in page
    )
    appendix = next(
        i
        for i, page in enumerate(contents)
        if "".join(evidence["text"].split()) in page
    )
    assert body != appendix
    assert any(
        link.get_object().get("/Dest", [None])[0]
        == doc.pages[appendix].indirect_reference
        for link in doc.pages[body].get("/Annots", [])
    )
    assert any(
        link.get_object().get("/A", {}).get("/URI") == evidence["source_url"]
        for link in doc.pages[appendix].get("/Annots", [])
    )
    assert [
        (c.args[2], c.args[3]) for c in permit.call_args_list if c.args[2] != "check"
    ] == [("web", version), ("pdf", version), ("finish", version)]
    app.comparison_cache.pairs[ordinal] = (
        raw,
        baseline,
        candidate.model_copy(update={"language": other}),
        end,
    )
    with pytest.raises(ValueError, match="permitted edition"):
        deliver(False, None)


def test_protected_download_binds_displayed_version_and_rechecks_release(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original, result = material()
    monkeypatch.setattr(delivery, "REPORT_ID", original.report.report_id)
    monkeypatch.setattr(
        saved_manifest,
        "ORIGINAL",
        hashlib.sha256(result.canonical).hexdigest(),
    )
    service = FakeStudy(result)
    renders = []

    def render(pub: Any, cancel: Any, **kw: Any) -> bytes:
        assert kw["prepare_assets"] == AssetBundle
        renders.append(pub)
        return b"%PDF-fixture"

    engine = PdfEngine()
    monkeypatch.setattr(engine, "render", render)
    runtime = cast(Any, SimpleNamespace(pdf=engine, pdf_clock=lambda: NOW))

    session_deadline = service.deadline - timedelta(minutes=30)

    def run(view: str, **kw: str) -> Any:
        # This request belongs to a session that expires before the study window.
        command = delivery.ReadingCommand.model_validate(
            {"view": view, "arm": "baseline", "language": "en", **kw}
        )
        return delivery.study_reading(
            runtime,
            cast(Any, service),
            UUID(int=1),
            command,
            lambda: None,
            Event(),
            session_deadline=session_deadline,
        )

    web = run("reading")
    sha = web.headers["X-GML-Reviewed-Edition"]
    assert json.loads(web.body)["expires_at"] == session_deadline.isoformat()
    retained = session_deadline - timedelta(minutes=10)
    service.material = replace(result, retain_until=retained)
    bounded = run("reading")
    assert json.loads(bounded.body)["expires_at"] == retained.isoformat()
    assert bounded.headers["X-GML-Reviewed-Edition"] == sha
    service.material = replace(
        result, retain_until=datetime.now(UTC) - timedelta(seconds=1)
    )
    with pytest.raises(ValueError, match="expired"):
        run("reading")
    service.material = result
    assert web.status_code == 200 and "no-store" in web.headers["Cache-Control"]
    assert run("pdf", edition_sha256="0" * 64).status_code == 409
    with engine.lease(Event()):
        assert run("pdf", edition_sha256=sha).status_code == 409
    assert not service.claims and not renders
    service.deny_release = True
    with pytest.raises(SessionAuthorizationRequired):
        run("pdf", edition_sha256=sha)
    assert service.claims == [("baseline", "en", sha)] and len(renders) == 1
    with pytest.raises(ValueError, match="Already claimed"):
        run("pdf", edition_sha256=sha)
    assert len(renders) == 1


@pytest.mark.parametrize(
    "extra",
    [
        {"view": "pdf"},
        {"view": "reading", "edition_sha256": None},
        {"view": "reading", "ordinal": "94"},
        {"view": "reading", "report_id": "report-other"},
    ],
)
def test_closed_read_request(extra: Row) -> None:
    with pytest.raises(ValidationError):
        delivery.ReadingCommand.model_validate(
            {"arm": "candidate", "language": "en", **extra}
        )


@pytest.mark.parametrize(
    ("arm", "language", "digest"),
    [
        ("candidate", "zh-CN", None),
        ("baseline", "en", None),
        ("baseline", "zh-TW", None),
        ("baseline", "zh-CN", "0" * 64),
    ],
)
def test_redelivery_rejects_other_editions(
    arm: str, language: str, digest: str | None
) -> None:
    data = {
        "view": "pdf" if digest else "reading",
        "redelivery": True,
        "language": language,
        "arm": arm,
    }
    if digest:
        data["edition_sha256"] = digest
    with pytest.raises(ValidationError):
        delivery.ReadingCommand.model_validate(data)


def test_redelivery_serves_the_digest_of_the_interrupted_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from unittest.mock import Mock

    original, materialized = material()
    owner = UUID(int=1)
    digest = hashlib.sha256(materialized.canonical).hexdigest()
    expected = project_reading(
        original,
        digest,
        "baseline",
        "zh-CN",
        materialized.editions,
        materialized.proof,
        materialized.units,
        materialized.evidence,
    )
    monkeypatch.setattr(delivery, "REPORT_ID", original.report.report_id)
    monkeypatch.setattr(saved_manifest, "ORIGINAL", digest)
    monkeypatch.setattr(
        valley_review_manifest, "REDELIVERY_EDITION", expected.edition_sha256
    )
    service = Mock()
    service.valley_reader.redeliver.return_value = materialized
    service.valley_reader.redelivery_deadline.return_value = datetime.now(
        UTC
    ) + timedelta(minutes=30)
    runtime = SimpleNamespace(pdf=PdfEngine(), pdf_clock=lambda: NOW)
    monkeypatch.setattr(
        runtime.pdf, "render", lambda pub, *a, **kw: render_pdf(pub, AssetBundle())
    )

    def send(view: str) -> Any:
        command = delivery.ReadingCommand.model_validate(
            {
                "view": view,
                "redelivery": True,
                "arm": "baseline",
                "language": "zh-CN",
                **(
                    {"edition_sha256": expected.edition_sha256} if view == "pdf" else {}
                ),
            }
        )
        return delivery.study_reading(
            cast(Any, runtime),
            service,
            owner,
            command,
            lambda: None,
            Event(),
            session_deadline=datetime.now(UTC) + timedelta(hours=1),
        )

    web = send("reading")
    assert json.loads(web.body)["data"] == expected.model_dump(mode="json")
    with runtime.pdf.lease(Event()):
        assert send("pdf").status_code == 409
    assert service.valley_reader.redeliver.call_count == 1
    pdf = send("pdf")
    assert (
        pdf.headers["X-GML-Reviewed-Edition"]
        == web.headers["X-GML-Reviewed-Edition"]
        == expected.edition_sha256
    )
    path = tmp_path / "redelivered.pdf"
    path.write_bytes(pdf.body)
    assert path.stat().st_size == int(pdf.headers["Content-Length"])
    doc = PdfReader(path, strict=True)
    assert "关于节奏的评论。" in "".join(
        "".join(page.extract_text().split()) for page in doc.pages
    )
    assert [
        c.kwargs["pdf"] for c in service.valley_reader.redeliver.call_args_list
    ] == [False, True]
    service.read_valley_editions.assert_not_called()
    service.claim_valley_pdf.assert_not_called()
    service.valley_reader.redelivery_deadline.side_effect = (
        SessionAuthorizationRequired()
    )
    with pytest.raises(SessionAuthorizationRequired):
        send("pdf")
    service.valley_reader.redelivery_deadline.side_effect = None
    monkeypatch.setattr(valley_review_manifest, "REDELIVERY_EDITION", "a" * 64)
    with pytest.raises(ValueError, match="differs from the original"):
        send("reading")


def test_wrong_account_cannot_enter_reader_or_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An unrelated user cannot enter either reading path.
    actor = SimpleNamespace(user_id=UUID(int=4))
    monkeypatch.setattr(route, "authorize_strategy", lambda *a, **k: actor)

    async def send(body: bytes) -> int:
        first = True

        async def receive() -> Row:
            nonlocal first
            if first:
                first = False
                return {"type": "http.request", "body": body}
            await asyncio.sleep(5)
            return {"type": "http.disconnect"}

        request = Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/quality-study",
                "headers": [],
            },
            receive,
        )
        runtime = cast(
            Any, SimpleNamespace(strategy=SimpleNamespace(valley_review=True))
        )
        response = await route.quality_study_request(
            request, runtime, cast(Any, None), len(body)
        )
        return response.status_code

    assert (
        asyncio.run(send(b'{"view":"reading","arm":"candidate","language":"en"}'))
        == 403
    )
    assert asyncio.run(send(b'{"ordinal":"94","experiment":"followup"}')) == 403
    with pytest.raises(common.RejectedRequest):
        asyncio.run(
            send(
                b'{"ordinal":"100","experiment":"followup","confirmation":"00000000-0000-0000-0000-000000000000"}'
            )
        )

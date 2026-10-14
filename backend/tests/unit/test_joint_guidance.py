"""Invented evidence disclosures stay separate from facts and historical originals."""

from __future__ import annotations

import html
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import STREAMS, Stream
from game_market_intel.research_reports.joint_guidance import build_joint_guidance
from game_market_intel.research_reports.joint_projection import JointCollected
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import JointInsufficientResult
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    from test_joint_source_matrix import run_fixture
else:
    from tests.unit.test_joint_source_matrix import run_fixture


def collected(value: JointReportExport) -> tuple[JointCollected, ...]:
    return tuple(
        JointCollected(
            source=source,
            facts=tuple(
                f
                for f in value.report.structured_facts
                if f.source_id == source.source_id
            ),
            partial=True,
            limitations=(),
            critic=value.critic_evidence.projection
            if source.stream == "opencritic" and value.critic_evidence
            else None,
            prices=value.pricing if source.stream == "itad" else None,
            igdb=value.igdb_projection if source.stream == "igdb" else None,
            wikidata=value.wikidata_projection if source.stream == "wikidata" else None,
        )
        for source in value.report.source_records
    )


def test_six_stream_notes_are_saved_without_promoting_conclusions() -> None:
    value, admission, model = run_fixture(JointFixtures())
    assert isinstance(value, JointReportExport) and value.coverage == "complete"
    sections = {s.section_id: s for s in value.report.sections}
    evidence = sections["evidence_and_limitations"]
    assert evidence.limitation and "igdb acquired/complete unknown/unknown" in (
        evidence.limitation
    )
    assert "different units" in evidence.limitation
    assert (
        "Outcome supplier observation/update times are unknown" in evidence.limitation
    )
    assert "denominators are unknown; numReviews is not a substitute" in (
        sections["professional_critic_evaluation"].limitation or ""
    )
    assert "score order, not sentiment" in (
        sections["professional_critic_evaluation"].limitation or ""
    )
    assert "schinese/negative 4/4" in (
        sections["player_feedback_themes"].limitation or ""
    )
    for name in (
        "competitor_comparison",
        "recent_developments",
        "opportunities_and_risks",
        "agent_summary_and_next_checks",
        "evidence_and_limitations",
    ):
        row = sections[name]
        assert row.status == "insufficient_evidence"
        assert not row.claim_ids and not row.fact_ids and not row.source_ids
        assert row.limitation
        assert row.limitation in html.unescape(value.markdown)
    checks = sections["agent_summary_and_next_checks"].limitation or ""
    assert "Pending checks, not findings" in checks and "No rivals evidenced" in checks
    assert "omitted qualifiers" not in checks and "uncited strata" not in checks
    assert len(model.calls) == 2 and admission.actions[-1] == "close"
    assert JointReportExport.model_validate_json(value.model_dump_json()) == value


@pytest.mark.parametrize(
    "requested",
    [subset for size in range(1, 7) for subset in combinations(STREAMS, size)],
)
def test_every_stream_subset_keeps_bounded_source_specific_notes(
    requested: tuple[Stream, ...],
) -> None:
    value, _, model = run_fixture(JointFixtures(), requested)
    assert isinstance(value, JointReportExport)
    assert len(model.calls) == 2
    assert all(len(s.limitation or "") <= 1000 for s in value.report.sections)
    assert {f.stream for f in value.report.structured_facts} == set(requested)
    if len(requested) == 1:
        assert value.coverage == "limited"
    for stream, section in (
        ("steam_reviews", "player_feedback_themes"),
        ("opencritic", "professional_critic_evaluation"),
        ("itad", "pricing_and_promotions"),
    ):
        if stream not in requested:
            row = next(s for s in value.report.sections if s.section_id == section)
            assert row.status == "not_collected" and not row.claim_ids


def test_partial_unknown_counts_and_unselected_strata_are_disclosed() -> None:
    fixture = JointFixtures()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        inner = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if (
                stream == "steam_reviews"
                and request.url.params["language"] == "schinese"
            ):
                return httpx.Response(503)
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)

    value, _, _ = run_fixture(fixture, transport=transport)
    assert isinstance(value, JointReportExport) and value.coverage == "partial"
    outcome = next(o for o in value.outcomes if o.stream == "steam_reviews")
    assert outcome.received_count is outcome.excluded_count is None
    original = value.model_dump_json()
    notes = build_joint_guidance(collected(value), value.outcomes, ())
    assert (
        "steam_reviews acquired/partial unknown/unknown/8"
        in notes["evidence_and_limitations"]
    )
    assert "english/positive 4/0" in notes["player_feedback_themes"]
    assert "schinese/positive 0/0" in notes["player_feedback_themes"]
    assert "not zero population" in notes["player_feedback_themes"]
    assert "uncited strata" in notes["agent_summary_and_next_checks"]
    assert value.model_dump_json() == original


def test_old_offset_quotes_keep_fixed_retrieval_age_and_unknown_expiry() -> None:
    fixture = JointFixtures()
    for deal in fixture.itad.prices[0]["deals"]:
        deal["timestamp"] = "2026-07-04T09:12:30+02:00"
    value, _, _ = run_fixture(fixture, ("itad",))
    assert isinstance(value, JointReportExport) and value.pricing
    row = next(
        s for s in value.report.sections if s.section_id == "pricing_and_promotions"
    )
    note = row.limitation or ""
    age = (value.pricing.retrieved_at - value.pricing.offers[0].timestamp).days
    assert f"{age} full days before retrieval" in note
    assert "2026-07-04T09:12:30+02:00" in note
    assert "Unknown expiry does not mean expired" in note
    assert "not current checkout guarantees" in note
    reopened = JointReportExport.model_validate_json(value.model_dump_json())
    assert reopened == value and note in reopened.markdown


def test_identity_only_never_turns_limits_into_substantive_evidence() -> None:
    fixture = JointFixtures()

    def transport(stream: Stream) -> httpx.AsyncBaseTransport:
        inner = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            if request.url.host == "api.igdb.com":
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": 1950,
                            "name": "Clockwork Orchard",
                            "game_type": {"type": "Main Game"},
                            "url": "https://www.igdb.com/games/clockwork-orchard",
                        }
                    ],
                )
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)

    value, admission, model = run_fixture(fixture, ("igdb",), transport=transport)
    assert isinstance(value, JointInsufficientResult)
    assert next(row for row in value.outcomes if row.stream == "igdb").reason == (
        "identity_only"
    )
    assert all(row.reason == "not_requested" for row in value.outcomes[1:])
    assert not model.calls and "model" not in admission.actions
    assert admission.actions[-1] == "close"


@pytest.mark.parametrize("name", ["root", "child", "complete", "limited"])
def test_historical_synthetic_originals_keep_strict_interpretation(name: str) -> None:
    path = Path(__file__).resolve().parents[3] / f"frontend/src/test/joint-{name}.json"
    original = path.read_bytes()
    value = JointReportExport.model_validate_json(original, strict=True)
    assert "Pending checks, not findings" not in value.markdown
    assert path.read_bytes() == original

"""The three-comment study is source-bound and pays only for eligible corrections."""

import asyncio
import json
from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.model_recovery import canonical_sha256
from game_market_intel.research_reports.quality_pair import (
    saved_manifest,
    valley_review_manifest,
)
from game_market_intel.research_reports.quality_pair import (
    valley_quote_outcome as outcome,
)
from game_market_intel.research_reports.quality_pair import (
    valley_quote_review_manifest as manifest,
)
from game_market_intel.research_reports.quality_pair import (
    valley_quote_trial as trial,
)
from game_market_intel.research_reports.quality_pair.content import Row, claim_unit
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.saved_game_credit import credit
from game_market_intel.services import valley_quote_study as service

type Case = tuple[JointReportExport, tuple[tuple[str, str], ...], Row]


@pytest.fixture
def sample(monkeypatch: pytest.MonkeyPatch) -> Case:
    saved = JointReportExport.model_validate_json(
        (Path(__file__).parents[3] / "frontend/src/test/joint-root.json").read_bytes()
    )
    report = saved.report.model_copy(
        update={
            "source_records": tuple(
                s.model_copy(update={"synthetic": False})
                for s in saved.report.source_records
            )
        }
    )
    original = saved.model_copy(update={"report": report})
    claims = [
        c for c in original.report.report_claims if c.classification == "quotation"
    ]
    selected = [claims[i] for i in (0, 8, 9)]
    scope = tuple((c.claim_id, c.fact_ids[0]) for c in selected)
    monkeypatch.setattr(manifest, "CLAIMS", scope)
    monkeypatch.setattr(outcome, "CLAIMS", scope)
    monkeypatch.setattr(
        trial, "SAMPLE", replace(trial.SAMPLE, title=report.research_object.title)
    )
    words = {
        c.claim_id: {
            "en": "One player's interpretation of what happened.",
            "zh-CN": "一位玩家对当时经历的描述。",
            "zh-TW": "一位玩家對當時經歷的描述。",
        }
        for c in selected
    }
    facts = {f.fact_id: f for f in report.structured_facts}
    labels = {}
    for c in selected:
        key, ref = c.claim_id, c.fact_ids[0]
        fact = facts[ref]
        labels[key] = {
            lang: credit(
                claim_unit(c),
                {ref: fact.model_dump(mode="json")},
                lang,
                {"reading": words[key][lang]},
                use_source_statement=True,
            )
            for lang in LOCALE
        }
    monkeypatch.setattr(trial, "READER_MATERIAL_SHA256", canonical_sha256(words))
    monkeypatch.setattr(trial, "READER_CREDITS_SHA256", canonical_sha256(labels))
    return original, scope, words


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("all_accepted", [100]),
        ("whole_source_rejected", [100]),
        ("unchanged", [100, 101]),
        ("declined", [100, 101, 102]),
        ("tw_only", [100, 101, 102, 105]),
        ("en_and_tw", [100, 101, 102, 103, 105]),
    ],
)
def test_independent_language_dispatch_and_final_reader_dispositions(
    sample: Case, mode: str, expected: list[int]
) -> None:
    original, scope, words = sample
    material = trial.project(original, words)
    progress: Row = {}
    flow = material.review(progress)
    step = next(flow)
    seen = []
    key, ref = scope[-1]
    targets = ["en", "zh-TW"] if mode == "en_and_tw" else ["zh-TW"]
    repairs = {
        "en": "One player reported a specific experience.",
        "zh-TW": "一位玩家描述了自己當時的經歷。",
    }
    while True:
        ordinal = step.ordinal
        seen.append(ordinal)
        packet = json.loads(step.packet.wire["input"])
        reply: Row = {"edition_sha256": packet["edition_sha256"]}
        votes = {}
        for row in packet["units"]:
            row_id = row["unit_id"]
            (cited,) = row["support"]
            assert cited in dict(scope).values()
            vote: Row = {
                "verdict": "accept_supported",
                "e": [cited],
                "x": "Individual account checked.",
            }
            if ordinal == 100:
                assert set(row["evidence"]) == {cited}
                assert row["reader_wordings"] == words[row_id]
                if row_id == key:
                    if mode == "whole_source_rejected":
                        vote["verdict"] = "omit_unsupported"
                    elif mode != "all_accepted":
                        vote.update(
                            verdict="source_supported_revise_readings",
                            returned_languages=targets,
                        )
            elif ordinal == 101:
                assert row["prior"] == {lang: words[key][lang] for lang in targets}
                assert set(row["source_credits"]) == set(targets)
                assert key == row_id
                corrected = {
                    lang: (
                        words[key][lang] + "  "
                        if mode == "unchanged"
                        else repairs[lang]
                    )
                    if lang in targets
                    else "Do not use this unrequested text."
                    if lang == "zh-CN"
                    else None
                    for lang in LOCALE
                }
                reply["items"] = [{"unit_id": key, "corrected": corrected}]
            elif ordinal == 102:
                assert row["original_unit_id"] == key
                assert row["previous_reading"] == words[key][row["language"]]
                assert row["requested_correction"] == "Individual account checked."
                assert row["draft"] == repairs[row["language"]]
                if mode == "declined":
                    vote["verdict"] = "revise_overstatement"
            else:
                lang = list(LOCALE)[ordinal - 103]
                assert len(packet["units"]) == 1
                assert (
                    row_id == key and lang in targets and row["draft"] == repairs[lang]
                )
            votes[row_id] = vote
        if ordinal != 101:
            reply["decisions"] = votes
        try:
            upcoming = flow.send(Answer(step.packet.fingerprint, "resp_fixture", reply))
        except StopIteration as done:
            editions, review = done.value
            end = outcome.public_result(
                ordinal,
                material,
                {
                    "state": "settled",
                    "verdict": "usable",
                    "editions": editions,
                    "review": review,
                },
                progress,
            )
            break
        intermediate = outcome.public_result(
            ordinal, material, {"state": "settled", "verdict": "usable"}, progress
        )
        assert not intermediate["passages"]
        assert all(
            row["fact_id"] == dict(scope)[row["claim_id"]]
            for row in intermediate["decisions"]
        )
        step = upcoming
    assert seen == expected
    assert len(end["passages"]) == 9
    for row in end["passages"]:
        ident, lang = row["claim_id"], row["language"]
        assert row["fact_id"] == dict(scope)[ident]
        if ident == key and (
            mode == "whole_source_rejected"
            or lang in targets
            and mode in {"unchanged", "declined"}
        ):
            assert row["status"] == "excluded" and row["reading"] is None
            if mode == "whole_source_rejected":
                assert row["source_fallback"] is None
            else:
                assert (
                    row["source_fallback"]["text"]
                    == material.evidence[ref]["statement"]
                )
                assert (
                    row["source_fallback"]["source_locator"]
                    == material.evidence[ref]["locator"]
                )
        elif ident == key and mode in {"en_and_tw", "tw_only"} and lang in targets:
            assert (
                row["status"] == "retained_revision" and row["reading"] == repairs[lang]
            )
        else:
            assert (
                row["status"] == "retained_original"
                and row["reading"] == words[ident][lang]
            )
        assert row["section"] == material.units[ident]["section"]
        if row["status"] != "excluded":
            record = material.evidence[row["fact_id"]]
            assert row["source_fallback"]["text"] == record["statement"]
            assert row["source_fallback"]["source_url"] == record["url"]
            assert row["source_fallback"]["source_locator"] == record["locator"]
    assert words == material.readings


@pytest.mark.parametrize("accepted", [(), ("zh-TW",), ("en", "zh-TW")])
def test_returned_readings_reuse_receipts_and_only_finalize_accepted_languages(
    sample: Case, monkeypatch: pytest.MonkeyPatch, accepted: tuple[str, ...]
) -> None:
    from game_market_intel.research_reports.quality_pair import (
        valley_returned_manifest as fixed,
    )
    from game_market_intel.research_reports.quality_pair import (
        valley_returned_trial as follow,
    )

    original, scope, words = sample
    _, crash, mods = scope
    targets = {crash[0]: ("en",), mods[0]: ("en", "zh-TW")}
    first: Row = {
        "decisions": {
            k: {
                "verdict": "source_supported_revise_readings",
                "e": [ref],
                "returned_languages": list(targets[k]),
            }
            for k, ref in (crash, mods)
        }
    }
    old: Row = {
        "edition_sha256": "a" * 64,
        "items": [{"unit_id": k, "corrected": dict(words[k])} for k in targets],
    }
    monkeypatch.setattr(fixed, "CRASH", crash)
    monkeypatch.setattr(fixed, "MODS", mods)
    monkeypatch.setattr(fixed, "TARGETS", targets)
    monkeypatch.setattr(fixed, "FIRST_REVIEW", canonical_sha256(first))
    monkeypatch.setattr(fixed, "OLD_REVISION", canonical_sha256(old))
    monkeypatch.setattr(
        follow, "RETURN_REASONS", dict.fromkeys(targets, "Check the returned clause.")
    )
    with pytest.raises(ValueError, match="differs"):
        follow.returned_material(original, first, {**old, "edition_sha256": "b" * 64})
    material, votes = follow.returned_material(original, first, old)
    assert set(material.evidence) == {crash[1], mods[1]}
    progress: Row = {}
    flow = follow.review(material, votes, progress)
    step = next(flow)
    sequence = []
    repairs = {
        "en": "A player reported this experience.\n\nAn additional opinion.",
        "zh-TW": "一位玩家提到自己的經歷。\n\n另一段意見。",
    }
    while True:
        packet = json.loads(step.packet.wire["input"])
        sequence.append(step.ordinal)
        assert all(
            set(row["support"]) <= {crash[1], mods[1]} for row in packet["units"]
        )
        reply: Row = {"edition_sha256": packet["edition_sha256"]}
        if step.ordinal == 106:
            assert all(
                set(row["prior"]) == set(targets[row["unit_id"]])
                for row in packet["units"]
            )
            reply["items"] = [
                {
                    "unit_id": k,
                    "corrected": {
                        lang: repairs.get(lang) if lang in langs else None
                        for lang in LOCALE
                    },
                }
                for k, langs in targets.items()
            ]
        else:
            decisions = {}
            for row in packet["units"]:
                lang = row.get("language") or {108: "en", 110: "zh-TW"}[step.ordinal]
                if step.ordinal == 107:
                    assert row["standalone_reading"] == repairs[lang].split("\n\n")[0]
                    verdict = (
                        "accept_standalone" if lang in accepted else "omit_unsupported"
                    )
                else:
                    assert (
                        lang in accepted
                        and row["draft"] == repairs[lang].split("\n\n")[0]
                    )
                    verdict = "accept_supported"
                decisions[row["unit_id"]] = {
                    "verdict": verdict,
                    "e": row["support"],
                    "x": "Source checked.",
                }
            reply["decisions"] = decisions
        current = step.ordinal
        try:
            step = flow.send(Answer(step.packet.fingerprint, "resp_fixture", reply))
        except StopIteration as done:
            editions, proof = done.value
            result = outcome.public_result(
                current - 5,
                material,
                {
                    "state": "settled",
                    "verdict": "usable",
                    "editions": editions,
                    "review": proof,
                },
                progress,
            )
            break
        if current == 107:
            seen = outcome.public_result(
                102, material, {"state": "settled", "verdict": "usable"}, progress
            )
            assert all(
                row["reading"] == repairs[row["language"]].split("\n\n")[0]
                for row in seen["decisions"]
                if row["status"] == "accepted"
            )
    assert sequence == [
        106,
        107,
        *([108] if "en" in accepted else []),
        *([110] if "zh-TW" in accepted else []),
    ]
    rows = result["passages"]
    assert {(r["claim_id"], r["language"]) for r in rows} == {
        (claim, language) for claim, langs in targets.items() for language in langs
    }
    for row in rows:
        assert (
            row["source_fallback"]["source_locator"]
            == material.evidence[row["fact_id"]]["locator"]
        )
        lang = row["language"]
        if lang in accepted:
            assert (
                row["status"] == "retained_revision"
                and row["reading"] == repairs[lang].split("\n\n")[0]
            )
        else:
            assert row["status"] == "excluded" and row["reading"] is None


def test_substituted_material_or_expired_rights_fail_before_dispatch(
    sample: Case,
) -> None:
    original, scope, words = sample
    key, other = scope[0][0], scope[1][0]
    for wrong in (
        {**words, key: {"en": words[key]["en"]}},
        {**words, key: {**words[key], "en": words[other]["en"] + " altered"}},
        {**words, "foreign": words[key]},
    ):
        with pytest.raises(ValueError, match="wordings"):
            trial.project(original, wrong)
    now = original.report.generated_at
    use = next(
        u for u in original.descriptor.scope.use_versions if u.stream == "steam_reviews"
    )
    grant = Mock(
        stream=use.stream,
        original_use_version=use.version,
        storage=True,
        model_text=True,
        display=True,
        synthetic=False,
        expires_at=now + timedelta(hours=1),
    )
    trial.require_steam_use(original, (grant,), now)
    if use.retention_until is not None:
        with pytest.raises(ValueError):
            trial.require_steam_use(original, (grant,), use.retention_until)
    for change in (
        {"expires_at": now},
        {"model_text": False},
        {"display": False},
        {"synthetic": True},
    ):
        bad = Mock(
            **{
                k: getattr(grant, k)
                for k in (
                    "stream",
                    "original_use_version",
                    "storage",
                    "model_text",
                    "display",
                    "synthetic",
                    "expires_at",
                )
            }
        )
        for k, v in change.items():
            setattr(bad, k, v)
        with pytest.raises(ValueError):
            trial.require_steam_use(original, (bad,), now)
    fake_study = Mock()
    with pytest.raises(ValueError, match="owner"):
        service.run_quotes(fake_study, uuid4(), 100, None, words, lambda: None)
    assert fake_study.factory.call_count == 0


def test_owned_preview_rebuilds_without_any_provider_or_reservation(
    sample: Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    original, _, words = sample
    owner = uuid4()
    now = original.report.generated_at
    monkeypatch.setattr(service, "datetime", Mock(now=Mock(return_value=now)))
    monkeypatch.setattr(
        service, "OWNER_SHA256", sha256(str(owner).encode()).hexdigest()
    )
    report_id = original.report.report_id
    raw = b"checked fixture snapshot"
    monkeypatch.setattr(
        saved_manifest, "REPORT_HASH", sha256(report_id.encode()).hexdigest()
    )
    monkeypatch.setattr(saved_manifest, "ORIGINAL", sha256(raw).hexdigest())
    monkeypatch.setattr(JointReportExport, "model_validate_json", lambda raw: original)
    use = next(
        u for u in original.descriptor.scope.use_versions if u.stream == "steam_reviews"
    )
    grant = Mock(
        stream=use.stream,
        original_use_version=use.version,
        storage=True,
        model_text=True,
        display=True,
        synthetic=False,
        expires_at=now + timedelta(days=1),
    )
    tx = Mock()
    ledger = tx.paired_followup
    ledger.history.return_value = Mock(owner=owner, report_id=report_id, stopped=True)
    policy = ledger.fixed_research_policy.return_value
    policy.model_plan.return_value.source_grants = (grant,)
    snapshot = tx.automatic_reports.read_active_snapshot.return_value
    snapshot.validate.return_value.report_json_bytes = raw
    study = Mock(factory=Mock(return_value=nullcontext(tx)))
    check = service.run_quotes(study, owner, 0, None, words, lambda: None)
    assert check["state"] == "preview" and check["next_ordinal"] == 100
    assert len(check["request_sha256"]) == 64
    ledger.history.assert_called_once_with(valley_review_manifest.NODES[0])
    tx.automatic_reports.read_active_snapshot.assert_called_once_with(
        report_id, shared_read=True
    )
    ledger.reserve.assert_not_called()
    study.client_factory.assert_not_called()
    grant.model_text = False
    with pytest.raises(ValueError, match="authority"):
        service.run_quotes(study, owner, 100, None, words, lambda: None)
    ledger.reserve.assert_not_called()
    study.client_factory.assert_not_called()


@pytest.mark.parametrize(
    "body",
    [
        {"experiment": "valley_quotes", "ordinal": "109", "passages": {}},
        {"experiment": "returned_quotes", "ordinal": "109"},
        {"experiment": "returned_quotes", "ordinal": "106", "passages": {}},
        {"experiment": "returned_quotes", "ordinal": "0", "confirmation": str(uuid4())},
        {"experiment": "followup", "ordinal": "100", "passages": {}},
        {
            "experiment": "valley_quotes",
            "ordinal": "0",
            "passages": {"a": {}, "b": {}, "c": {}},
        },
    ],
)
def test_quote_operation_rejects_cross_protocol_and_unbound_readings(body: Row) -> None:
    from starlette.requests import Request

    from game_market_intel.api import bff_http_common as http
    from game_market_intel.api import bff_quality_study as api

    encoded = json.dumps(body).encode()

    async def receive() -> Row:
        return {"type": "http.request", "body": encoded, "more_body": False}

    request = Request(
        {"type": "http", "method": "POST", "headers": []}, receive=receive
    )
    with pytest.raises(http.RejectedRequest):
        asyncio.run(
            api.quality_study_request(
                request, Mock(), Mock(), len(encoded), valley_quotes=True
            )
        )

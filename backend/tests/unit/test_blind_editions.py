"""Both arms must share the frozen originals, permissions and paid receipts."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_quality_study import StudyCommand
from game_market_intel.api.bff_study_reading import ReadingCommand
from game_market_intel.research_reports.quality_pair import blind_manifest as trial
from game_market_intel.research_reports.quality_pair import blind_trial, editions
from game_market_intel.research_reports.quality_pair.core import Answer, encoded, wire
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.research_reports.strategy_agents import _prompt
from game_market_intel.research_reports.strategy_semantic_artifact import semantic_input
from game_market_intel.research_reports.strategy_semantic_units import (
    DraftSynthesis,
    prepare_synthesis,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.services import blind_study
from game_market_intel.storage.postgresql.paired_report_ledger import FollowupLedger
from game_market_intel.storage.report_extension_snapshot import (
    StoredTranslationSnapshot,
)

if TYPE_CHECKING:
    from test_news_strategy_snapshot import saved_case
    from test_report_language_versions import artifact
    from test_strategy_core import NOW, bundle
    from test_strategy_semantic_units import draft, review
else:
    from tests.unit.test_news_strategy_snapshot import saved_case
    from tests.unit.test_report_language_versions import artifact
    from tests.unit.test_strategy_core import NOW, bundle
    from tests.unit.test_strategy_semantic_units import draft, review


def test_frozen_trial_and_limits() -> None:
    assert (
        trial.ROOT == "351dde0a57a799ab92d43ee32160001d86b7ee82ee3f07fd9b99b360b4165fec"
    )
    assert tuple(trial.BY_ORDINAL) == tuple(range(195, 209))
    assert tuple(trial.PREVIEWS) == (209, 210)
    assert len({n.operation for n in trial.NODES}) == 14
    assert (
        sum(n.reserve for n in trial.NODES) == trial.MAXIMUM_NANO_USD == 3_377_528_000
    )
    assert sum(n.reserve for n in trial.NODES if n.gate is None) == 2_409_448_000
    ledger = FollowupLedger(Mock(spec=Session), UUID(int=1), lambda: None)
    for n in trial.NODES:
        assert trial.BY_ORDINAL[n.ordinal] == (
            trial.HIKE if n.ordinal <= 200 else trial.CITIES
        )
        with patch.object(ledger, "_fixed_policy") as get_policy:
            assert ledger.policy_for_node(n) is get_policy.return_value
            get_policy.assert_called_once_with(39, POSTREVIEW_POLICY)
    for s in trial.SAMPLES:
        cfg = s.sample(s.claims + 6)
        assert (
            cfg.compare_quote_text
            and cfg.preserve_synthesis
            and cfg.bind_duplicate_readings
        )
        assert cfg.review_localized_quotes and cfg.review_localized_findings
        with pytest.raises(ValueError):
            s.sample(s.claims + 17)
    for ordinal in ("252", "253", "254", "255", "256", "257", "258", "259", "260"):
        command = StudyCommand.model_validate(
            dict(ordinal=ordinal, experiment="followup")
        )
        assert command.ordinal == ordinal
    with pytest.raises(ValidationError):
        StudyCommand.model_validate(dict(ordinal="261", experiment="followup"))


@pytest.mark.parametrize("ordinal", range(195, 211))
@pytest.mark.parametrize("arm", ["baseline", "candidate"])
def test_only_settled_language_slots_have_views(ordinal: int, arm: str) -> None:
    StudyCommand.model_validate(dict(ordinal=str(ordinal), experiment="followup"))
    cmd = dict(
        view="reading",
        ordinal=str(ordinal),
        arm=arm,
        language="en",
        confirmation="172ba3be-cce5-427f-bd53-2375fbb20a0d",
    )
    if ordinal in (198, 199, 200, 206, 207, 208):
        assert ReadingCommand.model_validate(cmd).ordinal == str(ordinal)
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate({**cmd, "view": "pdf"})
    else:
        with pytest.raises(ValidationError):
            ReadingCommand.model_validate(cmd)


def test_shared_draft_is_replayed_before_the_independent_votes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = bundle()
    proposed = draft()
    prepared = prepare_synthesis(proposed, source, now=NOW)
    decisions = review(prepared).model_dump(mode="json")
    assert len(decisions["decisions"]) >= 2
    decisions["decisions"][0]["status"] = "reject"
    first = wire(
        _prompt("strategy_synthesis", "v2"),
        encoded(semantic_input(source, now=NOW)),
        DraftSynthesis,
        trial.DRAFT.output_cap,
    )
    with pytest.raises(ValueError, match="input changed"):
        next(blind_trial._shared_draft(source, NOW))
    monkeypatch.setattr(trial, "CITIES", replace(trial.CITIES, first=first.fingerprint))
    stream = blind_trial._shared_draft(source, NOW)
    step = next(stream)
    assert step.ordinal == 201
    step = stream.send(
        Answer(first.fingerprint, "resp_shared", proposed.model_dump(mode="json"))
    )
    assert step.ordinal == 202
    with pytest.raises(StopIteration) as stop:
        stream.send(Answer(step.packet.fingerprint, "resp_review", decisions))
    common, allowed, lineage = stop.value.value
    assert common == prepared
    assert allowed == {row.finding_id for row in prepared.findings[1:]}
    assert lineage[0][:3] == [201, first.fingerprint, "resp_shared"]


def test_native_edition_requires_exact_settled_translation_receipts() -> None:
    case, _, receipt, _ = saved_case()
    owner = receipt.owner_user_id
    raw = case.canonical
    now = receipt.updated_at
    saved: dict[Any, Any] = {}
    pins = []
    for i, lang in enumerate(editions.LOCALE):
        binding = TranslationBinding.for_original(owner, raw, language=lang)
        version = artifact(raw, lang).model_copy(
            update=dict(attempt_id=UUID(int=i + 1), binding=binding, completed_at=now)
        )
        payload = version.artifact_bytes(owner=owner, canonical=raw)
        digest = sha256(payload).hexdigest()
        pins.append(digest)
        tr = (
            TranslationAttempt(
                attempt_id=version.attempt_id,
                binding=binding,
                created_at=now,
                updated_at=now,
            )
            .advance("dispatched", now=now)
            .advance("settled", now=now, settled_usd_nano=1)
            .advance("completed", now=now, artifact_sha256=digest)
        )
        saved[lang] = (
            StoredTranslationSnapshot.capture(
                payload, owner, receipt.report_id, lang, None
            ),
            tr,
        )
    frozen = replace(
        trial.HIKE, report=receipt.report_id, translations=(pins[0], pins[1], pins[2])
    )
    versions, seals = blind_study._versions(frozen, owner, raw, now, saved)
    assert list(versions) == list(seals) == list(editions.LOCALE)
    snap, ok = saved["en"]
    for fields in (
        dict(progress="settled"),
        dict(settled_usd_nano=None),
        dict(updated_at=now + timedelta(seconds=1)),
        dict(artifact_sha256="e" * 64),
    ):
        with pytest.raises(ValueError):
            blind_study._versions(
                frozen,
                owner,
                raw,
                now,
                {**saved, "en": (snap, ok.model_copy(update=fields))},
            )
    with pytest.raises(ValueError):
        blind_study._versions(frozen, UUID(int=6), raw, now, saved)
    with pytest.raises(ValueError):
        blind_study._versions(
            frozen, owner, raw, now, {k: v for k, v in saved.items() if k != "zh-TW"}
        )
    with pytest.raises(ValueError):
        blind_study._versions(
            frozen, owner, raw, now, {**saved, "zh-CN": saved["zh-TW"]}
        )

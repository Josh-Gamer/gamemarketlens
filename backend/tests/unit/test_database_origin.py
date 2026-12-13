"""No production data, owner login, provider lookup or experiment admission."""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock
from uuid import UUID

import pytest

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.quality_pair.coverage_manifest import (
    CoverageOriginal,
)
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from tools import database_origin as origin
from tools.database_archive import BATCH, CHECKS
from tools.database_diagnostics import Denied, Outcome, Role
from tools.database_plan import Purpose, digest, launch

if TYPE_CHECKING:
    from test_automatic_news_planning import news_policy
    from test_database_plan import manifest
    from test_news_strategy_snapshot import saved_case
    from test_report_language_versions import artifact
else:
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_database_plan import manifest
    from tests.unit.test_news_strategy_snapshot import saved_case
    from tests.unit.test_report_language_versions import artifact


def test_separate_pinned_owner_scope(tmp_path: Path) -> None:
    path = tmp_path / "proof.json"

    def pin(**extra: object) -> str:
        values = dict(
            manifest(),
            goal="GameMarketLens/Goal-3",
            purpose=Purpose.ORIGIN,
            batch_sha256=BATCH,
        )
        raw = json.dumps({**values, **extra}).encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    for change in (
        {"roles": [Role.OPERATOR]},
        {"roles": [Role.OWNER, Role.MIGRATION]},
        {"batch_sha256": digest("another pair")},
        {"goal": "GameMarketLens/Goal-2"},
        {"mutations": 1},
        {"provider_calls": 1},
    ):
        with pytest.raises(Denied):
            launch(path, pin(**change))
    target, authority = launch(path, pin())
    scope = authority.scope
    with pytest.raises(Denied):
        launch(path, pin(), prior=replace(scope, purpose=Purpose.ARCHIVE))
    for purpose, action in (
        (Purpose.ARCHIVE, "archive"),
        (Purpose.ORIGIN, "archive"),
        (Purpose.ORIGIN, "upgrade"),
        (Purpose.READ, "readback"),
    ):
        with pytest.raises(Denied):
            authority.issue(target, Role.OWNER, purpose, scope.valid_until, action)
    ticket = authority.issue(
        target, Role.OWNER, scope.purpose, scope.valid_until, "origin"
    )
    for invalid in (None, ((True,) * len(CHECKS),) * 2):
        with pytest.raises(Denied):
            authority.finish(ticket, Outcome.OK, inventory=invalid)
    incomplete = ((False,) + (True,) * (len(origin.ORIGIN_CHECKS) - 1),) * 2
    with pytest.raises(Denied):
        authority.finish(ticket, Outcome.OK, inventory=incomplete)
    authority.finish(ticket, Outcome.INCOMPLETE, inventory=incomplete)
    with pytest.raises(Denied):
        authority.finish(ticket, Outcome.INCOMPLETE, inventory=incomplete)


def test_disallow_incomplete_or_wrong_subject_before_export() -> None:
    db = AsyncMock()
    for role in (Role.OPERATOR, Role.MIGRATION):
        with pytest.raises(Denied):
            asyncio.run(origin.inspect_origin(db, role))
    db.execute.assert_not_called()
    for replies in ([], [(1,), (2,)]):
        db.execute.return_value.fetchall.return_value = replies
        with pytest.raises(Denied):
            asyncio.run(origin.inspect_origin(db, Role.OWNER))
    assert db.execute.await_count == 2
    assert all(c.args[0] == origin._ORIGINAL for c in db.execute.await_args_list)


def test_recover_saved_bytes_and_check_source_rights_independently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case, _, receipt, saved = saved_case()
    owner = receipt.owner_user_id
    monkeypatch.setattr(
        origin, "OWNER_SHA256", hashlib.sha256(str(owner).encode()).hexdigest()
    )
    raw = case.canonical
    parsed = JointReportExport.model_validate_json(raw)
    now = receipt.updated_at
    rows: list[tuple[object, ...]] = []
    hashes = []
    seals = {}
    for i, lang in enumerate(LOCALE):
        key = UUID(int=i + 1)
        binding = TranslationBinding.for_original(owner, raw, language=lang)
        item = artifact(raw, lang).model_copy(
            update=dict(attempt_id=key, binding=binding, completed_at=now)
        )
        payload = item.artifact_bytes(owner=owner, canonical=raw)
        hashes.append(hashlib.sha256(payload).hexdigest())
        seals[lang] = [str(key), hashes[-1]]
        rows.append((key, payload, binding.model_dump(mode="json")))
    analysis = saved.model_dump_json().encode()
    root = hashlib.sha256(raw).hexdigest()
    checksum = hashlib.sha256(analysis).hexdigest()
    spec = CoverageOriginal(
        report=receipt.report_id,
        title=parsed.report.research_object.title,
        app=1,
        original=root,
        first="0" * 64,
        translations=(hashes[0], hashes[1], hashes[2]),
        claims=len(parsed.report.report_claims),
        start=1,
        findings=len(saved.artifact.accepted),
        omitted=(),
        analysis=checksum,
        analysis_seal=digest(
            dict(
                original=root,
                strategy=checksum,
                run=str(receipt.run_id),
                translations=seals,
            )
        ),
    )
    policy = news_policy().model_dump_json().encode()
    data = (owner, raw, receipt.run_id, analysis, policy, True, now)

    def check(
        values: tuple[object, ...], editions: list[tuple[object, ...]]
    ) -> dict[str, bool]:
        flags = origin.assess(spec, values, editions)
        return dict(zip(origin.ORIGIN_CHECKS, flags, strict=True))

    good = check(data, rows[::-1])
    for field in (
        "saved_bytes",
        "three_original_bound_editions",
        "strategy_subject",
        "analysis_seal",
        "root_retention",
        "strategy_retention",
        "current_policy_enabled",
        "policy_covers_owner",
    ):
        assert good[field]
    for broken in (rows[:-1], [rows[0], rows[0], rows[2]], rows + [rows[0]]):
        flags = check(data, broken)
        assert not flags["three_original_bound_editions"]
        assert not flags["analysis_seal"]
    for idx, corrupt in ((0, UUID(int=0)), (1, raw + b"!"), (3, analysis + b"!")):
        with pytest.raises(Denied):
            check((*data[:idx], corrupt, *data[idx + 1 :]), rows)
    closed = check((*data[:5], False, now), rows)
    assert closed["analysis_seal"] and not closed["current_root_evidence"]
    assert not closed["policy_covers_owner"]
    assert not closed["all_cited_root_facts_eligible"]
    early = check((*data[:6], now - timedelta(days=2)), rows)
    assert not early["strategy_retention"] and not early["noncommercial_projection"]
    assert not early["three_original_bound_editions"]

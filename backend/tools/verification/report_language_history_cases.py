"""Bounded pagination, actual duplicate clicks and deletion on synthetic SQL."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    TranslationExecutionFailed,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from tools.verification.report_translation_execution_cases import Wire


class MissingUnit(Wire):
    def create(self, **request):
        result = super().create(**request)
        content = result["output"][0]["content"][0]
        parsed = json.loads(content["text"])
        assert parsed["translations"]
        parsed["translations"].pop()
        content["text"] = json.dumps(parsed)
        return result


def verify(resources, prepared):
    admin, _, _, _, _, _, owners = resources
    proofs, service, factory, _, policy = prepared
    owner = owners[0]
    report_id = "report-" + digest(str(UUID(int=3812)))[:12]
    wire = Wire(admin)
    with authorization_scope(proofs[0]):
        view = service.execute(
            owner, report_id, client=wire, language="zh-CN", mode="add"
        )
        revisions = [view.saved.attempt_id]
        for _ in range(22):
            view = service.execute(
                owner,
                report_id,
                client=wire,
                language="zh-CN",
                mode="retranslate",
                prior_attempt=view.attempt.attempt_id,
            )
            revisions.append(view.saved.attempt_id)
        with factory(owner) as uow:
            first = uow.report_translation.revisions(report_id, "zh-CN")
            assert len(first) == 21
            second = uow.report_translation.revisions(
                report_id, "zh-CN", before=first[19].revision_id
            )
            assert len(second) == 3
            assert [r.revision_id for r in (*first[:20], *second)] == revisions[::-1]
            for invalid in (uuid4(), first[0].revision_id):
                try:
                    uow.report_translation.revisions(report_id, "zh-TW", before=invalid)
                except ResearchCostUnavailable:
                    pass
                else:
                    raise AssertionError("A foreign-language cursor was accepted.")
        for revision in (revisions[0], revisions[-1]):
            assert (
                service.read_language(
                    owner, report_id, "zh-CN", revision=revision
                ).saved.attempt_id
                == revision
            )
        assert len(wire.requests) == 23

    binding = TranslationBinding.for_original(owner, view.original, language="zh-CN")

    def command(attempt, action, *, mode=None, prior=None):
        with authorization_scope(proofs[0]), factory(owner) as uow:
            result = uow.report_translation.command(
                report_id,
                attempt,
                action,
                binding=binding,
                policy=policy,
                language="zh-CN",
                mode=mode,
                prior_attempt=prior,
            )
            uow.commit()
        return result.receipt

    barrier = Barrier(2, timeout=5)

    def race(attempt):
        barrier.wait()
        try:
            return command(
                attempt, "reserve", mode="retranslate", prior=view.attempt.attempt_id
            )
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        candidates = list(pool.map(race, (uuid4(), uuid4())))
    (winner,) = [row for row in candidates if row is not None]
    failure = command(winner.attempt_id, "fail")
    assert failure.progress == "failed_before_dispatch"
    missing = MissingUnit(admin)
    with authorization_scope(proofs[0]):
        try:
            service.execute(
                owner,
                report_id,
                client=missing,
                language="zh-CN",
                mode="retry",
                prior_attempt=failure.attempt_id,
            )
        except TranslationExecutionFailed as error:
            assert error.attempt.progress == "failed_after_settlement"
            assert error.attempt.settled_usd_nano > 0
        else:
            raise AssertionError(
                "A missing reader unit replaced the saved translation."
            )
        assert len(missing.requests) == 1
        current = service.read_language(owner, report_id, "zh-CN")
        assert current.saved == view.saved
        with factory(owner) as uow:
            uow.automatic_reports.stage_user_delete(report_id, datetime.now(UTC))
            uow.commit()
        try:
            service.read_language(owner, report_id, "zh-CN")
        except PersistenceNotFoundError:
            pass
        else:
            raise AssertionError("A deleted report retained a readable revision.")
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_artifacts "
                    "WHERE report_id=:r"
                ),
                {"r": report_id},
            )
            == 0
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_attempts "
                    "WHERE report_id=:r"
                ),
                {"r": report_id},
            )
            == 25
        )
    print(
        "Language history: 23 revisions, bounded complete pagination, invalid cursors, "
        "one concurrent winner, missing-unit rejection, old-version retention and "
        "all-revision retirement with attempt history preserved PASS",
        flush=True,
    )

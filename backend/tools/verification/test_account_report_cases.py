"""Capacity exemption, bounded pages and revocation on synthetic PostgreSQL."""

from datetime import UTC, datetime

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_session_scenarios import rejected
from tools.verification.test_account_races import verify_policy_races

OPERATION = "research_report_igdb_game_profile_run"


def verify(resources, proofs, configure):
    admin, runtime, _, _, _, _, owners = resources
    service = OwnedAutomaticReportHistoryService(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        ),
        clock=lambda: datetime.now(UTC),
    )

    def metering():
        return {
            key: value
            for key, value in snapshot_data(admin).items()
            if key.startswith(("research_cost", "joint_source"))
        }

    def originals():
        with admin.connect() as connection:
            return tuple(
                connection.execute(
                    text(
                        "SELECT report_id,artifact_kind,sha256,content "
                        "FROM gmi.automatic_report_artifacts "
                        "WHERE owner_user_id=:owner ORDER BY report_id,artifact_kind"
                    ),
                    {"owner": owners[0]},
                )
            )

    before_metering, before_originals = metering(), originals()
    with authorization_scope(proofs[0]):
        initial = service.capacity(owners[0])
        assert initial.active_count == 5 and initial.limit is None
        for index in range(7):
            request = pg._report_request(OPERATION, f"report-f028{index:08x}")
            assert service.publish(owners[0], request).outcome == "created"
        assert service.capacity(owners[0]).active_count == 12
        service.require_capacity(owners[0])
        pages = []
        cursor = None
        for _ in range(3):
            page = service.page(owners[0], cursor)
            assert page.capacity.active_count == 12
            assert page.capacity.limit is None
            pages.append(page)
            cursor = page.next_cursor
        assert [len(page.reports) for page in pages] == [5, 5, 2]
        assert cursor is None
        reports = tuple(report for page in pages for report in page.reports)
        assert len({report.report_id for report in reports}) == 12
        ordered = sorted(reports, key=lambda report: report.report_id)
        ordered.sort(key=lambda report: report.saved_at, reverse=True)
        assert tuple(ordered) == reports
        for report in reports:
            assert service.read(owners[0], report.report_id).report == report
        replay = service.publish(
            owners[0], pg._report_request(OPERATION, "report-f02800000000")
        )
        assert replay.outcome == "replayed"
        # A cursor is an ordering position, not a dependency on a surviving row.
        bookmark = pages[0].next_cursor
        assert bookmark is not None
        assert service.delete(owners[0], bookmark.report_id).outcome == "deleted"
        after_delete = service.page(owners[0], bookmark)
        assert after_delete.reports == pages[1].reports

    assert all(row in originals() for row in before_originals)
    assert metering() == before_metering
    assert configure("revoke", 1, 0)["enabled"] is False
    with authorization_scope(proofs[0]):
        capacity = service.capacity(owners[0])
        assert capacity.active_count == 11 and capacity.limit == 5
        assert not capacity.can_create
        assert len(service.page(owners[0]).reports) == 5
        rejected(
            lambda: service.require_capacity(owners[0]),
            (AutomaticReportCapacityFullError,),
        )
        rejected(
            lambda: service.publish(
                owners[0], pg._report_request(OPERATION, "report-f028ffffffff")
            ),
            (AutomaticReportCapacityFullError,),
        )
        # Revocation does not invalidate a previously committed replay or delete.
        revoked_replay = service.publish(
            owners[0], pg._report_request(OPERATION, "report-f02800000000")
        )
        assert revoked_replay.outcome == "replayed"
        assert service.delete(owners[0], "report-f02800000000").outcome == "deleted"
    assert configure("grant", 1, 0)["enabled"] is True

    # Revoked B follows the same ordinary public capacity policy.
    assert configure("revoke", 2, 1)["enabled"] is False
    with authorization_scope(proofs[1]):
        assert service.capacity(owners[1]).active_count == 1
        assert service.capacity(owners[1]).limit == 5
        original_b = service.page(owners[1]).reports[0]
        for index in range(4):
            saved = service.publish(
                owners[1], pg._report_request(OPERATION, f"report-f029{index:08x}")
            )
            assert saved.outcome == "created"
        rejected(
            lambda: service.require_capacity(owners[1]),
            (AutomaticReportCapacityFullError,),
        )
        rejected(
            lambda: service.publish(
                owners[1], pg._report_request(OPERATION, "report-f029ffffffff")
            ),
            (AutomaticReportCapacityFullError,),
        )
        page = service.page(owners[1])
        assert page.next_cursor is None and len(page.reports) == 5
        assert original_b in page.reports
        assert {report.report_id for report in page.reports} == {
            original_b.report_id,
            *(f"report-f029{index:08x}" for index in range(4)),
        }
        rejected(
            lambda: service.read(owners[1], "report-f02800000006"),
            (PersistenceNotFoundError,),
        )
    verify_policy_races(resources, proofs)
    assert metering() == before_metering
    print(
        "Twelve saved reports and policy races, 5/5/2 ordered pages, "
        "unchanged originals/metering, "
        "deleted cursor, replay, revoked-access preservation, ordinary five-limit "
        "and cross-owner isolation passed.",
        flush=True,
    )

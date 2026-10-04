"""Real SQL language transitions with synthetic reports and model responses."""

from unittest.mock import patch
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.report_translation_record import (
    TranslationBinding,
)
from game_market_intel.services.owned_report_translation import (
    OwnedReportTranslationService,
    TranslationExecutionFailed,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue
from tools.verification.report_translation_execution_cases import Wire


def prepare(resources):
    admin, runtime, _, _, _, _, owners = resources
    gateway = gateway_for(resources, NEW, absent_first=False)
    proofs = []
    for index, owner in enumerate(owners):
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                {"o": owner},
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            request, signed = issue(
                runtime, owner, identity, 931 + index, V2, revalidate=gateway.ensure
            )
        proofs.append(
            BusinessSessionAuthorization(
                owner,
                signed.session_id,
                request.session_token_hash,
                signed.absolute_expires_at,
                V2,
                signed.idle_expires_at,
            )
        )

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    service = OwnedReportTranslationService(factory)
    report_id = "report-" + digest(str(UUID(int=3811)))[:12]
    with admin.connect() as c:
        base = ResearchCostPolicy.model_validate(
            c.scalar(text("SELECT policy FROM gmi.research_cost_control"))
        )
    assert base.synthetic
    policy = ResearchCostPolicy.model_validate(
        {
            **base.model_dump(mode="json"),
            "version": base.version + ".translation-v1",
            "translation_output": 32768 if base.model == "gpt-6-luna" else 512,
        }
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            {"p": policy.model_dump_json()},
        )
    with authorization_scope(proofs[0]):
        initial = service.read(owners[0], report_id)
        assert initial.attempt is None
        wire = Wire(admin)
        saved = service.execute(owners[0], report_id, client=wire)
        assert saved.saved is not None and len(wire.requests) == 1
        assert saved.saved.presentation.coverage == "complete"
    return proofs, service, factory, saved, policy


def verify(resources, prepared):
    admin, runtime, _, _, receiver, checker, owners = resources
    proofs, service, factory, legacy, policy = prepared
    owner, report_id = owners[0], legacy.report.report.report_id

    def inventory():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT owner_user_id,report_id,lifecycle_state "
                        "FROM gmi.automatic_reports "
                        "ORDER BY owner_user_id,report_id"
                    )
                ).all()
            )

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control"
                    )
                ).one()
            )

    def read(language, revision=None):
        with authorization_scope(proofs[0]):
            return service.read_language(owner, report_id, language, revision=revision)

    wire = Wire(admin)
    initial_inventory, initial_counters = inventory(), counters()
    assert read("zh-CN").saved == legacy.saved
    assert read("en").saved is None and read("zh-TW").saved is None
    with authorization_scope(proofs[0]):
        second = service.execute(
            owner,
            report_id,
            client=wire,
            language="zh-CN",
            mode="retranslate",
            prior_attempt=legacy.attempt.attempt_id,
        )
        assert second.saved.attempt_id != legacy.saved.attempt_id
        assert second.original == legacy.original
        assert read("zh-CN", legacy.saved.attempt_id).saved == legacy.saved
        # A successful complete translation requires retranslate, not retry.
        try:
            service.execute(
                owner,
                report_id,
                client=wire,
                language="zh-CN",
                mode="retry",
                prior_attempt=second.attempt.attempt_id,
            )
        except ResearchCostUnavailable:
            pass
        else:
            raise AssertionError("Complete translation admitted a retry action.")
        assert len(wire.requests) == 1
        broken = Wire(admin, "correspondence")
        try:
            service.execute(
                owner,
                report_id,
                client=broken,
                language="zh-CN",
                mode="retranslate",
                prior_attempt=second.attempt.attempt_id,
            )
        except TranslationExecutionFailed as error:
            failed = error.attempt
        else:
            raise AssertionError("Altered number was published.")
        assert failed.progress == "failed_after_settlement"
        assert len(broken.requests) == 1 and failed.settled_usd_nano > 0
        held = read("zh-CN")
        assert held.saved == second.saved and held.attempt == failed
        third = service.execute(
            owner,
            report_id,
            client=wire,
            language="zh-CN",
            mode="retry",
            prior_attempt=failed.attempt_id,
        )
        for language in ("en", "zh-TW"):
            result = service.execute(
                owner, report_id, client=wire, language=language, mode="add"
            )
            assert result.saved.binding.language == language
            assert result.original == legacy.original
            assert result.report.reader_language == language

    # Each read/reopen/history selection is model-free and report-slot neutral.
    before_reads = counters()
    for language in ("en", "zh-CN", "zh-TW"):
        assert read(language).saved.presentation.coverage == "complete"
    with authorization_scope(proofs[0]), factory(owner) as uow:
        history = uow.report_translation.revisions(report_id, "zh-CN")
        assert [row.revision_id for row in history] == [
            third.saved.attempt_id,
            second.saved.attempt_id,
            legacy.saved.attempt_id,
        ]
        page = uow.report_translation.revisions(
            report_id, "zh-CN", before=second.saved.attempt_id
        )
        assert [row.revision_id for row in page] == [legacy.saved.attempt_id]
    assert counters() == before_reads and len(wire.requests) == 4
    assert inventory() == initial_inventory
    assert counters()[0] > initial_counters[0]

    binding = TranslationBinding.for_original(owner, legacy.original, language="zh-CN")

    def command(attempt, action, *, prior=None, mode=None, language="zh-CN"):
        with authorization_scope(proofs[0]), factory(owner) as uow:
            result = uow.report_translation.command(
                report_id,
                attempt,
                action,
                binding=binding,
                policy=policy,
                prior_attempt=prior,
                language=language,
                mode=mode,
            )
            uow.commit()
        return result.receipt

    reserved = uuid4()
    command(reserved, "reserve", prior=third.attempt.attempt_id, mode="retranslate")
    count = counters()
    with authorization_scope(proofs[0]):
        try:
            service.execute(
                owner,
                report_id,
                client=wire,
                language="zh-TW",
                mode="retranslate",
                prior_attempt=read("zh-TW").attempt.attempt_id,
            )
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("A concurrent language bypassed the report lock.")
    assert counters() == count and len(wire.requests) == 4
    assert read("zh-CN").saved == third.saved
    command(reserved, "dispatch")
    uncertain = command(reserved, "fail")
    assert uncertain.progress == "uncertain"
    assert counters() == count
    with authorization_scope(proofs[0]):
        try:
            service.execute(
                owner,
                report_id,
                client=wire,
                language="zh-CN",
                mode="retry",
                prior_attempt=uncertain.attempt_id,
            )
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Unknown dispatch granted an automatic retry.")
    assert read("zh-CN").saved == third.saved and len(wire.requests) == 4

    # Other owners cannot borrow saved content or its revision identifiers.
    with authorization_scope(proofs[1]), factory(owners[1]) as uow:
        rows = uow._session.execute(
            text("SELECT gmi.read_report_translation_version(:o,:r,'zh-CN',:v)"),
            {"o": owner, "r": report_id, "v": third.saved.attempt_id},
        ).scalar_one()
        assert rows is None
    for engine in (
        runtime.auth_engine,
        runtime.pre_auth_engine,
        runtime.operator_engine,
        receiver,
        checker,
    ):
        with engine.connect() as c:
            try:
                c.execute(
                    text(
                        "SELECT gmi.list_report_translation_revisions"
                        "(:o,:r,'zh-CN',NULL)"
                    ),
                    {"o": owner, "r": report_id},
                )
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
            else:
                raise AssertionError("An unrelated principal read language revisions.")
    assert inventory() == initial_inventory
    print(
        "Language versions: legacy retention, three languages, explicit retranslation, "
        "failed replacement, retry, history, owner separation, concurrent/unknown hold "
        "and unchanged report slots PASS",
        flush=True,
    )

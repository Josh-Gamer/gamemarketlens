"""Restricted translation transitions and preserved research on real task PostgreSQL."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import UUID, uuid4

from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_contract import digest
from game_market_intel.research_reports.joint_publication import (
    joint_run_metadata,
    normalize_joint_publication,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue
from tools.verification.publication_fixtures import canonical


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
    originals = []
    for sequence in range(1, 5):
        run_id = UUID(int=3810 + sequence)
        if sequence in (1, 3):
            path = Path(__file__).resolve().parents[3]
            raw = json.loads(
                (path / "frontend/src/test/reader-unselected.json").read_bytes()
            )
        else:
            raw = json.loads(canonical("bilingual-no-image"))
        raw["descriptor"]["report_language"] = "zh-CN"
        raw["report"]["report_id"] = "report-" + digest(str(run_id))[:12]
        original = JointReportExport.model_validate_json(json.dumps(raw))
        request = AutomaticReportHistorySaveRequest(
            operation=original.descriptor.operation,
            rendered_markdown=original.markdown,
            json_export=original,
            run_metadata=joint_run_metadata(original),
            operation_metadata=JointOperationMetadata(
                run_id=run_id,
                manifest_id=UUID(int=171),
                scope_sha256=original.descriptor.scope.sha256,
            ),
            regeneration_descriptor=original.descriptor,
        )
        candidate = normalize_joint_publication(request)
        row = pg._report_projection(candidate, owners[0], datetime.now(UTC))
        with admin.begin() as c:
            c.execute(insert(AutomaticReportRow.__table__).values(**row))
            for kind, media, content in (
                ("json", "application/json", candidate.report_json_bytes),
                (
                    "markdown",
                    "text/markdown; charset=utf-8",
                    candidate.report_markdown_bytes,
                ),
            ):
                c.execute(
                    insert(AutomaticReportArtifactRow.__table__).values(
                        owner_user_id=owners[0],
                        report_id=candidate.report_id,
                        artifact_kind=kind,
                        media_type=media,
                        content=content,
                        byte_count=len(content),
                        sha256=hashlib.sha256(content).hexdigest(),
                        created_at=row["saved_at"],
                    )
                )
        originals.append(candidate.report_json_bytes)
    return proofs, originals


def verify(resources, prepared):
    admin, runtime, _, _, receiver, checker, owners = resources
    proofs, originals = prepared
    owner = owners[0]
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )
    with admin.connect() as c:
        base = ResearchCostPolicy.model_validate(
            c.scalar(text("SELECT policy FROM gmi.research_cost_control"))
        )
    document = base.model_dump(mode="json")
    document.update(
        version=base.version + ".translation-v1",
        translation_output=32768 if base.model == "gpt-6-luna" else 512,
    )
    policy = ResearchCostPolicy.model_validate(document)
    assert policy.synthetic

    def configure(enabled):
        with runtime.operator_engine.begin() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT gmi.configure_report_translation(CAST(:p AS jsonb),:e)"
                    ),
                    {"p": policy.model_dump_json(), "e": enabled},
                )
                is True
            )

    def counters():
        with admin.connect() as c:
            return tuple(
                c.execute(
                    text(
                        "SELECT spent_units,held_units,active_count "
                        "FROM gmi.research_cost_control WHERE singleton=1"
                    )
                ).one()
            )

    def command(binding, attempt, action, *, prior=None, amount=None, payload=None):
        with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
            result = uow.report_translation.command(
                binding.report_id,
                attempt,
                action,
                binding=binding,
                policy=policy,
                prior_attempt=prior,
                amount=amount,
                payload=payload,
            )
            assert result is not None
            uow.commit()
        return result.receipt

    def rejected(binding, attempt, action, **kwargs):
        before = counters()
        try:
            command(binding, attempt, action, **kwargs)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001", type(error.orig).__name__
        else:
            raise AssertionError("Rejected translation transition was admitted.")
        assert counters() == before

    def artifact(binding, attempt, original):
        version = "joint-report-translation-v1"
        value = binding.require_original(owner, original, version=version)
        units = translation_sources(
            value.report.structured_facts,
            value.report.report_claims,
            value.critic_evidence,
            version=version,
        )
        missing = tuple(unit.unit_id for unit in units if not unit.model_eligible)
        return SavedReportTranslation(
            binding=binding,
            attempt_id=attempt,
            completed_at=datetime.now(UTC),
            model=policy.model,
            policy_version=policy.version,
            presentation=JointReportPresentation(
                version=version,
                language=binding.language,
                translations=tuple(
                    ReportTranslation(
                        unit_id=unit.unit_id,
                        original_sha256=unit.sha256,
                        text="合成译文：" + unit.original,
                    )
                    for unit in units
                    if unit.model_eligible
                ),
                untranslated_unit_ids=missing,
                coverage="partial" if missing else "complete",
            ),
        ).artifact_bytes(owner=owner, canonical=original)

    # Read and direct write authority cannot be borrowed from another capability.
    for engine in (runtime.authenticated_engine, receiver, checker):
        with engine.begin() as c:
            try:
                c.execute(text("SELECT content FROM gmi.report_translation_artifacts"))
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501"
                c.rollback()
            else:
                raise AssertionError("Direct private translation read was admitted.")
    first = TranslationBinding.for_original(
        owner, originals[0], version="joint-report-translation-v1"
    )
    with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
        assert uow.report_translation.command(first.report_id, None, "inspect") is None
        assert (
            uow.report_translation.read(
                first, originals[0], version="joint-report-translation-v1"
            )
            is None
        )
    configure(False)
    rejected(first, uuid4(), "reserve")
    configure(True)
    rejected(first, uuid4(), "reserve")  # The research kill switch remains closed.
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET enabled=true"))
    initial = counters()
    reserve = policy.reserve("translation")
    attempt = uuid4()
    assert command(first, attempt, "reserve").progress == "reserved"
    assert counters() == (initial[0], initial[1] + reserve, initial[2] + 1)
    rejected(first, uuid4(), "reserve")
    configure(False)
    rejected(first, attempt, "dispatch")
    configure(True)
    assert command(first, attempt, "dispatch").progress == "dispatched"
    rejected(first, attempt, "dispatch")
    assert command(first, attempt, "settle", amount=11).settled_usd_nano == 11
    assert command(first, attempt, "settle", amount=11).settled_usd_nano == 11
    rejected(first, attempt, "settle", amount=12)
    assert counters() == (initial[0] + 11, initial[1], initial[2] + 1)
    data = artifact(first, attempt, originals[0])
    receipt = command(first, attempt, "complete", payload=data)
    assert (
        receipt.progress == "completed"
        and receipt.artifact_sha256 == hashlib.sha256(data).hexdigest()
    )
    assert counters() == (initial[0] + 11, initial[1], initial[2])
    assert command(first, attempt, "fail") == receipt
    rejected(first, uuid4(), "reserve", prior=attempt)
    configure(False)
    with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
        observed = uow.report_translation.command(first.report_id, None, "inspect")
        assert observed is not None and observed.receipt == receipt
        saved = uow.report_translation.read(
            first, originals[0], version="joint-report-translation-v1"
        )
        assert (
            saved is not None
            and saved.artifact_bytes(owner=owner, canonical=originals[0]) == data
        )
        assert (
            uow.automatic_reports.read_active(first.report_id).report_json_bytes
            == originals[0]
        )
    from game_market_intel.research_reports.report_language import (
        missing_reader_translations,
    )
    from game_market_intel.services.owned_report_translation import (
        OwnedReportTranslationService,
    )

    service = OwnedReportTranslationService(
        lambda target: factory(owner_user_id=target)
    )
    with authorization_scope(proofs[0]):
        reopened = service.read(owner, first.report_id)
        assert reopened.original == originals[0] and reopened.saved == saved
        assert reopened.report.presentation.version == "joint-report-translation-v1"
        assert missing_reader_translations(
            reopened.report.presentation,
            reopened.report.report.structured_facts,
            reopened.report.report.report_claims,
            reopened.report.critic_evidence,
        )
    configure(True)
    with authorization_scope(proofs[1]), factory(owner_user_id=owners[1]) as uow:
        try:
            uow.report_translation.command(first.report_id, None, "inspect")
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Another owner's translation receipt was returned.")

    # The real existing report-retirement command removes translated prose atomically.
    with authorization_scope(proofs[0]), factory(owner_user_id=owner) as uow:
        uow.automatic_reports.stage_user_delete(first.report_id, datetime.now(UTC))
        uow.commit()
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.report_translation_artifacts "
                    "WHERE report_id=:r"
                ),
                {"r": first.report_id},
            )
            == 0
        )
        assert (
            c.scalar(
                text(
                    "SELECT progress FROM gmi.report_translation_attempts "
                    "WHERE attempt_id=:a"
                ),
                {"a": attempt},
            )
            == "completed"
        )
    rejected(first, uuid4(), "reserve", prior=attempt)
    from tools.verification.report_translation_execution_cases import verify_execution

    verify_execution(resources, proofs[0], originals[2:])
    from tools.verification.report_translation_lifecycle_cases import verify_lifecycle

    verify_lifecycle(resources, proofs[1], originals[2:])
    assert counters()[1:] == initial[1:]
    initial = (counters()[0] - 11, initial[1], initial[2])

    # Known failures require a new explicit attempt tied to the exact last failure.
    second = TranslationBinding.for_original(owner, originals[1])
    attempt = uuid4()
    command(second, attempt, "reserve")
    known = command(second, attempt, "fail")
    assert known.progress == "failed_before_dispatch" and known.allows_explicit_retry
    rejected(second, uuid4(), "reserve")
    rejected(second, uuid4(), "reserve", prior=uuid4())
    from tools.verification.report_translation_recovery_cases import (
        reject_recovery,
        verify_recovery,
    )

    known = verify_recovery(
        resources, second, known, command, rejected, counters, configure
    )
    attempt = known.attempt_id
    initial = (initial[0] + 13, initial[1], initial[2])
    barrier = Barrier(2, timeout=5)
    attempts = (uuid4(), uuid4())

    def race(candidate):
        barrier.wait()
        try:
            return command(second, candidate, "reserve", prior=attempt)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(race, attempts))
    (won,) = [value for value in results if value is not None]
    assert counters()[2] == initial[2] + 1
    command(second, won.attempt_id, "dispatch")
    command(second, won.attempt_id, "settle", amount=7)
    known = command(second, won.attempt_id, "fail")
    assert known.progress == "failed_after_settlement" and known.settled_usd_nano == 7
    unknown_id = uuid4()
    command(second, unknown_id, "reserve", prior=known.attempt_id)
    command(second, unknown_id, "dispatch")
    unknown = command(second, unknown_id, "fail")
    assert unknown.progress == "uncertain" and not unknown.allows_explicit_retry
    assert unknown.settled_usd_nano is None
    assert counters() == (initial[0] + 18, initial[1] + reserve, initial[2] + 1)
    assert command(second, unknown_id, "fail") == unknown
    rejected(second, uuid4(), "reserve", prior=unknown_id)
    configure(False)
    reject_recovery(runtime.operator_engine, unknown)
    assert counters() == (initial[0] + 18, initial[1] + reserve, initial[2] + 1)
    configure(True)
    print(
        "Translation PG: kill switch, one winner, one dispatch, known settlement, "
        "immutable artifact, exact originals, deletion, explicit retry "
        "and unknown fence PASS",
        flush=True,
    )

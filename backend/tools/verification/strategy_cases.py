"""Restricted PostgreSQL, immutable originals and durable two-role execution."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import UUID, uuid4

from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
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
from game_market_intel.research_reports.strategy_inputs import StrategySourceGrant
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.services.owned_strategy import (
    OwnedStrategyService,
    StrategyExecutionFailed,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.research_trial_configuration import (
    NativeArmDocument,
    arm_research_trial,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.password_revalidation_cases import issue
from tools.verification.strategy_fixtures import originals, request_for
from tools.verification.strategy_wire import Wire


def prepare(
    resources,
    *,
    root_cost=None,
    cost_configure=configure_synthetic_cost,
    source_request_limit=10,
    source_byte_limit=1048576,
    discovery_wikidata=False,
    source_streams=None,
):
    admin, runtime, _, _, _, _, owners = resources
    owner = owners[0]
    now = datetime.now(UTC)
    cost = ResearchCostPolicy(
        version="strategic-core-synthetic-v1",
        model="synthetic-model",
        currency="USD",
        unit="usd_nano",
        synthetic=True,
        bound_method="responses-full-context-v1",
        input_ceiling=4096,
        extraction_output=512,
        synthesis_output=512,
        request_bytes=1048576,
        input_rate=4,
        cached_input_rate=1,
        output_rate=2,
        service_tier="default",
        source_policy="existing-free-sources-v1",
    )
    streams = source_streams or (
        ("igdb", "wikidata", "itad") if discovery_wikidata else ("igdb", "itad")
    )
    providers = tuple(
        dict.fromkeys(
            "steam" if stream.startswith("steam_") else stream for stream in streams
        )
    )
    document = NativeArmDocument.model_validate_json(
        json.dumps(
            {
                "trial_id": str(uuid4()),
                "owner_user_id": str(owner),
                "use_versions": [
                    dict(
                        stream=stream,
                        version="synthetic:strategy",
                        storage=True,
                        model_text=True,
                        model_metrics=True,
                        display=True,
                        export=True,
                    )
                    for stream in streams
                ],
                "sources": [
                    dict(
                        provider=provider,
                        account_reference="not_applicable"
                        if provider in {"wikidata", "steam"}
                        else "synthetic:" + provider,
                        permission_snapshot=dict(
                            entitlement="public_no_account"
                            if provider in {"wikidata", "steam"}
                            else "free_allowance",
                            plan="not_applicable"
                            if provider in {"wikidata", "steam"}
                            else "synthetic:free",
                            approval_reference="synthetic:strategy",
                            incremental_spend_ceiling=0,
                            overage_exposure=False,
                            use_versions={
                                stream: "synthetic:strategy"
                                for stream in streams
                                if ("steam" if stream.startswith("steam_") else stream)
                                == provider
                            },
                        ),
                        request_limit=source_request_limit,
                        byte_limit=source_byte_limit,
                    )
                    for provider in providers
                ],
            }
        )
    )
    selected_root = root_cost if root_cost is not None else cost
    if root_cost is not None and not root_cost.synthetic:
        value = root_cost.model_dump()
        value.update(
            version="strategic-core-gpt6-v2"
            if root_cost.bound_method == "responses-max-input-v1"
            else "strategic-core-gpt6-v1",
            extraction_output=16384,
            synthesis_output=8192,
            request_bytes=1048576,
        )
        cost = ResearchCostPolicy.model_validate(value)
    with Session(runtime.operator_engine) as session:
        cost_configure(
            session, selected_root, limit=1000000, concurrent=2, enabled=False
        )
        for account in owners:
            cost_configure(
                session,
                selected_root,
                limit=1000000,
                concurrent=2,
                enabled=False,
                owner=account,
                owner_limit=1000000,
                owner_concurrent=1,
                eligible=False,
            )
        arm_research_trial(session, document)
        session.commit()
    end = now - timedelta(seconds=1)
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_trials SET starts_at=:s,ends_at=:e,"
                "retention_until=:r "
                "WHERE trial_id=:t"
            ),
            dict(
                s=end - timedelta(days=1),
                e=end,
                r=end + timedelta(days=7),
                t=document.trial_id,
            ),
        )
    with runtime.operator_engine.begin() as c:
        for account in owners:
            assert (
                c.scalar(
                    text("SELECT gmi.configure_private_research('grant',:t,:o)"),
                    dict(t=document.trial_id, o=account),
                )["outcome"]
                == "authorized"
            )
    plan = StrategyPlan(
        owner_user_id=owner,
        authorization_reference="original-fictional-strategy",
        expires_at=now + timedelta(hours=1),
        cost=cost,
        source_grants=tuple(
            StrategySourceGrant(
                stream=stream,
                original_use_version="synthetic:use-v1",
                authorization_reference="original-fictional-strategy",
                model_text=True,
                model_metrics=True,
                display=True,
                export=True,
                storage=True,
                synthetic=cost.synthetic,
                expires_at=now + timedelta(hours=1),
            )
            for stream in (source_streams or ("igdb", "itad"))
        ),
    )
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
                dict(o=owner, p=plan.model_dump_json()),
            )
            is True
        )
    gateway = gateway_for(resources, NEW, absent_first=False)
    proofs = []
    for index, account in enumerate(owners):
        with admin.begin() as c:
            identity = c.scalar(
                text(
                    "UPDATE gmi.external_identities SET subject=:s WHERE user_id=:o "
                    "RETURNING external_identity_id"
                ),
                dict(s="auth0|independent-" + str(931 + index), o=account),
            )
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            request, signed = issue(
                runtime, account, identity, 931 + index, V2, revalidate=gateway.ensure
            )
        proofs.append(
            BusinessSessionAuthorization(
                account,
                signed.session_id,
                request.session_token_hash,
                signed.absolute_expires_at,
                V2,
                signed.idle_expires_at,
            )
        )
    retained = []
    for index, raw in enumerate(originals(now)):
        original = JointReportExport.model_validate_json(raw)
        candidate = normalize_joint_publication(
            AutomaticReportHistorySaveRequest(
                operation=original.descriptor.operation,
                rendered_markdown=original.markdown,
                json_export=original,
                run_metadata=joint_run_metadata(original),
                operation_metadata=JointOperationMetadata(
                    run_id=UUID(int=4300 + index),
                    manifest_id=UUID(int=171),
                    scope_sha256=original.descriptor.scope.sha256,
                ),
                regeneration_descriptor=original.descriptor,
            )
        )
        row = pg._report_projection(candidate, owner, now)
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
                        owner_user_id=owner,
                        report_id=candidate.report_id,
                        artifact_kind=kind,
                        media_type=media,
                        content=content,
                        byte_count=len(content),
                        sha256=hashlib.sha256(content).hexdigest(),
                        created_at=now,
                    )
                )
        retained.append(candidate.report_json_bytes)
    return proofs, tuple(retained), plan, document


def verify(resources, output):
    admin, runtime, *_ = resources
    proofs, retained, plan, _ = prepare(resources)
    owner = proofs[0].owner
    service = OwnedStrategyService(
        lambda target: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=target
        )
    )
    request = request_for(retained, datetime.now(UTC))
    report = request.selections[0].report_id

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

    with authorization_scope(proofs[0]):
        assert service.read(owner, report).saved is None
        wire = Wire(admin)
        completed = service.execute(owner, report, request, client=wire)
        assert completed.latest_attempt.state == "completed"
        assert len(wire.requests) == 2 and counters() == (880, 0, 0)
        assert completed.original == retained[0]
        assert len(completed.saved.artifact.accepted) == 2
        assert len(completed.saved.figures) == 2
        assert [r.extent for r in completed.saved.figures[1].rows] == [667, 1000, None]
        assert service.read(owner, report) == completed
        assert len(wire.requests) == 2
        try:
            service.execute(owner, report, request, client=wire)
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("A duplicate submission acquired a new permit.")
        assert len(wire.requests) == 2 and counters() == (880, 0, 0)
        (output / "saved-strategy.json").write_text(
            completed.saved.model_dump_json(), encoding="utf-8"
        )
        (output / "original.json").write_bytes(retained[0])
        bad = Wire(admin, "invalid")
        try:
            service.execute(
                owner,
                report,
                request,
                client=bad,
                prior=completed.latest_attempt.run_id,
            )
        except StrategyExecutionFailed as error:
            failed = error.receipt
        else:
            raise AssertionError("An invalid strategic response was published.")
        assert failed.state == "failed" and failed.slot_released
        assert len(bad.requests) == 1 and counters() == (1320, 0, 0)
        assert service.read(owner, report).saved == completed.saved
        unknown = Wire(admin, "transport")
        try:
            service.execute(owner, report, request, client=unknown, prior=failed.run_id)
        except StrategyExecutionFailed as error:
            held = error.receipt
        else:
            raise AssertionError("An unknown response was silently replayed.")
        assert held.state == "uncertain" and not held.slot_released
        assert len(unknown.requests) == 1
        assert counters() == (1320, plan.cost.reserve("extraction"), 1)
        assert service.read(owner, report).saved == completed.saved
    with authorization_scope(proofs[1]):
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=proofs[1].owner
        ) as uow:
            assert uow.strategy.read(report) is None
            assert uow.strategy.plan() is None
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),false)"),
            dict(o=owner, p=plan.model_dump_json()),
        )
    try:
        with runtime.operator_engine.begin() as c:
            c.scalar(
                text("SELECT gmi.recover_strategy(:r,:u)"),
                dict(r=held.run_id, u=held.updated_at),
            )
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001"
    else:
        raise AssertionError("Unknown model use was recovered as free.")
    assert counters() == (1320, plan.cost.reserve("extraction"), 1)
    print(
        "Strategic restricted save/reopen, duplicate, invalid, "
        "unknown and isolation PASS",
        flush=True,
    )

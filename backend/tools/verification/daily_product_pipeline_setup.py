"""Fresh synthetic SC21 private-owner setup; no production credentials or IO."""

from __future__ import annotations

import json
import sys
import traceback
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch

import httpx
from sqlalchemy import event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.protected_app import create_protected_app
from game_market_intel.authentication.research_session_policy import V2, V3
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from tools.verification.daily_product_pipeline_wire import ProductWire
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.offline_source_transport import source_transports
from tools.verification.password_revalidation_cases import ISSUER, issue
from tools.verification.password_revalidation_http import configured_values
from tools.verification.private_research_failures import PrivateFixtures
from tools.verification.private_research_http import PrivateWikidata
from tools.verification.r6_browser_contract import ORIGIN
from tools.verification.research_cost_runtime import closed_factories
from tools.verification.strategy_cases import prepare as strategy_prepare


@contextmanager
def mock_source_sockets(fixtures):
    """Intercept source HTTP beneath admission; socket guards remain active."""

    # Full exceptions here contain only this fresh fictional fixture's data.
    # Keep the app's safe HTTP response unchanged.
    from game_market_intel.api import bff_report_history_http

    saved_error = bff_report_history_http.safe_report_error

    def report_error(*args, **kwargs):
        error = sys.exception()
        if error is not None:
            traceback.print_exception(error)
        return saved_error(*args, **kwargs)

    def database_error(context):
        error = context.original_exception
        print(
            json.dumps(
                {
                    "synthetic_database_failure": type(error).__name__,
                    "sqlstate": getattr(error, "sqlstate", None),
                    "message": str(error),
                }
            ),
            flush=True,
        )

    event.listen(Engine, "handle_error", database_error)
    with (
        source_transports(fixtures),
        patch(
            "game_market_intel.api.bff_direct_research_http.diagnostic_research_failure",
            side_effect=traceback.print_exception,
        ),
        patch(
            "game_market_intel.api.bff_report_translation.diagnostic_translation_failure",
            side_effect=lambda error, **_kwargs: traceback.print_exception(error),
        ),
        patch(
            "game_market_intel.api.bff_strategy.diagnostic_result_failure",
            side_effect=traceback.print_exception,
        ),
        patch.object(bff_report_history_http, "safe_report_error", report_error),
    ):
        try:
            yield
        finally:
            event.remove(Engine, "handle_error", database_error)


def configure_local_cost(
    session,
    policy,
    *,
    limit,
    concurrent,
    enabled,
    owner=None,
    owner_limit=0,
    owner_concurrent=1,
    eligible=False,
):
    # The isolated fixture exercises the adopted policy branch. It is still
    # fictional data and mock transport, never evidence of live provider use.
    assert policy == calibrated_cost_policy()
    assert session.scalar(
        text(
            "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),:l,:c,:e,"
            ":o,:ol,:oc,:eligible)"
        ),
        dict(
            p=policy.model_dump_json(),
            l=limit,
            c=concurrent,
            e=enabled,
            o=owner,
            ol=owner_limit,
            oc=owner_concurrent,
            eligible=eligible,
        ),
    )


def prepare(
    resources,
    *,
    capacity_wire=None,
    discovery_wikidata=False,
    source_streams=None,
    source_fixture=None,
    wikidata_fixture=None,
    visual_fixture=None,
    browser_revalidation=False,
    session_policy=V2,
    all_accounts=False,
    app_factory_sink=None,
    values_sink=None,
    product_queue=False,
    capacity_accounts=None,
    commercial_product=False,
    official_web=False,
    official_web_receipts=None,
    accounting_wait=False,
):
    assert type(product_queue) is bool and type(commercial_product) is bool
    assert type(official_web) is bool and (not official_web or commercial_product)
    assert type(accounting_wait) is bool and (not accounting_wait or official_web)
    assert capacity_accounts in (None, 20, 50, 100)
    source_requests = (
        30 * capacity_accounts
        if capacity_accounts is not None
        else 90
        if capacity_wire is not None or all_accounts
        else 30
    )
    assert session_policy in (V2, V3)
    admin, runtime, url, roles, receiver, checker, owners = resources
    active_owners = owners if capacity_wire is not None or all_accounts else owners[:2]
    root = calibrated_cost_policy()
    _, _, original_plan, document = strategy_prepare(
        resources,
        root_cost=root,
        cost_configure=configure_local_cost,
        # Existing case: two roots/one child; capacity/automatic: three owners.
        source_request_limit=source_requests,
        # Cumulative occupations retain request maxima, not actual response bytes.
        # Lifecycle:90 requests; load:30 per fictional account, max100 accounts.
        # These finite test-only totals retain the512KiB per-request maximum.
        source_byte_limit=(
            source_requests * 524_288
            if capacity_wire is not None or all_accounts
            else 2_097_152
        ),
        discovery_wikidata=discovery_wikidata,
        source_streams=source_streams,
    )
    value = root.model_dump()
    value.update(version=root.version + ".translation-v1", translation_output=32768)
    language = ResearchCostPolicy.model_validate(value)
    value = original_plan.model_dump(mode="json")
    for grant in value["source_grants"]:
        grant["original_use_version"] = "private-research-v2:" + grant["stream"]
    plan = StrategyPlan.model_validate_json(json.dumps(value))
    with Session(runtime.operator_engine) as session:
        configure_local_cost(
            session, root, limit=10_000_000_000, concurrent=2, enabled=False
        )
        for owner in owners:
            configure_local_cost(
                session,
                root,
                limit=10_000_000_000,
                concurrent=2,
                enabled=False,
                owner=owner,
                owner_limit=10_000_000_000,
                owner_concurrent=1,
                eligible=True,
            )
        digest = session.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        assert session.scalar(
            text("SELECT gmi.configure_model_risk(:d,true,2,3,10000000000)"),
            dict(d=digest),
        )
        assert session.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=language.model_dump_json()),
        )
        strategic_owners = owners if capacity_wire is not None else owners[:1]
        for owner in strategic_owners:
            owned_plan = plan.model_copy(update={"owner_user_id": owner})
            assert session.scalar(
                text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
                dict(o=owner, p=owned_plan.model_dump_json()),
            )
        configure_local_cost(
            session,
            root,
            limit=10_000_000_000,
            concurrent=2,
            enabled=session_policy == V2,
        )
        session.commit()
    if session_policy == V3:
        from tools.verification.session_idle60_pg import adoption

        adoption(resources)
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session, root, limit=10_000_000_000, concurrent=2, enabled=True
            )
            session.commit()
    values = configured_values(url, roles, receiver, checker)
    values.update(
        {
            "GMI_BFF_ISSUER": NEW,
            "GMI_BFF_EXPECTED_ORIGIN": ORIGIN,
            "GMI_BFF_CALLBACK_URI": ORIGIN + "/api/v1/auth/callback",
            "GMI_BFF_C1_CLAIM": ORIGIN + "/claims/auth0-session-attestation",
            "GMI_BFF_OIDC_ORIGINS": json.dumps([NEW.rstrip("/")]),
            "GMI_BFF_PASSWORD_REVALIDATION_TENANT_ISSUER": ISSUER,
            "GMI_BFF_RESEARCH_MODE": "joint_trial",
            "GMI_BFF_PRODUCT_QUEUE_ENABLED": "true" if product_queue else "false",
            "GMI_BFF_REPORT_MODEL": "gpt-6-luna",
            "GMI_BFF_RESEARCH_SESSION_POLICY": session_policy,
            "GMI_BFF_ITAD_API_KEY": ITAD_KEY,
            "GMI_BFF_RESEARCH_TRIAL": json.dumps(
                {
                    "version": "private-research-v2",
                    "trial_id": str(document.trial_id),
                    "owner_user_id": str(owners[0]),
                }
            ),
        }
    )
    if source_streams and "opencritic" in source_streams:
        values["GMI_BFF_OPENCRITIC_API_KEY"] = "synthetic-critic-key"
    if commercial_product:
        values["GMI_BFF_GAMALYTIC_API_KEY"] = "synthetic-commercial-key"
    if official_web:
        values["GMI_BFF_TAVILY_API_KEY"] = "synthetic-web-key"
    if accounting_wait:
        values["GMI_BFF_TAVILY_LOG_ACCOUNT_SHA256"] = "4" * 64
    if visual_fixture is not None or all_accounts:
        values["GMI_BFF_IGDB_CLIENT_ID"] = "synthetic-client"
        values["GMI_BFF_IGDB_CLIENT_SECRET"] = "synthetic-secret"
    if values_sink is not None:
        # Fictional isolated-fixture configuration, never a process environment.
        values_sink.append(dict(values))
    config = load_bff_application_configuration(values)
    assert config is not None
    management_wires = []
    gateway = gateway_for(
        resources,
        NEW,
        absent_first=False,
        wire_sink=management_wires.append if browser_revalidation else None,
    )
    headers = []
    for index, owner in enumerate(active_owners):
        token = ApplicationSessionTokenCodec(config.session_keys).issue()
        with admin.connect() as c:
            identity = c.scalar(
                text(
                    "SELECT external_identity_id FROM gmi.external_identities "
                    "WHERE user_id=:o"
                ),
                dict(o=owner),
            )
        with runtime.operator_engine.begin() as c:
            configured = c.scalar(
                text(
                    "SELECT gmi.configure_test_account("
                    "'grant',:slot,:owner,:identity,:issuer,:subject)"
                ),
                dict(
                    slot=index + 1,
                    owner=owner,
                    identity=identity,
                    issuer=NEW,
                    subject="auth0|independent-" + str(931 + index),
                ),
            )
            assert configured["enabled"] is True
        with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
            issue(
                runtime,
                owner,
                identity,
                931 + index,
                session_policy,
                revalidate=gateway.ensure,
                digest=token.session_digest,
            )
        headers.append(
            {
                "Origin": ORIGIN,
                "Sec-Fetch-Site": "same-origin",
                "Cookie": "__Host-gmi_session=" + token.wire_token,
            }
        )
    fixtures = source_fixture if source_fixture is not None else PrivateFixtures()
    wiki = wikidata_fixture if wikidata_fixture is not None else PrivateWikidata()
    observations, clients = [], []
    faults = [""]

    def model(_settings):
        wire_type = capacity_wire if capacity_wire is not None else ProductWire
        wire = wire_type(admin, observations, fault=faults[0])
        clients.append(wire)
        return wire

    def deny(_request):
        raise AssertionError("No live or unrequested synthetic provider IO.")

    factories = replace(
        closed_factories(),
        # A long browser hold may outlast the ten-minute password observation.
        # Reuse the exact finite fictional profiles used at issuance, not live IO.
        management_transport=lambda: httpx.MockTransport(
            management_wires[0] if browser_revalidation else deny
        ),
        igdb_transport=lambda: HttpxIgdbIdentityTransport(
            transport=fixtures.transport("igdb")
        ),
        wikidata_identity=lambda: wiki,
        joint_transport=None,
        official_web_receipts=official_web_receipts,
        private_visual_transport=lambda: httpx.MockTransport(
            visual_fixture.wire if visual_fixture is not None else deny
        ),
        # Exercise the adopted policy branch using fictional transports only.
        joint_synthetic=False,
        model_client=model,
    )

    def create_application():
        return create_protected_app(
            values, factories=factories, controlled_account_activation=True
        )

    if app_factory_sink is not None:
        app_factory_sink.append(create_application)
    return create_application(), headers, fixtures, observations, clients, faults

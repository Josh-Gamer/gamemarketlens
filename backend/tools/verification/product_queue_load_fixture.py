"""Bounded fictional ordinary cohort for Linux HTTP queue measurements.

Only the labelled empty task database can call this through pipeline preparation.
Accounts gain ordinary research through the existing audited migration interface;
no per-game/A/B enrollment or daily-use exemption is introduced.
"""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    CONTRACT as MODEL_CAPACITY_CONTRACT,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pipeline_setup import configure_local_cost
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.ordinary_research_cases import configure
from tools.verification.password_revalidation_cases import issue
from tools.verification.r6_browser_contract import ORIGIN


def configure_model_candidate(admin, operator, suffix, models):
    """Quiescent fictional fixture; preserve money, owner controls and fees."""
    assert models in (2, 3, 4)
    assert len(suffix) == 12 and all(char in "0123456789abcdef" for char in suffix)
    assert admin.url.database == "gmi_g16w_" + suffix
    assert admin.url.username == "gmi_g16w_admin_" + suffix
    with admin.connect() as c:
        profile = admit_product_job_catalog(c)
    assert models < 4 or profile == MODEL_CAPACITY_CONTRACT

    def snapshot():
        with admin.connect() as c:
            c.exec_driver_sql("SET TRANSACTION READ ONLY")
            return c.scalar(
                text(
                    "SELECT jsonb_build_object("
                    "'cost',(SELECT to_jsonb(t) FROM gmi.research_cost_control t),"
                    "'risk',(SELECT to_jsonb(t) FROM gmi.model_risk_control t),"
                    "'owners_sha256',(SELECT encode(sha256(convert_to("
                    "jsonb_agg(to_jsonb(t) ORDER BY owner_user_id)::text,'UTF8')),"
                    "'hex') FROM gmi.research_cost_owners t))"
                )
            )

    before = snapshot()
    cost, risk = before["cost"], before["risk"]
    assert cost["enabled"] and risk["enabled"]
    assert cost["active_count"] == cost["held_units"] == cost["spent_units"] == 0
    assert cost["max_active"] == risk["max_active"] == 2
    assert risk["max_unresolved"] == 3
    unresolved = 4 if models == 4 else risk["max_unresolved"]
    # No application is running. Use the existing operator CAS while admission
    # is closed; the function updates cost/risk concurrency atomically.
    with admin.begin() as c:
        assert (
            c.exec_driver_sql(
                "UPDATE gmi.research_cost_control SET enabled=false "
                "WHERE singleton=1 AND enabled AND active_count=0 AND held_units=0"
            ).rowcount
            == 1
        )
    with operator.begin() as c:
        digest = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex') "
                "FROM gmi.model_risk_control t WHERE singleton=1"
            )
        )
        adopted = c.scalar(
            text(
                "SELECT gmi.configure_model_risk("
                ":digest,true,:active,:unresolved,:held)"
            ),
            dict(
                digest=digest,
                active=models,
                unresolved=unresolved,
                held=risk["max_held_units"],
            ),
        )
        expected_risk = dict(risk, max_active=models, max_unresolved=unresolved)
        assert adopted == expected_risk
    with admin.begin() as c:
        assert (
            c.exec_driver_sql(
                "UPDATE gmi.research_cost_control SET enabled=true "
                "WHERE singleton=1 AND NOT enabled "
                "AND active_count=0 AND held_units=0"
            ).rowcount
            == 1
        )
    after = snapshot()
    assert after == dict(
        before,
        cost=dict(cost, max_active=models),
        risk=expected_risk,
    )
    return dict(contract=profile, before=before, after=after)


def add_accounts(resources, values, headers, count):
    assert count in (20, 50, 100)
    admin, runtime, url, roles, *_, owners = resources
    assert len(owners) == len(headers) == 3
    suffix = url.database.removeprefix("gmi_g16w_")
    assert len(suffix) == 12 and all(char in "0123456789abcdef" for char in suffix)
    assert url.username == "gmi_g16w_admin_" + suffix
    with admin.connect() as c:
        # Empty-cluster ownership was proved before the predecessor migrations.
        # At this point the expected restricted roles have already been created.
        assert c.scalar(text("SELECT current_user")) == url.username
        assert c.scalar(text("SELECT current_database()")) == url.database
        admit_product_job_catalog(c)
        trial = c.scalar(
            text(
                "SELECT trial_id FROM gmi.private_research_members "
                "WHERE owner_user_id=:owner AND enabled"
            ),
            dict(owner=owners[1]),
        )
        assert trial is not None
    config = load_bff_application_configuration(values)
    assert config is not None and config.product_queue_enabled
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    root = calibrated_cost_policy()

    def admission(enabled):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session,
                root,
                limit=10_000_000_000,
                concurrent=2,
                enabled=enabled,
            )
            session.commit()

    admission(False)
    new = []
    try:
        for index in range(3, count):
            seed = 931 + index
            owner, identity = pg._seed_sign_in_identity(
                admin, seed=seed, now=datetime.now(UTC) - timedelta(minutes=5)
            )
            subject = "auth0|independent-" + str(seed)
            with admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE gmi.external_identities "
                        "SET issuer=:issuer,subject=:subject "
                        "WHERE external_identity_id=:identity"
                    ),
                    dict(issuer=NEW, subject=subject, identity=identity),
                )
            receipt = configure(
                migration,
                dict(
                    request=uuid4(),
                    target=owner,
                    identity=identity,
                    issuer=sha256(NEW.encode()).hexdigest(),
                    subject=sha256(subject.encode()).hexdigest(),
                    trial=trial,
                    expected=False,
                    enabled=True,
                    authorization="fictional-queue-load-ordinary",
                ),
            )
            assert receipt["enabled"] and receipt["cost_owner_created"]
            # The load fixture uses finite legacy global/owner totals. SC35
            # creates continuing members with a NULL owner total; pairing that
            # with this fixture's finite global total correctly refuses dispatch.
            # Match the three existing fictional owners, retaining daily limits.
            with Session(runtime.operator_engine) as session:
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
                session.commit()
            owners.append(owner)
            new.append((owner, identity, seed))
        gateway = gateway_for(resources, NEW, absent_first=False)
        for owner, identity, seed in new:
            token = ApplicationSessionTokenCodec(config.session_keys).issue()
            with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
                issue(
                    runtime,
                    owner,
                    identity,
                    seed,
                    V3,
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
        assert len(owners) == len(headers) == count
        with admin.connect() as c:
            for query, expected in (
                (
                    "SELECT count(*) FROM gmi.private_research_members WHERE enabled",
                    count,
                ),
                ("SELECT count(*) FROM gmi.designated_test_accounts WHERE enabled", 1),
                ("SELECT count(*) FROM gmi.research_cost_owners WHERE eligible", count),
                (
                    "SELECT count(*) FROM gmi.research_cost_owners "
                    "WHERE eligible AND limit_units=10000000000 AND max_active=1",
                    count,
                ),
            ):
                assert c.scalar(text(query)) == expected
            assert c.scalar(text("SELECT count(*) FROM gmi.product_jobs")) == 0
            admit_product_job_catalog(c)
        admission(True)
        print(
            f"Fictional {count}-account cohort prepared; ordinary limits retained.",
            flush=True,
        )
    finally:
        migration.dispose()

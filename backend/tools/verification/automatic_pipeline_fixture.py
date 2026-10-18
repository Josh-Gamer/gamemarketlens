"""Fresh SC33 normal-flow fixtures, with only provider transports simulated."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.uniform_research_policy import (
    CollectionPermission,
    UniformResearchPolicy,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.competition_pipeline_fixture import Sources as HistorySources
from tools.verification.controlled_policy_cases import apply, parameters, state
from tools.verification.daily_product_pipeline_setup import configure_local_cost


class Sources(HistorySources):
    def __init__(self):
        super().__init__()
        self.profile_requests = []

    def transport(self, stream):
        original = super().transport(stream)

        async def wire(request):
            response = await original.handle_async_request(request)
            if (
                stream == "igdb"
                and request.url.host == "api.igdb.com"
                and b"similar_games.id" in request.content
            ):
                rows = response.json()
                assert len(rows) == 1
                # The competitive query does not request discovery-only fields.
                rows[0].pop("external_games", None)
                rows[0].pop("slug", None)
                target = rows[0]["id"]
                self.profile_requests.append(target)
                rows[0]["similar_games"] = (
                    [
                        dict(
                            id=1951,
                            name="Silver Meadow",
                            url="https://www.igdb.com/games/silver-meadow",
                        )
                    ]
                    if target == 1950
                    else []
                )
                rows[0]["updated_at"] = int(self.now.timestamp())
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


def qualify_ordinary(resources, *, enabled, admission_enabled):
    """Change only ordinary research eligibility, never an A/B account catalog."""
    _, runtime, *_, owners = resources
    with Session(runtime.operator_engine) as session:
        configure_local_cost(
            session,
            calibrated_cost_policy(),
            limit=10_000_000_000,
            concurrent=2,
            enabled=admission_enabled,
            owner=owners[1],
            owner_limit=10_000_000_000,
            owner_concurrent=1,
            eligible=enabled,
        )
        session.commit()


def activate(
    resources, *, continuing=False, ordinary=False, timing=False, semantic=False
):
    assert not ordinary or continuing
    assert not timing or (ordinary and continuing)
    assert not semantic or timing
    admin, runtime, url, roles, *_, owners = resources
    root = calibrated_cost_policy()

    def admission(enabled):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session, root, limit=10_000_000_000, concurrent=2, enabled=enabled
            )
            session.commit()

    admission(False)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            pg._run_alembic(
                connection,
                "upgrade",
                "r6sv0069"
                if semantic
                else (
                    "r6st0068"
                    if timing
                    else (
                        "r5or0066"
                        if ordinary
                        else ("r6rc0065" if continuing else "r6ar0064")
                    )
                ),
            )
    finally:
        migration.dispose()
    apply(
        runtime.operator_engine,
        parameters(state(runtime.operator_engine), daily=True, manual=False),
    )
    with admin.connect() as connection:
        raw = connection.scalar(
            text("SELECT plan FROM gmi.strategy_control WHERE owner_user_id=:o"),
            dict(o=owners[0]),
        )
    model = StrategyPlan.model_validate_json(json.dumps(raw))
    now = datetime.now(UTC)
    permission = CollectionPermission(
        authorization_reference="fictional-normal-flow-collection",
        expires_at=model.expires_at,
        retention_until=model.expires_at + timedelta(days=1),
        model_text=True,
        model_metrics=True,
        display=True,
        export=True,
        synthetic=False,
    )
    policy = UniformResearchPolicy(
        revision=1,
        authorization_reference="fictional-normal-flow-policy",
        audience="all_admitted",
        starts_at=now - timedelta(minutes=1),
        expires_at=model.expires_at,
        strategy_cost=model.cost,
        source_grants=model.source_grants,
        profile_permission=permission,
        history_permission=permission,
        source_charge="explicitly-included-no-incremental-charge",
    )
    if continuing:
        data = policy.model_dump(mode="json")
        data.update(
            version="uniform-research-policy-v6"
            if semantic
            else (
                "uniform-research-policy-v5" if timing else "uniform-research-policy-v3"
            ),
            expires_at=None,
        )
        for grant in data["source_grants"]:
            grant.update(version="strategic-source-permission-v2", expires_at=None)
        for field in ("profile_permission", "history_permission"):
            data[field].update(expires_at=None, retention_until=None)
        policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),false)"),
            dict(o=owners[0], p=model.model_dump_json()),
        )
        assert connection.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        for index, owner in enumerate(owners[:2]):
            with admin.connect() as reader:
                identity = (
                    reader.execute(
                        text("SELECT * FROM gmi.external_identities WHERE user_id=:o"),
                        dict(o=owner),
                    )
                    .mappings()
                    .one()
                )
            changed = connection.scalar(
                text(
                    "SELECT gmi.configure_test_account("
                    "'revoke',:slot,:o,:i,:issuer,:subject)"
                ),
                dict(
                    slot=index + 1,
                    o=owner,
                    i=identity["external_identity_id"],
                    issuer=identity["issuer"],
                    subject=identity["subject"],
                ),
            )
            assert changed["enabled"] is False
    with admin.begin() as connection:
        # This role does not grant any daily-use exemption.
        connection.execute(
            text(
                "INSERT INTO gmi.administration_grants "
                "(user_id,external_identity_id,issuer_sha256,subject_sha256,"
                "revision,capabilities,changed_at) "
                "SELECT user_id,external_identity_id,"
                "encode(sha256(convert_to(issuer,'UTF8')),'hex'),"
                "encode(sha256(convert_to(subject,'UTF8')),'hex'),"
                "1,ARRAY['observe'],clock_timestamp() "
                "FROM gmi.external_identities WHERE user_id=:o"
            ),
            dict(o=owners[0]),
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM gmi.strategy_control WHERE enabled")
            )
            == 0
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM gmi.competition_collection_control")
            )
            == 0
        )
    qualify = qualify_with_adoption if ordinary else qualify_ordinary
    qualify(resources, enabled=False, admission_enabled=False)
    admission(True)
    return policy


def qualify_with_adoption(resources, *, enabled, admission_enabled):
    """Use the restricted SC35 entry with bound synthetic ordinary identity."""
    from hashlib import sha256
    from uuid import uuid4

    from tools.verification.ordinary_research_cases import configure

    admin, runtime, url, roles, *_, owners = resources
    root = calibrated_cost_policy()

    def admission(value):
        with Session(runtime.operator_engine) as session:
            configure_local_cost(
                session, root, limit=10_000_000_000, concurrent=2, enabled=value
            )
            session.commit()

    admission(False)
    with admin.connect() as c:
        identity = (
            c.execute(
                text(
                    "SELECT external_identity_id,issuer,subject "
                    "FROM gmi.external_identities "
                    "WHERE user_id=:owner"
                ),
                dict(owner=owners[1]),
            )
            .mappings()
            .one()
        )
        trial = c.scalar(
            text(
                "SELECT trial_id FROM gmi.private_research_members "
                "WHERE owner_user_id=:owner"
            ),
            dict(owner=owners[1]),
        )
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        receipt = configure(
            migration,
            dict(
                request=uuid4(),
                target=owners[1],
                identity=identity["external_identity_id"],
                issuer=sha256(identity["issuer"].encode("utf-8")).hexdigest(),
                subject=sha256(identity["subject"].encode("utf-8")).hexdigest(),
                trial=trial,
                expected=not enabled,
                enabled=enabled,
                authorization="fictional-normal-flow-ordinary",
            ),
        )
        assert receipt["enabled"] is enabled
    finally:
        migration.dispose()
    admission(admission_enabled)

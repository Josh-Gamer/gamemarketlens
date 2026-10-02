"""Actual SC8 permits, late optional work, old replay and provider independence."""

from __future__ import annotations

import json
from datetime import UTC
from functools import partial
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.identity.discovery_recovery import (
    DiscoveryRecoverySnapshot,
    confirm_discovery_recovery,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.discovery_alias_catalog import (
    admit_alias_catalog,
)
from game_market_intel.storage.postgresql.discovery_recovery import (
    recover_discovery_operation,
    review_discovery_operation,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.issuer_cutover_pg import NEW, gateway_for
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.password_revalidation_cases import issue

STAGES = (
    ("token", "igdb", 8192),
    ("validate", "igdb", 8192),
    ("games", "igdb", 524288),
    ("revoke", "igdb", 1024),
    ("wikidata:search", "wikidata", 131072),
    ("wikidata:alias_search", "wikidata", 131072),
    ("wikidata:match_enrichment", "wikidata", 1572864),
    ("steam:store", "steam", 1048576),
    ("opencritic:search", "opencritic", 65536),
    ("opencritic:detail", "opencritic", 262144),
    ("itad:lookup", "itad", 65536),
    ("itad:info", "itad", 262144),
    ("itad:prices", "itad", 131072),
)


def verify(resources, migration):
    admin, runtime, _, _, _, _, owners = resources

    def clock():
        with admin.connect() as c:
            return c.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    # Complete only the predecessor test's empty unfinished fixture, not history.
    with admin.begin() as c:
        unfinished = (
            c.execute(
                text(
                    "SELECT operation_id FROM gmi.research_trial_discovery_runs "
                    "WHERE NOT closed"
                )
            )
            .scalars()
            .all()
        )
        assert len(unfinished) == 1
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.research_trial_discovery "
                    "WHERE operation_id=:o"
                ),
                dict(o=unfinished[0]),
            )
            == 0
        )
        c.execute(
            text(
                "UPDATE gmi.research_trial_discovery_runs SET closed=true "
                "WHERE operation_id=:o"
            ),
            dict(o=unfinished[0]),
        )
        receipt = c.execute(
            text(
                "SELECT operation_id,diagnostic_id,snapshot_sha256 "
                "FROM gmi.discovery_recovery_receipts"
            )
        ).one()
        trial_id = c.scalar(text("SELECT trial_id FROM gmi.research_trials"))
    preserved = snapshot_data(admin)
    with migration.begin() as c:
        review = review_discovery_operation(c, receipt.operation_id)
        assert review.snapshot_sha256 == receipt.snapshot_sha256
        decision = confirm_discovery_recovery(
            review,
            review.snapshot,
            diagnostic_id=receipt.diagnostic_id,
            accepted_residual="token_cleanup_unproven",
            confirmed_at_us=review.reviewed_at_us,
            ingress_quiesced=True,
            active_operations=0,
        )
        assert (
            recover_discovery_operation(c, decision, service_quiesced=True)
            == "already_recorded"
        )
    assert snapshot_data(admin) == preserved

    # Synthetic source permissions only; each newly exercised family owns quota.
    with admin.begin() as c:
        for provider in ("wikidata", "steam", "opencritic", "itad"):
            c.execute(
                text(
                    "INSERT INTO gmi.research_trial_sources(trial_id,provider,"
                    "account_reference,permission_snapshot,request_limit,byte_limit) "
                    "VALUES(:t,:p,'synthetic:alias','{}',1000,100000000)"
                ),
                dict(t=trial_id, p=provider),
            )
        identity = c.scalar(
            text(
                "SELECT external_identity_id FROM gmi.external_identities "
                "WHERE user_id=:u"
            ),
            dict(u=owners[0]),
        )
    gateway = gateway_for(resources, NEW, absent_first=False)
    with patch("tools.verification.password_revalidation_cases.ISSUER", NEW):
        request, signed = issue(
            runtime, owners[0], identity, 931, V2, revalidate=gateway.ensure
        )
    proof = BusinessSessionAuthorization(
        owners[0],
        signed.session_id,
        request.session_token_hash,
        signed.absolute_expires_at,
        V2,
        signed.idle_expires_at,
    )
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )
    trial = ResearchTrialAdmission(
        lambda owner: factory(owner_user_id=owner), trial_id, clock=clock
    )

    def command(operation, action, **values):
        with authorization_scope(proof):
            return trial.discovery(owners[0], operation, action, **values)

    def begin():
        operation = uuid4()
        assert command(operation, "begin") == {"outcome": "admitted"}
        return operation

    def close(operation, failed=False):
        assert command(operation, "close", failed=failed) == {"outcome": "completed"}

    def permit(operation, key, maximum):
        value = uuid4()
        result = command(
            operation, "permit", permit=value, key=key, maximum_bytes=maximum
        )
        return value, result

    def deny(operation, key, maximum):
        try:
            permit(operation, key, maximum)
        except JointStop as error:
            assert error.reason == "internal_contract"
        else:
            raise AssertionError("Invalid/duplicate dispatch was admitted.")

    operation = begin()
    for key, provider, maximum in STAGES:
        value, result = permit(operation, key, maximum)
        assert result["outcome"] == "permitted", key
        assert command(operation, "observe", permit=value, maximum_bytes=0) == {
            "outcome": "completed"
        }
        with admin.connect() as c:
            assert tuple(
                c.execute(
                    text(
                        "SELECT provider,maximum_bytes "
                        "FROM gmi.research_trial_discovery WHERE permit_id=:p"
                    ),
                    dict(p=value),
                ).one()
            ) == (provider, maximum)
    deny(operation, "wikidata:alias_search", 131072)
    deny(operation, "steam:store", 1048576)
    close(operation)
    with migration.begin() as c:
        c.execute(text("SET LOCAL ROLE gmi_schema_owner"))
        raw = c.scalar(
            text("SELECT gmi.inspect_discovery_recovery(:o)"), dict(o=operation)
        )
        snapshot = DiscoveryRecoverySnapshot.model_validate_json(json.dumps(raw))
        assert len(snapshot.permits) == 13

    invalid = begin()
    deny(invalid, "wikidata:alias_search", 131073)
    deny(invalid, "steam:store", 1048577)
    deny(invalid, "wikidata:another_alias", 131072)
    close(invalid)

    for enrich in (False, True):
        late = begin()
        if enrich:
            value, result = permit(late, "wikidata:alias_search", 131072)
            assert result["outcome"] == "permitted"
            command(late, "observe", permit=value, maximum_bytes=0)
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_trial_discovery_runs "
                    "SET admitted_at=admitted_at-interval '21 seconds' "
                    "WHERE operation_id=:o"
                ),
                dict(o=late),
            )
            if enrich:
                c.execute(
                    text(
                        "UPDATE gmi.research_trial_discovery "
                        "SET dispatched_at=dispatched_at-interval '21 seconds' "
                        "WHERE operation_id=:o"
                    ),
                    dict(o=late),
                )
            before = c.scalar(text("SELECT count(*) FROM gmi.research_trial_discovery"))
        _, result = permit(
            late,
            "wikidata:match_enrichment" if enrich else "wikidata:alias_search",
            1572864 if enrich else 131072,
        )
        assert result == {"outcome": "optional_timeout"}
        deny(late, "steam:store", 1048576)
        with admin.connect() as c:
            assert (
                c.scalar(text("SELECT count(*) FROM gmi.research_trial_discovery"))
                == before
            )
        close(late)
        resumed = begin()
        close(resumed)

    from tools.verification.discovery_alias_independence import verify as independence

    independence(admin, factory, proof, clock, trial_id)

    # A tampered catalog remains rejected for an otherwise valid profile.
    with admin.connect() as c:
        c.execute(text("GRANT SELECT ON gmi.research_trials TO PUBLIC"))
        try:
            admit_alias_catalog(c)
        except ValueError:
            pass
        else:
            raise AssertionError("Expanded source permissions were admitted.")
        c.rollback()
        admit_alias_catalog(c)
    after = snapshot_data(admin)
    assert (
        after["discovery_recovery_receipts"] == preserved["discovery_recovery_receipts"]
    )
    print(
        "Alias PG: 13 exact finite stages; Steam permission restored; duplicate/"
        "wrong/unknown keys denied; optional timeout has no permit and next search "
        "works; old recovery replay/history and strict catalog admission PASS",
        flush=True,
    )

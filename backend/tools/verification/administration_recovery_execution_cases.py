"""Actual SQL manual-lease/settlement checks with synthetic provider responses."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    check_response,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from tools.verification import administration_identity_cases as identity
from tools.verification.native_identity_pg import snapshot_data

CLAIM = text("SELECT gmi.claim_administration_recovery(:owner,:request,:lease)")
FINISH = text(
    "SELECT gmi.finish_administration_recovery"
    "(:owner,:request,:lease,CAST(:check AS jsonb))"
)


def seed(admin, owner, operation):
    policy = ResearchCostPolicy.model_validate(
        dict(current_cost_policy(synthetic=True).model_dump(), translation_output=32768)
    )
    binding = ModelRequestBinding(
        operation_id=operation,
        stage="translation",
        model=policy.model,
        request_sha256="a" * 64,
    )
    observation = ModelExecutionObservation(
        binding=binding,
        response_id="resp_synthetic_manual",
        status="in_progress",
        response_sha256="b" * 64,
    )
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.report_translation_attempts "
                "SET policy=CAST(:policy AS jsonb),"
                "dispatched_at=clock_timestamp(),updated_at=clock_timestamp() "
                "WHERE attempt_id=:op"
            ),
            dict(policy=policy.model_dump_json(), op=operation),
        )
        c.execute(
            text(
                "UPDATE gmi.model_executions SET binding=CAST(:binding AS jsonb),"
                "response_id=:response,observation=CAST(:observation AS jsonb) "
                "WHERE kind='translation' AND operation_id=:op"
            ),
            dict(
                binding=binding.model_dump_json(),
                op=operation,
                response=observation.response_id,
                observation=observation.model_dump_json(),
            ),
        )
        c.execute(text("UPDATE gmi.research_cost_control SET held_units=300"))
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET held_units=300 "
                "WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        )


class Lookup:
    def __init__(self, lease):
        self.calls = 0
        self.lease = lease

    def retrieve(self, identifier, request_id, timeout):
        self.calls += 1
        assert identifier == self.lease.response_id and 0 < timeout <= 20
        binding = self.lease.binding
        return dict(
            id=identifier,
            model=binding.model,
            status="completed",
            service_tier="default",
            metadata=dict(
                gml_operation_id=str(binding.operation_id),
                gml_stage=binding.stage,
                gml_request_sha256=binding.request_sha256,
            ),
            usage=dict(
                input_tokens=1,
                output_tokens=0,
                total_tokens=1,
                input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                output_tokens_details=dict(reasoning_tokens=0),
            ),
        )


def verify(admin, actor, other, ordinary, store, receipt):
    values = dict(owner=actor.owner, request=receipt.request_id, lease=uuid4())
    before = snapshot_data(admin)
    identity.changed_state_refuses(
        admin,
        actor,
        CLAIM,
        values,
        [
            (
                "binding changed after request",
                "UPDATE gmi.model_executions SET response_id='resp_changed' "
                "WHERE operation_id=:op",
                dict(op=receipt.target.operation_id),
            ),
            (
                "revoked manual capability",
                "UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] "
                "WHERE user_id=:o",
                dict(o=actor.owner),
            ),
        ],
    )
    with authorization_scope(other):
        try:
            store.claim_recovery(receipt)
        except Exception as error:
            from game_market_intel.storage.postgresql.administration import (
                AdministrationAccessDenied,
            )

            assert type(error) is AdministrationAccessDenied
        else:
            raise AssertionError("Another administrator claimed this authority.")
    # Existing automatic work blocks manual work without consuming a manual lease.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(
            text(
                "INSERT INTO gmi.model_recovery_jobs(kind,operation_id,stage,"
                "owner_user_id,held_units,isolated_at,deadline,next_at,state,attempts,"
                "lease_id,lease_expires) VALUES('research',:op,'extraction',:o,1,"
                "current_timestamp,current_timestamp+interval '24 hours',"
                "current_timestamp,'leased',1,:lease,"
                "clock_timestamp()+interval '1 minute')"
            ),
            dict(op=uuid4(), o=ordinary.owner, lease=uuid4()),
        )
        c.execute(text("SET LOCAL ROLE gmi_operator_runtime"))
        assert identity.invoke(c, actor, CLAIM, values) is None
        tx.rollback()
    assert snapshot_data(admin) == before

    def claim():
        with authorization_scope(actor):
            return store.claim_recovery(receipt)

    with ThreadPoolExecutor(max_workers=2) as pool:
        leases = list(pool.map(lambda _: claim(), range(2)))
    assert sum(item is not None for item in leases) == 1
    lease = next(item for item in leases if item is not None)
    with authorization_scope(actor):
        assert store.claim_recovery(receipt) is None
        assert store.read_recovery_status(receipt.request_id).state == "checking"
    claimed = snapshot_data(admin)
    assert {
        k: v for k, v in before.items() if k != "administration_recovery_checks"
    } == {k: v for k, v in claimed.items() if k != "administration_recovery_checks"}

    # A normal automatic claim sees the committed manual lease and does no work.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(text("UPDATE gmi.model_recovery_control SET enabled=true"))
        c.execute(text("SET LOCAL ROLE gmi_authenticated_runtime"))
        assert (
            c.scalar(
                text("SELECT gmi.claim_model_recovery(:lease)"), dict(lease=uuid4())
            )
            is None
        )
        tx.rollback()
    assert snapshot_data(admin) == claimed

    lookup = Lookup(lease)
    result = check_response(lease, lookup, clock=lambda: datetime.now(UTC))
    assert result.result == "terminal_usage", result.result
    assert result.evidence.amount_usd_nano > 0
    assert lookup.calls == 1
    finish = {**values, "lease": lease.lease_id, "check": result.model_dump_json()}
    identity.changed_state_refuses(
        admin,
        actor,
        FINISH,
        finish,
        [
            (
                "revoked during GET",
                "UPDATE gmi.administration_grants SET capabilities=ARRAY['observe'] "
                "WHERE user_id=:o",
                dict(o=actor.owner),
            ),
            (
                "binding changed during GET",
                "UPDATE gmi.model_executions SET response_id='resp_changed' "
                "WHERE operation_id=:op",
                dict(op=receipt.target.operation_id),
            ),
            (
                "reauthentication ended during GET",
                "UPDATE gmi.administration_assurances SET authenticated_at="
                "clock_timestamp()-interval '5 minutes' WHERE session_id=:s",
                dict(s=actor.session),
            ),
        ],
    )
    # All non-evidence outcomes leave money and automatic scheduling untouched.
    for outcome in ("transport_unavailable", "not_found", "local_deadline"):
        with admin.connect() as c:
            tx = c.begin()
            c.execute(text("SET LOCAL ROLE gmi_operator_runtime"))
            check = RecoveryCheck(result=outcome)
            assert (
                identity.invoke(
                    c, actor, FINISH, {**finish, "check": check.model_dump_json()}
                )
                is True
            )
            c.execute(text("RESET ROLE"))
            assert (
                c.scalar(text("SELECT held_units FROM gmi.research_cost_control"))
                == 300
            )
            assert (
                c.scalar(
                    text(
                        "SELECT state FROM gmi.model_recovery_jobs "
                        "WHERE operation_id=:op"
                    ),
                    dict(op=receipt.target.operation_id),
                )
                == "provisioned"
            )
            tx.rollback()
        assert snapshot_data(admin) == claimed

    # Expiry cannot be turned into zero-cost settlement or a fresh claim.
    with admin.connect() as c:
        tx = c.begin()
        c.execute(
            text(
                "UPDATE gmi.administration_recovery_checks "
                "SET issued_at=issued_at-interval '2 minutes',"
                "expires_at=expires_at-interval '2 minutes' WHERE request_id=:request"
            ),
            values,
        )
        c.execute(text("SET LOCAL ROLE gmi_operator_runtime"))
        assert identity.invoke(c, actor, FINISH, finish) is False
        assert identity.invoke(c, actor, CLAIM, values) is None
        tx.rollback()
    assert snapshot_data(admin) == claimed

    with authorization_scope(actor):
        assert store.finish_recovery(receipt, lease, result)
        assert (
            store.read_recovery_status(receipt.request_id).outcome == "terminal_usage"
        )
    settled = snapshot_data(admin)
    with authorization_scope(actor):
        assert store.finish_recovery(receipt, lease, result)
        assert store.claim_recovery(receipt) is None
    assert snapshot_data(admin) == settled
    with admin.connect() as c:
        actual = c.execute(
            text(
                "SELECT held_units,spent_units,active_count,max_active "
                "FROM gmi.research_cost_control"
            )
        ).one()
        assert tuple(actual) == (0, result.evidence.amount_usd_nano, 0, 2)
        owner = c.execute(
            text(
                "SELECT held_units,spent_units,active_count "
                "FROM gmi.research_cost_owners WHERE owner_user_id=:o"
            ),
            dict(o=ordinary.owner),
        ).one()
        assert tuple(owner) == (0, result.evidence.amount_usd_nano, 0)
        assert c.scalar(text("SELECT count(*) FROM gmi.model_cost_recoveries")) == 1
        job = c.execute(
            text(
                "SELECT state,attempts,provisioned_units FROM gmi.model_recovery_jobs "
                "WHERE operation_id=:op"
            ),
            dict(op=receipt.target.operation_id),
        ).one()
        assert tuple(job) == ("settled", 4, 300)
    return dict(
        manual_review_single_committed_lease=True,
        manual_review_automatic_shared_flight=True,
        manual_review_revocation_and_binding_fences=True,
        manual_review_unknown_and_expiry_keep_fees=True,
        manual_review_exactly_once_bound_settlement=True,
        manual_review_no_second_slot_release=True,
        manual_review_no_automatic_budget_reset=True,
        synthetic_provider_lookups=lookup.calls,
    )

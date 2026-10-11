"""Rolled-back synthetic time/ledger boundaries for native manual review."""

import json
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.administration_recovery import ManualRecoveryPreview
from tools.verification import administration_identity_cases as identity
from tools.verification.native_identity_pg import snapshot_data

READ = text(
    "SELECT gmi.read_administration_recovery(:owner,:incident,:kind,:operation,:stage)"
)
REQUEST = text(
    "SELECT gmi.request_administration_recovery"
    "(:owner,:request,:incident,:kind,:operation,:stage,:snapshot,:reason)"
)


def verify(admin, actor, values):
    before = snapshot_data(admin)
    cases = [
        (
            "execution_active",
            [
                "UPDATE gmi.report_translation_attempts SET slot_released=false "
                "WHERE attempt_id=:operation"
            ],
        ),
        (
            "no_held_cost",
            [
                "UPDATE gmi.report_translation_attempts "
                "SET progress='failed_before_dispatch',dispatched_at=NULL "
                "WHERE attempt_id=:operation"
            ],
        ),
        (
            "response_unavailable",
            [
                "UPDATE gmi.model_executions SET response_id=NULL,"
                "observation=NULL,remote_status='unknown' "
                "WHERE kind=:kind AND operation_id=:operation AND stage=:stage"
            ],
        ),
        (
            "automatic_recovery_active",
            [
                "UPDATE gmi.model_recovery_jobs SET state='waiting',attempts=0,"
                "isolated_at=current_timestamp,"
                "deadline=current_timestamp+interval '24 hours',"
                "next_at=current_timestamp,provisioned_at=NULL,provisioned_units=0 "
                "WHERE kind=:kind AND operation_id=:operation AND stage=:stage"
            ],
        ),
        (
            "automatic_recovery_active",
            [
                "UPDATE gmi.model_recovery_jobs SET state='leased',"
                "lease_id=:lease,lease_expires=clock_timestamp()+interval '60 seconds' "
                "WHERE kind=:kind AND operation_id=:operation AND stage=:stage"
            ],
        ),
        (
            "review_cooldown",
            [
                "UPDATE gmi.administration_recovery_requests "
                "SET requested_at=requested_at-interval '6 minutes',"
                "expires_at=expires_at-interval '6 minutes' WHERE request_id=:existing"
            ],
        ),
        (
            "review_limit",
            [
                "UPDATE gmi.administration_recovery_requests "
                "SET requested_at=requested_at-interval '2 hours',"
                "expires_at=expires_at-interval '2 hours' WHERE request_id=:existing",
                "INSERT INTO gmi.administration_recovery_requests "
                "SELECT gen_random_uuid(),actor_user_id,owner_user_id,incident_id,"
                "kind,operation_id,stage,n,session_id,grant_revision,binding_sha256,"
                "request,receipt,"
                "requested_at-make_interval(hours=>n),"
                "expires_at-make_interval(hours=>n) "
                "FROM gmi.administration_recovery_requests "
                "CROSS JOIN generate_series(2,4) n "
                "WHERE request_id=:existing",
                "INSERT INTO gmi.administration_recovery_checks(request_id) "
                "SELECT request_id FROM gmi.administration_recovery_requests "
                "WHERE attempt>1",
            ],
        ),
    ]
    for expected, changes in cases:
        with admin.connect() as c:
            transaction = c.begin()
            parameters = {
                **values,
                "existing": values["request"],
                "lease": uuid4(),
                "request": uuid4(),
            }
            try:
                for command in changes:
                    c.execute(text(command), parameters)
                state = ManualRecoveryPreview.model_validate_json(
                    json.dumps(identity.invoke(c, actor, READ, parameters))
                )
                assert state.refusal == expected, (expected, state.refusal)
                identity.refused(
                    c,
                    actor,
                    REQUEST,
                    {**parameters, "snapshot": state.snapshot_sha256},
                )
            finally:
                if transaction.is_active:
                    transaction.rollback()
        assert snapshot_data(admin) == before
    return len(cases)

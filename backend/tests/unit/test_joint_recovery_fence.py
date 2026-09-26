"""Each authorized recovery uses its own immutable operation/manifest/grant triple."""

from __future__ import annotations

from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_configuration import (
    ONE_ROOT_RECOVERY_RUNS,
    JointConfiguration,
    JointOneRootAuthorization,
)
from game_market_intel.research_reports.joint_contract import JointStop
from tools.verification.joint_one_root_fixtures import hk_configuration, hk_scope


@pytest.mark.parametrize("operation,manifest,grant", ONE_ROOT_RECOVERY_RUNS)
def test_recovery_tuple_is_exact_and_preserves_game_binding(
    operation: UUID, manifest: UUID, grant: UUID
) -> None:
    scope = hk_scope()
    base = hk_configuration(scope)
    assert base.one_root is not None
    data = base.one_root.model_dump()
    data.update(operation_id=operation, opencritic_grant_id=grant)
    authorization = JointOneRootAuthorization.model_validate(data)
    config = JointConfiguration(
        manifest_id=manifest,
        scope=scope,
        configured_streams=base.configured_streams,
        one_root=authorization,
    )
    assert config.one_root is authorization
    authorization.require_run(scope, manifest, operation, grant)
    for other_operation, other_manifest, other_grant in ONE_ROOT_RECOVERY_RUNS:
        if other_operation == operation:
            continue
        with pytest.raises(ValidationError):
            JointOneRootAuthorization.model_validate(
                {**data, "opencritic_grant_id": other_grant}
            )
        with pytest.raises(JointStop):
            authorization.require_run(scope, other_manifest, operation, grant)
        with pytest.raises(JointStop):
            authorization.require_run(scope, manifest, other_operation, grant)
    wrong_game = scope.model_dump()
    wrong_game["research_object"]["title"] = "Different game"
    with pytest.raises((ValidationError, JointStop)):
        authorization.require_scope(type(scope).model_validate(wrong_game))

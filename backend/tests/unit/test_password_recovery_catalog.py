"""Receiver catalog admission keeps the four-function grant boundary."""

from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql import password_recovery_catalog as catalog
from game_market_intel.storage.postgresql import report_family_catalog as report_catalog


@pytest.mark.parametrize(
    "profile",
    [
        "market",
        "verified",
        "recovery",
        "coverage",
        "disposition",
        "intake",
        "continuation",
        "cited",
        "reviewed",
        "transfer",
        "acquisition",
        "draft",
        "review_transfer",
        "key_order",
        "recheck_transfer",
        "standing_delivery",
        "sealed_pair",
        "lookup_retry",
        "source_lease",
        "observer_retry",
        "comparison_resume",
        "citation_recovery",
        "dispatch_recovery",
        "registered_recovery",
        "standing_extension",
        "operator_recovery",
        "seal_recovery",
        "third_recovery",
        "frozen_segments",
        "independent_panel",
        "combined_panel",
        "ordered_panel",
        "citation_panel",
        "replacement_panel",
        "choice_panel",
        "panel_execution",
        "panel_inline",
        "panel_blocks",
        "panel_renewal",
        "panel_recovery",
        "panel_retirement",
        "standing_followon",
        "review_preparation",
        "observation_validity",
        "standing_final",
        "standing_continuation",
        "standing_successor",
        "standing_resume",
        "standing_reentry",
        "standing_return",
        "position_zero",
        "standing_tenth",
        "standing_eleventh",
        "standing_twelfth",
        "standing_successions",
        "standing_expired",
        "standing_replacement",
    ],
)
def test_current_password_profiles_stop_after_exact_catalog_check(profile: str) -> None:
    from game_market_intel.storage.postgresql import (
        acquisition_catalog,
        choice_panel_catalog,
        citation_panel_catalog,
        citation_recovery_catalog,
        cited_catalog,
        combined_panel_catalog,
        comparison_resume_catalog,
        continuation_catalog,
        coverage_editions_catalog,
        dispatch_recovery_catalog,
        disposition_catalog,
        draft_catalog,
        frozen_segments_catalog,
        independent_panel_catalog,
        intake_catalog,
        key_order_catalog,
        lookup_retry_catalog,
        market_version_catalog,
        observation_validity_catalog,
        observer_retry_catalog,
        operator_recovery_catalog,
        ordered_panel_catalog,
        panel_blocks_catalog,
        panel_execution_catalog,
        panel_inline_catalog,
        panel_recovery_catalog,
        panel_renewal_catalog,
        panel_retirement_catalog,
        position_zero_catalog,
        reading_recovery_catalog,
        recheck_transfer_catalog,
        registered_recovery_catalog,
        replacement_panel_catalog,
        review_preparation_catalog,
        review_transfer_catalog,
        reviewed_catalog,
        seal_recovery_catalog,
        sealed_pair_catalog,
        source_lease_catalog,
        standing_continuation_catalog,
        standing_delivery_catalog,
        standing_eleventh_catalog,
        standing_expired_catalog,
        standing_extension_catalog,
        standing_final_catalog,
        standing_followon_catalog,
        standing_reentry_catalog,
        standing_replacement_catalog,
        standing_resume_catalog,
        standing_return_catalog,
        standing_successions_catalog,
        standing_successor_catalog,
        standing_tenth_catalog,
        standing_twelfth_catalog,
        third_recovery_catalog,
        transfer_catalog,
        verified_reading_catalog,
    )

    target = {
        "market": market_version_catalog,
        "verified": verified_reading_catalog,
        "recovery": reading_recovery_catalog,
        "coverage": coverage_editions_catalog,
        "disposition": disposition_catalog,
        "intake": intake_catalog,
        "continuation": continuation_catalog,
        "cited": cited_catalog,
        "reviewed": reviewed_catalog,
        "transfer": transfer_catalog,
        "acquisition": acquisition_catalog,
        "draft": draft_catalog,
        "review_transfer": review_transfer_catalog,
        "key_order": key_order_catalog,
        "recheck_transfer": recheck_transfer_catalog,
        "standing_delivery": standing_delivery_catalog,
        "sealed_pair": sealed_pair_catalog,
        "lookup_retry": lookup_retry_catalog,
        "source_lease": source_lease_catalog,
        "observer_retry": observer_retry_catalog,
        "comparison_resume": comparison_resume_catalog,
        "citation_recovery": citation_recovery_catalog,
        "dispatch_recovery": dispatch_recovery_catalog,
        "registered_recovery": registered_recovery_catalog,
        "standing_extension": standing_extension_catalog,
        "operator_recovery": operator_recovery_catalog,
        "seal_recovery": seal_recovery_catalog,
        "third_recovery": third_recovery_catalog,
        "frozen_segments": frozen_segments_catalog,
        "independent_panel": independent_panel_catalog,
        "combined_panel": combined_panel_catalog,
        "ordered_panel": ordered_panel_catalog,
        "citation_panel": citation_panel_catalog,
        "replacement_panel": replacement_panel_catalog,
        "choice_panel": choice_panel_catalog,
        "panel_execution": panel_execution_catalog,
        "panel_inline": panel_inline_catalog,
        "panel_blocks": panel_blocks_catalog,
        "panel_renewal": panel_renewal_catalog,
        "panel_recovery": panel_recovery_catalog,
        "panel_retirement": panel_retirement_catalog,
        "standing_followon": standing_followon_catalog,
        "review_preparation": review_preparation_catalog,
        "observation_validity": observation_validity_catalog,
        "standing_final": standing_final_catalog,
        "standing_continuation": standing_continuation_catalog,
        "standing_successor": standing_successor_catalog,
        "standing_resume": standing_resume_catalog,
        "standing_reentry": standing_reentry_catalog,
        "standing_return": standing_return_catalog,
        "position_zero": position_zero_catalog,
        "standing_tenth": standing_tenth_catalog,
        "standing_eleventh": standing_eleventh_catalog,
        "standing_twelfth": standing_twelfth_catalog,
        "standing_successions": standing_successions_catalog,
        "standing_expired": standing_expired_catalog,
        "standing_replacement": standing_replacement_catalog,
    }[profile]
    connection = MagicMock()
    with patch.object(target, "admit_catalog") as exact:
        catalog.admit_password_catalog(connection, revision=target.CONTRACT)
        exact.assert_called_once_with(connection)
        exact.side_effect = ValueError("Changed catalog")
        with pytest.raises(ValueError, match="Changed catalog"):
            catalog.admit_password_catalog(connection, revision=target.CONTRACT)
    connection.execute.assert_not_called()


@pytest.mark.parametrize(
    "profile",
    [
        "ordered_panel",
        "citation_panel",
        "replacement_panel",
        "choice_panel",
        "panel_execution",
        "panel_inline",
        "panel_blocks",
        "panel_renewal",
        "panel_recovery",
        "panel_retirement",
        "standing_followon",
        "review_preparation",
        "observation_validity",
        "standing_final",
        "standing_continuation",
        "standing_successor",
        "standing_resume",
        "standing_reentry",
        "standing_return",
        "position_zero",
        "standing_tenth",
        "standing_eleventh",
        "standing_twelfth",
        "standing_successions",
        "standing_expired",
        "standing_replacement",
    ],
)
def test_password_snapshot_uses_the_expanded_inventory(profile: str) -> None:
    from game_market_intel.storage.postgresql import (
        choice_panel_catalog,
        citation_panel_catalog,
        observation_validity_catalog,
        ordered_panel_catalog,
        panel_blocks_catalog,
        panel_execution_catalog,
        panel_inline_catalog,
        panel_recovery_catalog,
        panel_renewal_catalog,
        panel_retirement_catalog,
        position_zero_catalog,
        replacement_panel_catalog,
        review_preparation_catalog,
        standing_continuation_catalog,
        standing_eleventh_catalog,
        standing_expired_catalog,
        standing_final_catalog,
        standing_followon_catalog,
        standing_reentry_catalog,
        standing_replacement_catalog,
        standing_resume_catalog,
        standing_return_catalog,
        standing_successions_catalog,
        standing_successor_catalog,
        standing_tenth_catalog,
        standing_twelfth_catalog,
    )

    target = {
        "ordered_panel": ordered_panel_catalog,
        "citation_panel": citation_panel_catalog,
        "replacement_panel": replacement_panel_catalog,
        "choice_panel": choice_panel_catalog,
        "panel_execution": panel_execution_catalog,
        "panel_inline": panel_inline_catalog,
        "panel_blocks": panel_blocks_catalog,
        "panel_renewal": panel_renewal_catalog,
        "panel_recovery": panel_recovery_catalog,
        "panel_retirement": panel_retirement_catalog,
        "standing_followon": standing_followon_catalog,
        "review_preparation": review_preparation_catalog,
        "observation_validity": observation_validity_catalog,
        "standing_final": standing_final_catalog,
        "standing_continuation": standing_continuation_catalog,
        "standing_successor": standing_successor_catalog,
        "standing_resume": standing_resume_catalog,
        "standing_reentry": standing_reentry_catalog,
        "standing_return": standing_return_catalog,
        "position_zero": position_zero_catalog,
        "standing_tenth": standing_tenth_catalog,
        "standing_eleventh": standing_eleventh_catalog,
        "standing_twelfth": standing_twelfth_catalog,
        "standing_successions": standing_successions_catalog,
        "standing_expired": standing_expired_catalog,
        "standing_replacement": standing_replacement_catalog,
    }[profile]
    connection = MagicMock()
    with patch.object(target, "snapshot") as snapshot:
        result = catalog.password_catalog_snapshot(connection, revision=target.CONTRACT)
        snapshot.assert_called_once_with(connection)
        assert result is snapshot.return_value
    connection.execute.assert_not_called()


@pytest.mark.parametrize(
    "profile",
    [
        "comparison_resume",
        "citation_recovery",
        "dispatch_recovery",
        "registered_recovery",
        "standing_extension",
        "operator_recovery",
        "seal_recovery",
        "third_recovery",
        "frozen_segments",
        "independent_panel",
        "combined_panel",
        "ordered_panel",
        "citation_panel",
        "replacement_panel",
        "choice_panel",
        "panel_execution",
        "panel_inline",
        "panel_blocks",
        "panel_renewal",
        "panel_recovery",
        "panel_retirement",
        "standing_followon",
        "review_preparation",
        "observation_validity",
        "standing_final",
        "standing_continuation",
        "standing_successor",
        "standing_resume",
        "standing_reentry",
        "standing_return",
        "position_zero",
        "standing_tenth",
        "standing_eleventh",
        "standing_twelfth",
        "standing_successions",
        "standing_expired",
        "standing_replacement",
    ],
)
def test_recovery_catalogs_cannot_substitute(profile: str) -> None:
    from game_market_intel.storage.postgresql import (
        account_disablement,
        administration_operator_catalog,
        choice_panel_catalog,
        citation_panel_catalog,
        citation_recovery_catalog,
        combined_panel_catalog,
        comparison_resume_catalog,
        controlled_policy_catalog,
        dispatch_recovery_catalog,
        frozen_segments_catalog,
        independent_panel_catalog,
        model_capacity_catalog,
        observation_validity_catalog,
        operator_recovery_catalog,
        ordered_panel_catalog,
        panel_blocks_catalog,
        panel_execution_catalog,
        panel_inline_catalog,
        panel_recovery_catalog,
        panel_renewal_catalog,
        panel_retirement_catalog,
        position_zero_catalog,
        registered_recovery_catalog,
        replacement_panel_catalog,
        review_preparation_catalog,
        seal_recovery_catalog,
        security_contract,
        standing_continuation_catalog,
        standing_eleventh_catalog,
        standing_expired_catalog,
        standing_extension_catalog,
        standing_final_catalog,
        standing_followon_catalog,
        standing_reentry_catalog,
        standing_replacement_catalog,
        standing_resume_catalog,
        standing_return_catalog,
        standing_successions_catalog,
        standing_successor_catalog,
        standing_tenth_catalog,
        standing_twelfth_catalog,
        third_recovery_catalog,
        wait_verification_catalog,
    )

    profiles = {
        "comparison_resume": comparison_resume_catalog,
        "citation_recovery": citation_recovery_catalog,
        "dispatch_recovery": dispatch_recovery_catalog,
        "registered_recovery": registered_recovery_catalog,
        "standing_extension": standing_extension_catalog,
        "operator_recovery": operator_recovery_catalog,
        "seal_recovery": seal_recovery_catalog,
        "third_recovery": third_recovery_catalog,
        "frozen_segments": frozen_segments_catalog,
        "independent_panel": independent_panel_catalog,
        "combined_panel": combined_panel_catalog,
        "ordered_panel": ordered_panel_catalog,
        "citation_panel": citation_panel_catalog,
        "replacement_panel": replacement_panel_catalog,
        "choice_panel": choice_panel_catalog,
        "panel_execution": panel_execution_catalog,
        "panel_inline": panel_inline_catalog,
        "panel_blocks": panel_blocks_catalog,
        "panel_renewal": panel_renewal_catalog,
        "panel_recovery": panel_recovery_catalog,
        "panel_retirement": panel_retirement_catalog,
        "standing_followon": standing_followon_catalog,
        "review_preparation": review_preparation_catalog,
        "observation_validity": observation_validity_catalog,
        "standing_final": standing_final_catalog,
        "standing_continuation": standing_continuation_catalog,
        "standing_successor": standing_successor_catalog,
        "standing_resume": standing_resume_catalog,
        "standing_reentry": standing_reentry_catalog,
        "standing_return": standing_return_catalog,
        "position_zero": position_zero_catalog,
        "standing_tenth": standing_tenth_catalog,
        "standing_eleventh": standing_eleventh_catalog,
        "standing_twelfth": standing_twelfth_catalog,
        "standing_successions": standing_successions_catalog,
        "standing_expired": standing_expired_catalog,
        "standing_replacement": standing_replacement_catalog,
    }
    selected = profiles[profile]
    other = (
        comparison_resume_catalog
        if selected is citation_recovery_catalog
        else citation_recovery_catalog
    )
    connection = MagicMock()
    with (
        patch.object(
            security_contract, "latest_security_profile", return_value=selected.CONTRACT
        ),
        patch.object(other, "admit_catalog") as fallback,
    ):
        for admit in (
            controlled_policy_catalog.admit_administration_version,
            model_capacity_catalog.admit_product_job_catalog,
            wait_verification_catalog.admit_supported_web_wait_catalog,
        ):
            with patch.object(selected, "admit_catalog") as exact:
                admit(connection)
                exact.assert_called_once_with(connection)
                exact.side_effect = ValueError("Changed catalog")
                with pytest.raises(ValueError, match="Changed catalog"):
                    admit(connection)
        fallback.assert_not_called()
    with patch.object(
        administration_operator_catalog, "admit_operator_administration_catalog"
    ) as operator:
        account_disablement._password_catalog(connection, selected.CONTRACT)
        operator.assert_called_once()
        for name in profiles:
            assert operator.call_args.kwargs[name] is (name == profile)
    for conflict in profiles.keys() - {profile}:
        with pytest.raises(ValueError, match="ambiguous"):
            administration_operator_catalog.admit_operator_administration_catalog(
                connection, **{profile: True, conflict: True}
            )
    connection.execute.assert_not_called()


@pytest.mark.parametrize(
    ("transition_present", "revision"),
    [(False, "r5ps0017"), (True, "r1lm0018"), (True, "r4oc0019")],
)
def test_receiver_selects_catalog_profile_without_revision_execute(
    transition_present: bool, revision: str
) -> None:
    connection = MagicMock()
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value = connection
    statements: list[str] = []

    def execute(statement: object) -> MagicMock:
        sql = str(statement)
        statements.append(sql)
        result = MagicMock()
        if "current_user=session_user" in sql:
            result.one.return_value = (True, True, False, False, False, False, False)
        elif "FROM pg_auth_members" in sql:
            result.all.return_value = [
                ("gmi_password_receiver_runtime", True, False, False)
            ]
        elif "gmi_password_function_owner" in sql:
            result.all.return_value = [
                (
                    "gmi_password_function_owner",
                    False,
                    False,
                    False,
                    False,
                    False,
                    False,
                ),
                (
                    "gmi_password_receiver_runtime",
                    False,
                    False,
                    False,
                    False,
                    False,
                    False,
                ),
            ]
        elif "has_any_column_privilege" in sql:
            result.scalar_one.return_value = False
        elif "has_function_privilege" in sql:
            result.scalars.return_value.all.return_value = [
                "apply_password_change",
                "inspect_password_change",
                "password_policy_lock",
                "password_policy_state",
            ]
        elif "to_regclass('gmi.research_cost_policy_transitions')" in sql:
            result.scalar_one.return_value = transition_present
        elif "to_regclass('gmi.session_policy_transition')" in sql:
            result.scalar_one.return_value = False
        elif "to_regclass('gmi.password_revalidation_policy')" in sql:
            result.scalar_one.return_value = False
        elif "to_regprocedure('gmi.expand_password_revalidation(uuid,uuid)')" in sql:
            result.scalar_one.return_value = False
        elif sql not in {
            "SET TRANSACTION READ ONLY",
            "SET LOCAL statement_timeout = '5s'",
        }:
            raise AssertionError(f"Unexpected receiver SQL: {sql}")
        return result

    connection.execute.side_effect = execute
    with (
        patch.object(catalog, "admit_password_catalog") as admission,
        patch.object(
            report_catalog,
            "report_family_catalog_digest",
            return_value=report_catalog.REPORT_CHECK_PROFILES[revision],
        ) as digest,
    ):
        catalog.admit_password_receiver(engine)
    admission.assert_called_once_with(connection, revision=revision)
    if transition_present:
        digest.assert_called_once_with(connection)
    else:
        digest.assert_not_called()
    assert not any("research_cost_revision()" in sql for sql in statements)


@pytest.mark.parametrize(
    ("revision", "digest"),
    [
        ("r5ps0017", catalog.PASSWORD_CATALOG_SHA256),
        ("r1lm0018", catalog.TRANSITION_CATALOG_SHA256),
        ("r4oc0019", catalog.OPENCRITIC_CATALOG_SHA256),
    ],
)
def test_receiver_revision_override_still_requires_exact_fingerprint(
    revision: str, digest: str
) -> None:
    connection = MagicMock()
    with (
        patch.object(catalog, "password_catalog_snapshot", return_value={}) as snapshot,
        patch.object(catalog, "catalog_fingerprint", return_value=digest),
    ):
        catalog.admit_password_catalog(connection, revision=revision)
    connection.execute.assert_not_called()
    snapshot.assert_called_once_with(connection, revision=revision)


def test_receiver_revision_override_rejects_wrong_fingerprint() -> None:
    connection = MagicMock()
    with (
        patch.object(catalog, "password_catalog_snapshot", return_value={}),
        patch.object(catalog, "catalog_fingerprint", return_value="0" * 64),
    ):
        with pytest.raises(ValueError, match="catalog is incompatible"):
            catalog.admit_password_catalog(connection, revision="r1lm0018")
    connection.execute.assert_not_called()

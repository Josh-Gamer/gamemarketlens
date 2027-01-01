"""Exercise one approved migration on its quiescent predecessor task DB.

The migration maintainer uses the offline task-PG fixture with assertions
enabled. Only the fixture can commit and compare protected rows on a new
connection. These checks always roll back, even on success.
"""

from types import ModuleType

from sqlalchemy.engine import Connection, Engine

from alembic import command
from game_market_intel.storage.postgresql import acquisition_catalog as acquisition
from game_market_intel.storage.postgresql import choice_panel_catalog as choice_panel
from game_market_intel.storage.postgresql import (
    citation_panel_catalog as citation_panel,
)
from game_market_intel.storage.postgresql import (
    citation_recovery_catalog as citation_recovery,
)
from game_market_intel.storage.postgresql import cited_catalog as cited
from game_market_intel.storage.postgresql import (
    combined_panel_catalog as combined_panel,
)
from game_market_intel.storage.postgresql import (
    comparison_resume_catalog as comparison_resume,
)
from game_market_intel.storage.postgresql import (
    continuation_catalog as continuation,
)
from game_market_intel.storage.postgresql import (
    coverage_editions_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    dispatch_recovery_catalog as dispatch_recovery,
)
from game_market_intel.storage.postgresql import disposition_catalog as disposition
from game_market_intel.storage.postgresql import draft_catalog as draft
from game_market_intel.storage.postgresql import evaluation_catalog as candidate
from game_market_intel.storage.postgresql import (
    frozen_segments_catalog as frozen_segments,
)
from game_market_intel.storage.postgresql import (
    independent_panel_catalog as independent_panel,
)
from game_market_intel.storage.postgresql import intake_catalog as intake
from game_market_intel.storage.postgresql import (
    inventory_transfer_catalog as inventory_transfer,
)
from game_market_intel.storage.postgresql import key_order_catalog as key_order
from game_market_intel.storage.postgresql import lookup_catalog as lookup
from game_market_intel.storage.postgresql import lookup_retry_catalog as lookup_retry
from game_market_intel.storage.postgresql import (
    observation_validity_catalog as observation_validity,
)
from game_market_intel.storage.postgresql import (
    observer_retry_catalog as observer_retry,
)
from game_market_intel.storage.postgresql import (
    operator_recovery_catalog as operator_recovery,
)
from game_market_intel.storage.postgresql import (
    ordered_panel_catalog as ordered_panel,
)
from game_market_intel.storage.postgresql import (
    panel_blocks_catalog as panel_blocks,
)
from game_market_intel.storage.postgresql import (
    panel_execution_catalog as panel_execution,
)
from game_market_intel.storage.postgresql import (
    panel_inline_catalog as panel_inline,
)
from game_market_intel.storage.postgresql import (
    panel_recovery_catalog as panel_recovery,
)
from game_market_intel.storage.postgresql import (
    panel_renewal_catalog as panel_renewal,
)
from game_market_intel.storage.postgresql import (
    panel_retirement_catalog as panel_retirement,
)
from game_market_intel.storage.postgresql import position_zero_catalog as position_zero
from game_market_intel.storage.postgresql import product_observation_catalog as product
from game_market_intel.storage.postgresql import provider_catalog as provider
from game_market_intel.storage.postgresql import recheck_catalog as recheck
from game_market_intel.storage.postgresql import (
    recheck_transfer_catalog as scoped_review,
)
from game_market_intel.storage.postgresql import (
    registered_recovery_catalog as registered_recovery,
)
from game_market_intel.storage.postgresql import (
    replacement_panel_catalog as replacement_panel,
)
from game_market_intel.storage.postgresql import resume_catalog as resume
from game_market_intel.storage.postgresql import (
    review_preparation_catalog as review_preparation,
)
from game_market_intel.storage.postgresql import (
    review_transfer_catalog as review_transfer,
)
from game_market_intel.storage.postgresql import reviewed_catalog as reviewed
from game_market_intel.storage.postgresql import revisit_catalog as revisit
from game_market_intel.storage.postgresql import seal_recovery_catalog as seal_recovery
from game_market_intel.storage.postgresql import sealed_pair_catalog as sealed_pair
from game_market_intel.storage.postgresql import search_catalog as search
from game_market_intel.storage.postgresql import source_checkpoint_catalog as recovery
from game_market_intel.storage.postgresql import source_lease_catalog as source_lease
from game_market_intel.storage.postgresql import standing_catalog as standing
from game_market_intel.storage.postgresql import (
    standing_continuation_catalog as standing_continuation,
)
from game_market_intel.storage.postgresql import (
    standing_delivery_catalog as client_delivery,
)
from game_market_intel.storage.postgresql import (
    standing_eleventh_catalog as standing_eleventh,
)
from game_market_intel.storage.postgresql import (
    standing_expired_catalog as standing_expired,
)
from game_market_intel.storage.postgresql import (
    standing_extension_catalog as standing_extension,
)
from game_market_intel.storage.postgresql import (
    standing_final_catalog as standing_final,
)
from game_market_intel.storage.postgresql import (
    standing_followon_catalog as standing_followon,
)
from game_market_intel.storage.postgresql import (
    standing_reentry_catalog as standing_reentry,
)
from game_market_intel.storage.postgresql import (
    standing_replacement_catalog as standing_replacement,
)
from game_market_intel.storage.postgresql import (
    standing_resume_catalog as standing_resume,
)
from game_market_intel.storage.postgresql import (
    standing_return_catalog as standing_return,
)
from game_market_intel.storage.postgresql import (
    standing_successions_catalog as standing_successions,
)
from game_market_intel.storage.postgresql import (
    standing_successor_catalog as standing_successor,
)
from game_market_intel.storage.postgresql import (
    standing_tenth_catalog as standing_tenth,
)
from game_market_intel.storage.postgresql import (
    standing_twelfth_catalog as standing_twelfth,
)
from game_market_intel.storage.postgresql import (
    third_recovery_catalog as third_recovery,
)
from game_market_intel.storage.postgresql import transfer_catalog as transfer
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.database_diagnostics import Stage, capture
from tools.database_migration import DISPATCH_CLOSEOUT
from tools.database_plan import checksum
from tools.verification import postgresql_foundation as pg
from tools.verification.commercial_catalog_equivalence import verify as verify_parity
from tools.verification.migration_rehearsal import _target, rollback_only
from tools.verification.offline_isolation import attest_offline_cli_guards

__all__ = [
    "candidate",
    "cited",
    "reviewed",
    "transfer",
    "acquisition",
    "draft",
    "recheck",
    "resume",
    "revisit",
    "inventory_transfer",
    "review_transfer",
    "key_order",
    "scoped_review",
    "client_delivery",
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
    "panel_blocks",
    "panel_execution",
    "panel_inline",
    "panel_recovery",
    "panel_renewal",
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
    "continuation",
    "disposition",
    "intake",
    "lookup",
    "prior",
    "product",
    "provider",
    "recovery",
    "search",
    "standing",
    "verify",
    "verify_checkpoints",
    "verify_cited",
    "verify_reviewed",
    "verify_transfer",
    "verify_acquisition",
    "verify_draft",
    "verify_recheck",
    "verify_resume",
    "verify_revisit",
    "verify_inventory_transfer",
    "verify_review_transfer",
    "verify_key_order",
    "verify_scoped_review",
    "verify_client_delivery",
    "verify_sealed_pair",
    "verify_lookup_retry",
    "verify_source_lease",
    "verify_observer_retry",
    "verify_comparison_resume",
    "verify_citation_recovery",
    "verify_dispatch_recovery",
    "verify_registered_recovery",
    "verify_standing_extension",
    "verify_operator_recovery",
    "verify_seal_recovery",
    "verify_third_recovery",
    "verify_frozen_segments",
    "verify_independent_panel",
    "verify_combined_panel",
    "verify_ordered_panel",
    "verify_citation_panel",
    "verify_replacement_panel",
    "verify_choice_panel",
    "verify_panel_blocks",
    "verify_panel_execution",
    "verify_panel_inline",
    "verify_panel_recovery",
    "verify_panel_renewal",
    "verify_panel_retirement",
    "verify_standing_followon",
    "verify_review_preparation",
    "verify_observation_validity",
    "verify_standing_final",
    "verify_standing_continuation",
    "verify_standing_successor",
    "verify_standing_resume",
    "verify_standing_reentry",
    "verify_standing_return",
    "verify_position_zero",
    "verify_standing_tenth",
    "verify_standing_eleventh",
    "verify_standing_twelfth",
    "verify_standing_successions",
    "verify_standing_expired",
    "verify_standing_replacement",
    "verify_continuation",
    "verify_disposition",
    "verify_intake",
    "verify_lookup",
    "verify_product_observation",
    "verify_provider",
    "verify_search",
    "verify_standing",
]


def _check(connection: Connection, contract: ModuleType) -> None:
    assert pg._current_revision(connection) == (contract.REVISION,)
    full = contract.snapshot(connection)
    compact = contract.snapshot(connection, compact=True)
    verify_parity(connection, full, compact)
    if (
        contract is position_zero
        or contract is standing_tenth
        or contract is standing_eleventh
        or contract is standing_twelfth
        or contract is standing_successions
        or contract is standing_expired
        or contract is standing_replacement
    ):
        expected = contract.measurements(connection)
        assert catalog_fingerprint(full) == expected.full
        assert catalog_fingerprint(compact) == expected.compact
    else:
        assert catalog_fingerprint(full) == contract.FULL_SHA256
        assert catalog_fingerprint(compact) == contract.COMPACT_SHA256
    contract.admit_catalog(connection)


def verify(migration: Engine) -> None:
    _exercise(migration, prior, candidate)


def verify_checkpoints(migration: Engine) -> None:
    _exercise(migration, candidate, recovery)


def verify_lookup(migration: Engine) -> None:
    _exercise(migration, recovery, lookup)


def verify_provider(migration: Engine) -> None:
    _exercise(migration, lookup, provider)


def verify_search(migration: Engine) -> None:
    _exercise(migration, provider, search)


def verify_product_observation(migration: Engine) -> None:
    _exercise(migration, search, product)


def verify_standing(migration: Engine) -> None:
    _exercise(migration, product, standing)


def verify_disposition(migration: Engine) -> None:
    _exercise(migration, standing, disposition)


def verify_intake(migration: Engine) -> None:
    _exercise(migration, disposition, intake)


def verify_continuation(migration: Engine) -> None:
    _exercise(migration, intake, continuation)


def verify_cited(migration: Engine) -> None:
    _exercise(migration, continuation, cited)


def verify_reviewed(migration: Engine) -> None:
    _exercise(migration, cited, reviewed)


def verify_transfer(migration: Engine) -> None:
    _exercise(migration, reviewed, transfer)


def verify_acquisition(migration: Engine) -> None:
    _exercise(migration, transfer, acquisition)


def verify_draft(migration: Engine) -> None:
    _exercise(migration, acquisition, draft)


def verify_recheck(migration: Engine) -> None:
    _exercise(migration, draft, recheck)


def verify_resume(migration: Engine) -> None:
    _exercise(migration, recheck, resume)


def verify_revisit(migration: Engine) -> None:
    _exercise(migration, resume, revisit)


def verify_inventory_transfer(migration: Engine) -> None:
    _exercise(migration, revisit, inventory_transfer)


def verify_review_transfer(migration: Engine) -> None:
    _exercise(migration, inventory_transfer, review_transfer)


def verify_key_order(migration: Engine) -> None:
    _exercise(migration, review_transfer, key_order)


def verify_scoped_review(migration: Engine) -> None:
    _exercise(migration, key_order, scoped_review)


def verify_client_delivery(migration: Engine) -> None:
    _exercise(migration, scoped_review, client_delivery)


def verify_sealed_pair(migration: Engine) -> None:
    _exercise(migration, client_delivery, sealed_pair)


def verify_lookup_retry(migration: Engine) -> None:
    _exercise(migration, sealed_pair, lookup_retry)


def verify_source_lease(migration: Engine) -> None:
    _exercise(migration, lookup_retry, source_lease)


def verify_observer_retry(migration: Engine) -> None:
    _exercise(migration, source_lease, observer_retry)


def verify_comparison_resume(migration: Engine) -> None:
    _exercise(migration, observer_retry, comparison_resume)


def verify_citation_recovery(migration: Engine) -> None:
    _exercise(migration, comparison_resume, citation_recovery)


def verify_dispatch_recovery(
    migration: Engine, *, closeout_seal: str | None = None
) -> None:
    _exercise(
        migration, citation_recovery, dispatch_recovery, closeout_seal=closeout_seal
    )


def verify_registered_recovery(migration: Engine) -> None:
    _exercise(migration, dispatch_recovery, registered_recovery)


def verify_standing_extension(migration: Engine) -> None:
    _exercise(migration, registered_recovery, standing_extension)


def verify_operator_recovery(migration: Engine) -> None:
    _exercise(migration, standing_extension, operator_recovery)


def verify_seal_recovery(migration: Engine) -> None:
    _exercise(migration, operator_recovery, seal_recovery)


def verify_third_recovery(migration: Engine) -> None:
    _exercise(migration, seal_recovery, third_recovery)


def verify_frozen_segments(migration: Engine) -> None:
    _exercise(migration, third_recovery, frozen_segments)


def verify_independent_panel(migration: Engine) -> None:
    _exercise(migration, frozen_segments, independent_panel)


def verify_combined_panel(migration: Engine) -> None:
    _exercise(migration, independent_panel, combined_panel)


def verify_ordered_panel(migration: Engine) -> None:
    _exercise(migration, combined_panel, ordered_panel)


def verify_citation_panel(migration: Engine) -> None:
    _exercise(migration, ordered_panel, citation_panel)


def verify_replacement_panel(migration: Engine) -> None:
    _exercise(migration, citation_panel, replacement_panel)


def verify_choice_panel(migration: Engine) -> None:
    _exercise(migration, replacement_panel, choice_panel)


def verify_panel_execution(migration: Engine) -> None:
    _exercise(migration, choice_panel, panel_execution)


def verify_panel_recovery(migration: Engine) -> None:
    _exercise(migration, panel_execution, panel_recovery)


def verify_panel_inline(migration: Engine) -> None:
    _exercise(migration, panel_recovery, panel_inline)


def verify_panel_blocks(migration: Engine) -> None:
    _exercise(migration, panel_inline, panel_blocks)


def verify_panel_renewal(migration: Engine) -> None:
    _exercise(migration, panel_blocks, panel_renewal)


def verify_panel_retirement(migration: Engine) -> None:
    _exercise(migration, panel_renewal, panel_retirement)


def verify_standing_followon(migration: Engine) -> None:
    _exercise(migration, panel_retirement, standing_followon)


def verify_review_preparation(migration: Engine) -> None:
    _exercise(migration, standing_followon, review_preparation)


def verify_observation_validity(migration: Engine) -> None:
    _exercise(migration, review_preparation, observation_validity)


def verify_standing_final(migration: Engine) -> None:
    _exercise(migration, observation_validity, standing_final)


def verify_standing_continuation(migration: Engine) -> None:
    _exercise(migration, standing_final, standing_continuation)


def verify_standing_successor(migration: Engine) -> None:
    _exercise(migration, standing_continuation, standing_successor)


def verify_standing_resume(migration: Engine) -> None:
    _exercise(migration, standing_successor, standing_resume)


def verify_standing_reentry(migration: Engine) -> None:
    _exercise(migration, standing_resume, standing_reentry)


def verify_standing_return(migration: Engine) -> None:
    _exercise(migration, standing_reentry, standing_return)


def verify_position_zero(migration: Engine) -> None:
    _exercise(migration, standing_return, position_zero)


def verify_standing_tenth(migration: Engine) -> None:
    _exercise(migration, position_zero, standing_tenth)


def verify_standing_eleventh(migration: Engine) -> None:
    _exercise(migration, standing_tenth, standing_eleventh)


def verify_standing_twelfth(migration: Engine) -> None:
    _exercise(migration, standing_eleventh, standing_twelfth)


def verify_standing_successions(migration: Engine) -> None:
    _exercise(migration, standing_twelfth, standing_successions)


def verify_standing_expired(migration: Engine) -> None:
    _exercise(migration, standing_successions, standing_expired)


def verify_standing_replacement(migration: Engine) -> None:
    _exercise(migration, standing_expired, standing_replacement)


# Frozen compatibility set. New migration pairs require grouped measurements.
LEGACY_PAIRS = (
    (prior, candidate),
    (candidate, recovery),
    (recovery, lookup),
    (lookup, provider),
    (provider, search),
    (search, product),
    (product, standing),
    (standing, disposition),
    (disposition, intake),
    (intake, continuation),
    (continuation, cited),
    (cited, reviewed),
    (reviewed, transfer),
    (transfer, acquisition),
    (acquisition, draft),
    (draft, recheck),
    (recheck, resume),
    (resume, revisit),
    (revisit, inventory_transfer),
)


def _closeout_upgrade(
    connection: Connection, before: ModuleType, after: ModuleType, seal: str
) -> None:
    """Use the same explicit Alembic handoff on both isolated passes."""
    if (
        before is not citation_recovery
        or after is not dispatch_recovery
        or type(seal) is not str
        or not checksum(seal)
    ):
        raise ValueError("Invalid isolated closeout plan.")
    attest_offline_cli_guards()
    database, login = _target(connection.engine)
    identity = connection.exec_driver_sql(
        "SELECT current_database(), session_user, current_user"
    ).one()
    if tuple(identity) != (database, login, login) or pg._current_revision(
        connection
    ) != (before.REVISION,):
        raise ValueError("Unconfirmed task database or predecessor.")
    config = pg._alembic_config(connection)
    config.attributes[DISPATCH_CLOSEOUT] = seal
    command.upgrade(config, after.REVISION)
    if DISPATCH_CLOSEOUT in config.attributes:
        raise ValueError("Closeout handoff was not consumed.")


def _exercise(
    migration: Engine,
    before: ModuleType,
    after: ModuleType,
    *,
    closeout_seal: str | None = None,
) -> None:
    with capture(Stage.SETUP):
        if (before, after) not in (
            *LEGACY_PAIRS,
            (inventory_transfer, review_transfer),
            (review_transfer, key_order),
            (key_order, scoped_review),
            (scoped_review, client_delivery),
            (client_delivery, sealed_pair),
            (sealed_pair, lookup_retry),
            (lookup_retry, source_lease),
            (source_lease, observer_retry),
            (observer_retry, comparison_resume),
            (comparison_resume, citation_recovery),
            (citation_recovery, dispatch_recovery),
            (dispatch_recovery, registered_recovery),
            (registered_recovery, standing_extension),
            (standing_extension, operator_recovery),
            (operator_recovery, seal_recovery),
            (seal_recovery, third_recovery),
            (third_recovery, frozen_segments),
            (frozen_segments, independent_panel),
            (independent_panel, combined_panel),
            (combined_panel, ordered_panel),
            (ordered_panel, citation_panel),
            (citation_panel, replacement_panel),
            (replacement_panel, choice_panel),
            (choice_panel, panel_execution),
            (panel_execution, panel_recovery),
            (panel_recovery, panel_inline),
            (panel_inline, panel_blocks),
            (panel_blocks, panel_renewal),
            (panel_renewal, panel_retirement),
            (panel_retirement, standing_followon),
            (standing_followon, review_preparation),
            (review_preparation, observation_validity),
            (observation_validity, standing_final),
            (standing_final, standing_continuation),
            (standing_continuation, standing_successor),
            (standing_successor, standing_resume),
            (standing_resume, standing_reentry),
            (standing_reentry, standing_return),
            (standing_return, position_zero),
            (position_zero, standing_tenth),
            (standing_tenth, standing_eleventh),
            (standing_eleventh, standing_twelfth),
            (standing_twelfth, standing_successions),
            (standing_successions, standing_expired),
            (standing_expired, standing_replacement),
        ):
            raise ValueError("Unexpected revision pair.")
    with rollback_only(migration) as connection:
        with capture(Stage.BEFORE):
            _check(connection, before)
        with capture(Stage.UPGRADE):
            if closeout_seal is None:
                command.upgrade(pg._alembic_config(connection), after.REVISION)
            else:
                _closeout_upgrade(connection, before, after, closeout_seal)
        with capture(Stage.AFTER):
            _check(connection, after)
            assert connection.in_transaction()
    with capture(Stage.READBACK), migration.connect() as connection:
        _check(connection, before)

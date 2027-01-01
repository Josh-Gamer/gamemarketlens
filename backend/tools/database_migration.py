"""Ordered migration coordinator for reviewed, in-process adapters only.

No SQL, secrets, workflow steps or service commands come from a request.
Each adapter owns its independent connection, identity and catalog queries,
transaction timeouts, and durable evidence. No production revision is armed
by installing this module.
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, Protocol
from uuid import UUID

from alembic.config import Config
from sqlalchemy import Connection

from game_market_intel.storage.postgresql import position_zero
from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import (
    Denied,
    Failure,
    Outcome,
    Role,
    Stage,
    capture,
    collect_diagnostics,
    diagnose,
    record_failure,
)
from tools.database_followon_return import FollowOnReturn
from tools.database_hosting import PlatformBudget, Verified, verify_confirmation
from tools.database_lifecycle import Lifecycle
from tools.database_panel_quiescence import PanelQuiescenceReturn
from tools.database_panel_return import PanelReturn
from tools.database_plan import (
    PREPARATION_CHECKS,
    RENEWAL_CHECKS,
    Authority,
    Purpose,
    checksum,
    digest,
)
from tools.database_reconciliation import Reconciliation
from tools.database_session import Target
from tools.database_succession_return import SuccessionReturn
from tools.database_suspension import (
    ConnectRecovery,
    RecoveryEvidence,
    ReleaseRecovery,
    SuspensionRecovery,
)
from tools.standing_extension import Extension
from tools.standing_followon import FollowOn

if TYPE_CHECKING:
    from game_market_intel.storage.postgresql.evaluation_panel_assessment import (
        Original,
    )
    from game_market_intel.storage.postgresql.panel_renewal_upgrade import (
        Preview as RenewalPreview,
    )
    from game_market_intel.storage.postgresql.panel_retirement_scope import Withdrawal
    from game_market_intel.storage.postgresql.replacement_panel_upgrade import Preview
    from game_market_intel.storage.postgresql.review_preparation_upgrade import (
        History as PreparationHistory,
    )
    from game_market_intel.storage.postgresql.standing_expired_upgrade import (
        History as ExpiredHistory,
    )
    from game_market_intel.storage.postgresql.standing_followon_upgrade import (
        History as StandingHistory,
    )


@dataclass(frozen=True)
class Catalog:
    revision: str
    contract: str
    full: str
    compact: str
    access: str

    @property
    def pins(self) -> tuple[str, str, str, str]:
        return self.revision, self.contract, self.full, self.compact


def _admitted(environment: str, before: Catalog, after: Catalog) -> bool:
    """Register the forward pair separately from the older isolated exercise."""
    from game_market_intel.storage.postgresql import (
        coverage_editions_catalog as new,
    )
    from game_market_intel.storage.postgresql import (
        reading_recovery_catalog as old,
    )

    if environment == "neon-production":
        from game_market_intel.storage.postgresql import (
            acquisition_catalog,
            choice_panel_catalog,
            citation_panel_catalog,
            citation_recovery_catalog,
            cited_catalog,
            combined_panel_catalog,
            comparison_resume_catalog,
            continuation_catalog,
            dispatch_recovery_catalog,
            draft_catalog,
            frozen_segments_catalog,
            independent_panel_catalog,
            intake_catalog,
            inventory_transfer_catalog,
            key_order_catalog,
            lookup_catalog,
            lookup_retry_catalog,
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
            product_observation_catalog,
            provider_catalog,
            recheck_catalog,
            recheck_transfer_catalog,
            registered_recovery_catalog,
            replacement_panel_catalog,
            resume_catalog,
            review_preparation_catalog,
            review_transfer_catalog,
            reviewed_catalog,
            revisit_catalog,
            seal_recovery_catalog,
            sealed_pair_catalog,
            search_catalog,
            source_lease_catalog,
            standing_catalog,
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
        )
        from game_market_intel.storage.postgresql import (
            disposition_catalog as disposition,
        )
        from game_market_intel.storage.postgresql import (
            evaluation_catalog as next_catalog,
        )
        from game_market_intel.storage.postgresql import (
            source_checkpoint_catalog as checkpoint,
        )

        if before.pins == (
            draft_catalog.REVISION,
            draft_catalog.CONTRACT,
            draft_catalog.FULL_SHA256,
            draft_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                recheck_catalog.REVISION,
                recheck_catalog.CONTRACT,
                recheck_catalog.FULL_SHA256,
                recheck_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            recheck_catalog.REVISION,
            recheck_catalog.CONTRACT,
            recheck_catalog.FULL_SHA256,
            recheck_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                resume_catalog.REVISION,
                resume_catalog.CONTRACT,
                resume_catalog.FULL_SHA256,
                resume_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            resume_catalog.REVISION,
            resume_catalog.CONTRACT,
            resume_catalog.FULL_SHA256,
            resume_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                revisit_catalog.REVISION,
                revisit_catalog.CONTRACT,
                revisit_catalog.FULL_SHA256,
                revisit_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            revisit_catalog.REVISION,
            revisit_catalog.CONTRACT,
            revisit_catalog.FULL_SHA256,
            revisit_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                inventory_transfer_catalog.REVISION,
                inventory_transfer_catalog.CONTRACT,
                inventory_transfer_catalog.FULL_SHA256,
                inventory_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            inventory_transfer_catalog.REVISION,
            inventory_transfer_catalog.CONTRACT,
            inventory_transfer_catalog.FULL_SHA256,
            inventory_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                review_transfer_catalog.REVISION,
                review_transfer_catalog.CONTRACT,
                review_transfer_catalog.FULL_SHA256,
                review_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            review_transfer_catalog.REVISION,
            review_transfer_catalog.CONTRACT,
            review_transfer_catalog.FULL_SHA256,
            review_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                key_order_catalog.REVISION,
                key_order_catalog.CONTRACT,
                key_order_catalog.FULL_SHA256,
                key_order_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            key_order_catalog.REVISION,
            key_order_catalog.CONTRACT,
            key_order_catalog.FULL_SHA256,
            key_order_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                recheck_transfer_catalog.REVISION,
                recheck_transfer_catalog.CONTRACT,
                recheck_transfer_catalog.FULL_SHA256,
                recheck_transfer_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            recheck_transfer_catalog.REVISION,
            recheck_transfer_catalog.CONTRACT,
            recheck_transfer_catalog.FULL_SHA256,
            recheck_transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_delivery_catalog.REVISION,
                standing_delivery_catalog.CONTRACT,
                standing_delivery_catalog.FULL_SHA256,
                standing_delivery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_delivery_catalog.REVISION,
            standing_delivery_catalog.CONTRACT,
            standing_delivery_catalog.FULL_SHA256,
            standing_delivery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                sealed_pair_catalog.REVISION,
                sealed_pair_catalog.CONTRACT,
                sealed_pair_catalog.FULL_SHA256,
                sealed_pair_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            sealed_pair_catalog.REVISION,
            sealed_pair_catalog.CONTRACT,
            sealed_pair_catalog.FULL_SHA256,
            sealed_pair_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                lookup_retry_catalog.REVISION,
                lookup_retry_catalog.CONTRACT,
                lookup_retry_catalog.FULL_SHA256,
                lookup_retry_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            source_lease_catalog.REVISION,
            source_lease_catalog.CONTRACT,
            source_lease_catalog.FULL_SHA256,
            source_lease_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                observer_retry_catalog.REVISION,
                observer_retry_catalog.CONTRACT,
                observer_retry_catalog.FULL_SHA256,
                observer_retry_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            observer_retry_catalog.REVISION,
            observer_retry_catalog.CONTRACT,
            observer_retry_catalog.FULL_SHA256,
            observer_retry_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                comparison_resume_catalog.REVISION,
                comparison_resume_catalog.CONTRACT,
                comparison_resume_catalog.FULL_SHA256,
                comparison_resume_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            comparison_resume_catalog.REVISION,
            comparison_resume_catalog.CONTRACT,
            comparison_resume_catalog.FULL_SHA256,
            comparison_resume_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                citation_recovery_catalog.REVISION,
                citation_recovery_catalog.CONTRACT,
                citation_recovery_catalog.FULL_SHA256,
                citation_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            citation_recovery_catalog.REVISION,
            citation_recovery_catalog.CONTRACT,
            citation_recovery_catalog.FULL_SHA256,
            citation_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                dispatch_recovery_catalog.REVISION,
                dispatch_recovery_catalog.CONTRACT,
                dispatch_recovery_catalog.FULL_SHA256,
                dispatch_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            dispatch_recovery_catalog.REVISION,
            dispatch_recovery_catalog.CONTRACT,
            dispatch_recovery_catalog.FULL_SHA256,
            dispatch_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                registered_recovery_catalog.REVISION,
                registered_recovery_catalog.CONTRACT,
                registered_recovery_catalog.FULL_SHA256,
                registered_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            registered_recovery_catalog.REVISION,
            registered_recovery_catalog.CONTRACT,
            registered_recovery_catalog.FULL_SHA256,
            registered_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_extension_catalog.REVISION,
                standing_extension_catalog.CONTRACT,
                standing_extension_catalog.FULL_SHA256,
                standing_extension_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_extension_catalog.REVISION,
            standing_extension_catalog.CONTRACT,
            standing_extension_catalog.FULL_SHA256,
            standing_extension_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                operator_recovery_catalog.REVISION,
                operator_recovery_catalog.CONTRACT,
                operator_recovery_catalog.FULL_SHA256,
                operator_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            operator_recovery_catalog.REVISION,
            operator_recovery_catalog.CONTRACT,
            operator_recovery_catalog.FULL_SHA256,
            operator_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                seal_recovery_catalog.REVISION,
                seal_recovery_catalog.CONTRACT,
                seal_recovery_catalog.FULL_SHA256,
                seal_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            seal_recovery_catalog.REVISION,
            seal_recovery_catalog.CONTRACT,
            seal_recovery_catalog.FULL_SHA256,
            seal_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                third_recovery_catalog.REVISION,
                third_recovery_catalog.CONTRACT,
                third_recovery_catalog.FULL_SHA256,
                third_recovery_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            third_recovery_catalog.REVISION,
            third_recovery_catalog.CONTRACT,
            third_recovery_catalog.FULL_SHA256,
            third_recovery_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                frozen_segments_catalog.REVISION,
                frozen_segments_catalog.CONTRACT,
                frozen_segments_catalog.FULL_SHA256,
                frozen_segments_catalog.COMPACT_SHA256,
            )
        independent = (
            independent_panel_catalog.REVISION,
            independent_panel_catalog.CONTRACT,
            independent_panel_catalog.FULL_SHA256,
            independent_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == (
            frozen_segments_catalog.REVISION,
            frozen_segments_catalog.CONTRACT,
            frozen_segments_catalog.FULL_SHA256,
            frozen_segments_catalog.COMPACT_SHA256,
        ):
            return after.pins == independent
        combined = (
            combined_panel_catalog.REVISION,
            combined_panel_catalog.CONTRACT,
            combined_panel_catalog.FULL_SHA256,
            combined_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == independent:
            return after.pins == combined
        ordered = (
            ordered_panel_catalog.REVISION,
            ordered_panel_catalog.CONTRACT,
            ordered_panel_catalog.FULL_SHA256,
            ordered_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == combined:
            return after.pins == ordered
        citation = (
            citation_panel_catalog.REVISION,
            citation_panel_catalog.CONTRACT,
            citation_panel_catalog.FULL_SHA256,
            citation_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == ordered:
            return after.pins == citation
        replacement = (
            replacement_panel_catalog.REVISION,
            replacement_panel_catalog.CONTRACT,
            replacement_panel_catalog.FULL_SHA256,
            replacement_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == citation:
            return after.pins == replacement
        choice = (
            choice_panel_catalog.REVISION,
            choice_panel_catalog.CONTRACT,
            choice_panel_catalog.FULL_SHA256,
            choice_panel_catalog.COMPACT_SHA256,
        )
        if before.pins == replacement:
            return after.pins == choice
        execution = (
            panel_execution_catalog.REVISION,
            panel_execution_catalog.CONTRACT,
            panel_execution_catalog.FULL_SHA256,
            panel_execution_catalog.COMPACT_SHA256,
        )
        if before.pins == choice:
            return after.pins == execution
        recovery = (
            panel_recovery_catalog.REVISION,
            panel_recovery_catalog.CONTRACT,
            panel_recovery_catalog.FULL_SHA256,
            panel_recovery_catalog.COMPACT_SHA256,
        )
        if before.pins == execution:
            return after.pins == recovery
        inline = (
            panel_inline_catalog.REVISION,
            panel_inline_catalog.CONTRACT,
            panel_inline_catalog.FULL_SHA256,
            panel_inline_catalog.COMPACT_SHA256,
        )
        if before.pins == recovery:
            return after.pins == inline
        blocks = (
            panel_blocks_catalog.REVISION,
            panel_blocks_catalog.CONTRACT,
            panel_blocks_catalog.FULL_SHA256,
            panel_blocks_catalog.COMPACT_SHA256,
        )
        if before.pins == inline:
            return after.pins == blocks
        renewal = (
            panel_renewal_catalog.REVISION,
            panel_renewal_catalog.CONTRACT,
            panel_renewal_catalog.FULL_SHA256,
            panel_renewal_catalog.COMPACT_SHA256,
        )
        if before.pins == blocks:
            return after.pins == renewal
        retirement = (
            panel_retirement_catalog.REVISION,
            panel_retirement_catalog.CONTRACT,
            panel_retirement_catalog.FULL_SHA256,
            panel_retirement_catalog.COMPACT_SHA256,
        )
        if before.pins == renewal:
            return after.pins == retirement
        followon = (
            standing_followon_catalog.REVISION,
            standing_followon_catalog.CONTRACT,
            standing_followon_catalog.FULL_SHA256,
            standing_followon_catalog.COMPACT_SHA256,
        )
        if before.pins == retirement:
            return after.pins == followon
        preparation = (
            review_preparation_catalog.REVISION,
            review_preparation_catalog.CONTRACT,
            review_preparation_catalog.FULL_SHA256,
            review_preparation_catalog.COMPACT_SHA256,
        )
        if before.pins == followon:
            return after.pins == preparation
        validity = (
            observation_validity_catalog.REVISION,
            observation_validity_catalog.CONTRACT,
            observation_validity_catalog.FULL_SHA256,
            observation_validity_catalog.COMPACT_SHA256,
        )
        if before.pins == preparation:
            return after.pins == validity
        final = (
            standing_final_catalog.REVISION,
            standing_final_catalog.CONTRACT,
            standing_final_catalog.FULL_SHA256,
            standing_final_catalog.COMPACT_SHA256,
        )
        if before.pins == validity:
            return after.pins == final
        continuation = (
            standing_continuation_catalog.REVISION,
            standing_continuation_catalog.CONTRACT,
            standing_continuation_catalog.FULL_SHA256,
            standing_continuation_catalog.COMPACT_SHA256,
        )
        if before.pins == final:
            return after.pins == continuation
        successor = (
            standing_successor_catalog.REVISION,
            standing_successor_catalog.CONTRACT,
            standing_successor_catalog.FULL_SHA256,
            standing_successor_catalog.COMPACT_SHA256,
        )
        resume = (
            standing_resume_catalog.REVISION,
            standing_resume_catalog.CONTRACT,
            standing_resume_catalog.FULL_SHA256,
            standing_resume_catalog.COMPACT_SHA256,
        )
        if before.pins == continuation:
            return after.pins == successor
        if before.pins == successor:
            return after.pins == resume
        reentry = (
            standing_reentry_catalog.REVISION,
            standing_reentry_catalog.CONTRACT,
            standing_reentry_catalog.FULL_SHA256,
            standing_reentry_catalog.COMPACT_SHA256,
        )
        if before.pins == resume:
            return after.pins == reentry
        if before.pins == reentry:
            return after.pins == (
                standing_return_catalog.REVISION,
                standing_return_catalog.CONTRACT,
                standing_return_catalog.FULL_SHA256,
                standing_return_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_return_catalog.REVISION,
            standing_return_catalog.CONTRACT,
            standing_return_catalog.FULL_SHA256,
            standing_return_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                position_zero_catalog.REVISION,
                position_zero_catalog.CONTRACT,
                position_zero_catalog.FULL_SHA256,
                position_zero_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            position_zero_catalog.REVISION,
            position_zero_catalog.CONTRACT,
            position_zero_catalog.FULL_SHA256,
            position_zero_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_tenth_catalog.REVISION,
                standing_tenth_catalog.CONTRACT,
                standing_tenth_catalog.FULL_SHA256,
                standing_tenth_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_tenth_catalog.REVISION,
            standing_tenth_catalog.CONTRACT,
            standing_tenth_catalog.FULL_SHA256,
            standing_tenth_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_eleventh_catalog.REVISION,
                standing_eleventh_catalog.CONTRACT,
                standing_eleventh_catalog.FULL_SHA256,
                standing_eleventh_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_eleventh_catalog.REVISION,
            standing_eleventh_catalog.CONTRACT,
            standing_eleventh_catalog.FULL_SHA256,
            standing_eleventh_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_twelfth_catalog.REVISION,
                standing_twelfth_catalog.CONTRACT,
                standing_twelfth_catalog.FULL_SHA256,
                standing_twelfth_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_twelfth_catalog.REVISION,
            standing_twelfth_catalog.CONTRACT,
            standing_twelfth_catalog.FULL_SHA256,
            standing_twelfth_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_successions_catalog.REVISION,
                standing_successions_catalog.CONTRACT,
                standing_successions_catalog.FULL_SHA256,
                standing_successions_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_successions_catalog.REVISION,
            standing_successions_catalog.CONTRACT,
            standing_successions_catalog.FULL_SHA256,
            standing_successions_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_expired_catalog.REVISION,
                standing_expired_catalog.CONTRACT,
                standing_expired_catalog.FULL_SHA256,
                standing_expired_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_expired_catalog.REVISION,
            standing_expired_catalog.CONTRACT,
            standing_expired_catalog.FULL_SHA256,
            standing_expired_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_replacement_catalog.REVISION,
                standing_replacement_catalog.CONTRACT,
                standing_replacement_catalog.FULL_SHA256,
                standing_replacement_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            lookup_retry_catalog.REVISION,
            lookup_retry_catalog.CONTRACT,
            lookup_retry_catalog.FULL_SHA256,
            lookup_retry_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                source_lease_catalog.REVISION,
                source_lease_catalog.CONTRACT,
                source_lease_catalog.FULL_SHA256,
                source_lease_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            acquisition_catalog.REVISION,
            acquisition_catalog.CONTRACT,
            acquisition_catalog.FULL_SHA256,
            acquisition_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                draft_catalog.REVISION,
                draft_catalog.CONTRACT,
                draft_catalog.FULL_SHA256,
                draft_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            transfer_catalog.REVISION,
            transfer_catalog.CONTRACT,
            transfer_catalog.FULL_SHA256,
            transfer_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                acquisition_catalog.REVISION,
                acquisition_catalog.CONTRACT,
                acquisition_catalog.FULL_SHA256,
                acquisition_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            reviewed_catalog.REVISION,
            reviewed_catalog.CONTRACT,
            reviewed_catalog.FULL_SHA256,
            reviewed_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                transfer_catalog.REVISION,
                transfer_catalog.CONTRACT,
                transfer_catalog.FULL_SHA256,
                transfer_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            cited_catalog.REVISION,
            cited_catalog.CONTRACT,
            cited_catalog.FULL_SHA256,
            cited_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                reviewed_catalog.REVISION,
                reviewed_catalog.CONTRACT,
                reviewed_catalog.FULL_SHA256,
                reviewed_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            continuation_catalog.REVISION,
            continuation_catalog.CONTRACT,
            continuation_catalog.FULL_SHA256,
            continuation_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                cited_catalog.REVISION,
                cited_catalog.CONTRACT,
                cited_catalog.FULL_SHA256,
                cited_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            intake_catalog.REVISION,
            intake_catalog.CONTRACT,
            intake_catalog.FULL_SHA256,
            intake_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                continuation_catalog.REVISION,
                continuation_catalog.CONTRACT,
                continuation_catalog.FULL_SHA256,
                continuation_catalog.COMPACT_SHA256,
            )
        elif before.pins == (
            disposition.REVISION,
            disposition.CONTRACT,
            disposition.FULL_SHA256,
            disposition.COMPACT_SHA256,
        ):
            return after.pins == (
                intake_catalog.REVISION,
                intake_catalog.CONTRACT,
                intake_catalog.FULL_SHA256,
                intake_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            standing_catalog.REVISION,
            standing_catalog.CONTRACT,
            standing_catalog.FULL_SHA256,
            standing_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                disposition.REVISION,
                disposition.CONTRACT,
                disposition.FULL_SHA256,
                disposition.COMPACT_SHA256,
            )
        if before.pins == (
            product_observation_catalog.REVISION,
            product_observation_catalog.CONTRACT,
            product_observation_catalog.FULL_SHA256,
            product_observation_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                standing_catalog.REVISION,
                standing_catalog.CONTRACT,
                standing_catalog.FULL_SHA256,
                standing_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            search_catalog.REVISION,
            search_catalog.CONTRACT,
            search_catalog.FULL_SHA256,
            search_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                product_observation_catalog.REVISION,
                product_observation_catalog.CONTRACT,
                product_observation_catalog.FULL_SHA256,
                product_observation_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            provider_catalog.REVISION,
            provider_catalog.CONTRACT,
            provider_catalog.FULL_SHA256,
            provider_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                search_catalog.REVISION,
                search_catalog.CONTRACT,
                search_catalog.FULL_SHA256,
                search_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            lookup_catalog.REVISION,
            lookup_catalog.CONTRACT,
            lookup_catalog.FULL_SHA256,
            lookup_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                provider_catalog.REVISION,
                provider_catalog.CONTRACT,
                provider_catalog.FULL_SHA256,
                provider_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            checkpoint.REVISION,
            checkpoint.CONTRACT,
            checkpoint.FULL_SHA256,
            checkpoint.COMPACT_SHA256,
        ):
            return after.pins == (
                lookup_catalog.REVISION,
                lookup_catalog.CONTRACT,
                lookup_catalog.FULL_SHA256,
                lookup_catalog.COMPACT_SHA256,
            )
        if before.pins == (
            next_catalog.REVISION,
            next_catalog.CONTRACT,
            next_catalog.FULL_SHA256,
            next_catalog.COMPACT_SHA256,
        ):
            return after.pins == (
                checkpoint.REVISION,
                checkpoint.CONTRACT,
                checkpoint.FULL_SHA256,
                checkpoint.COMPACT_SHA256,
            )
        return before.pins == (
            new.REVISION,
            new.CONTRACT,
            new.FULL_SHA256,
            new.COMPACT_SHA256,
        ) and after.pins == (
            next_catalog.REVISION,
            next_catalog.CONTRACT,
            next_catalog.FULL_SHA256,
            next_catalog.COMPACT_SHA256,
        )

    return (
        environment == "isolated"
        and before.pins
        == (old.REVISION, old.CONTRACT, old.FULL_SHA256, old.COMPACT_SHA256)
        and after.pins
        == (new.REVISION, new.CONTRACT, new.FULL_SHA256, new.COMPACT_SHA256)
    )


@dataclass(frozen=True)
class Upgrade:
    before: Catalog
    after: Catalog
    deployment: str
    recovery: str
    paused_controls: str
    compatibility: str
    plan: str

    def receipt(self) -> str:
        return digest(asdict(self))

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            observation_validity_catalog,
            position_zero_catalog,
            review_preparation_catalog,
            standing_continuation_catalog,
            standing_eleventh_catalog,
            standing_expired_catalog,
            standing_final_catalog,
            standing_reentry_catalog,
            standing_replacement_catalog,
            standing_resume_catalog,
            standing_return_catalog,
            standing_successions_catalog,
            standing_successor_catalog,
            standing_tenth_catalog,
            standing_twelfth_catalog,
        )

        scope = authority.scope
        if (
            (type(self) is ReviewPreparationUpgrade)
            != (self.after.revision == review_preparation_catalog.REVISION)
            or (type(self) is ObservationValidityUpgrade)
            != (self.after.revision == observation_validity_catalog.REVISION)
            or (type(self) is StandingFinalUpgrade)
            != (self.after.revision == standing_final_catalog.REVISION)
            or (type(self) is StandingContinuationUpgrade)
            != (self.after.revision == standing_continuation_catalog.REVISION)
            or (type(self) is StandingSuccessorUpgrade)
            != (self.after.revision == standing_successor_catalog.REVISION)
            or (type(self) is StandingResumeUpgrade)
            != (self.after.revision == standing_resume_catalog.REVISION)
            or (type(self) is StandingReentryUpgrade)
            != (self.after.revision == standing_reentry_catalog.REVISION)
            or (type(self) is StandingReturnUpgrade)
            != (self.after.revision == standing_return_catalog.REVISION)
            or (type(self) is PositionZeroUpgrade)
            != (self.after.revision == position_zero_catalog.REVISION)
            or (type(self) is StandingTenthUpgrade)
            != (self.after.revision == standing_tenth_catalog.REVISION)
            or (type(self) is StandingEleventhUpgrade)
            != (self.after.revision == standing_eleventh_catalog.REVISION)
            or (type(self) is StandingTwelfthUpgrade)
            != (self.after.revision == standing_twelfth_catalog.REVISION)
            or (type(self) is StandingSuccessionsUpgrade)
            != (self.after.revision == standing_successions_catalog.REVISION)
            or (type(self) is StandingExpiredUpgrade)
            != (self.after.revision == standing_expired_catalog.REVISION)
            or (type(self) is StandingReplacementUpgrade)
            != (self.after.revision == standing_replacement_catalog.REVISION)
            or not _admitted(scope.environment, self.before, self.after)
            or (scope.environment == "neon-production" and not scope.controlled_upgrade)
            or scope.purpose is not Purpose.MIGRATE
            or set(scope.roles) != set(Role)
            or (scope.revision, scope.contract)
            != (self.before.revision, self.before.contract)
            or self.before.revision == self.after.revision
            or self.before.contract == self.after.contract
            or scope.safety_receipt != self.receipt()
            or not all(
                checksum(s)
                for s in (
                    self.recovery,
                    self.compatibility,
                    self.plan,
                    self.deployment,
                    self.before.full,
                    self.before.compact,
                    self.before.access,
                    self.after.full,
                    self.after.compact,
                    self.after.access,
                )
            )
        ):
            raise Denied


@dataclass(frozen=True)
class HostedUpgrade(Upgrade):
    """New plans pin the hosting budget and sources without rehashing old plans."""

    hosting: PlatformBudget
    lifecycle: Lifecycle

    def validate(self, authority: Authority) -> None:
        super().validate(authority)
        if type(self.hosting) is not PlatformBudget:
            raise Denied
        self.hosting.check()
        if type(self.lifecycle) is not Lifecycle:
            raise Denied
        startup = self.after.pins
        origin = self.before.pins
        if type(self) is StandingReplacementUpgrade:
            from game_market_intel.storage.postgresql import (
                standing_expired_catalog,
                standing_replacement_catalog,
            )

            origin = (*origin[:2], *standing_expired_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_replacement_catalog.DISABLED[:2])
        elif type(self) is StandingExpiredUpgrade:
            from game_market_intel.storage.postgresql import (
                standing_expired_catalog,
                standing_successions_catalog,
            )

            origin = (*origin[:2], *standing_successions_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_expired_catalog.DISABLED[:2])
        elif type(self) is StandingSuccessionsUpgrade:
            from game_market_intel.storage.postgresql import (
                standing_successions_catalog,
                standing_twelfth_catalog,
            )

            origin = (*origin[:2], *standing_twelfth_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_successions_catalog.DISABLED[:2])
        elif type(self) is StandingTwelfthUpgrade:
            from game_market_intel.storage.postgresql import (
                standing_eleventh_catalog,
                standing_twelfth_catalog,
            )

            origin = (*origin[:2], *standing_eleventh_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_twelfth_catalog.DISABLED[:2])
        elif type(self) is StandingEleventhUpgrade:
            from game_market_intel.storage.postgresql import (
                standing_eleventh_catalog,
                standing_tenth_catalog,
            )

            origin = (*origin[:2], *standing_tenth_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_eleventh_catalog.DISABLED[:2])
        elif type(self) is StandingTenthUpgrade:
            from game_market_intel.storage.postgresql import (
                position_zero_catalog,
                standing_tenth_catalog,
            )

            origin = (*origin[:2], *position_zero_catalog.DISABLED[:2])
            startup = (*startup[:2], *standing_tenth_catalog.DISABLED[:2])
        elif type(self) is PositionZeroUpgrade:
            # The disconnected rehearsal cannot install the hosted target.
            # _admitted still checks the production pair, never these pins.
            from game_market_intel.storage.postgresql.position_zero_catalog import (
                DISABLED,
            )

            startup = (
                self.after.revision,
                self.after.contract,
                DISABLED.full,
                DISABLED.compact,
            )
        self.lifecycle.verify(
            self.deployment,
            digest(origin),
            digest(startup),
            self.compatibility,
        )


PANEL_SEAL = "gmi_panel_seal"
PANEL_DECISION = "gmi_panel_decision"
COMBINED_SEAL = "gmi_combined_seal"
COMBINED_DECISION = "gmi_combined_decision"
ORDERED_SEAL = "gmi_ordered_seal"
ORDERED_DECISION = "gmi_ordered_decision"
CITATION_SEAL = "gmi_citation_seal"
CITATION_DECISION = "gmi_citation_decision"
REPLACEMENT_SEAL = "gmi_replacement_seal"
REPLACEMENT_DECISION = "gmi_replacement_decision"
REPLACEMENT_PREVIEW = "gmi_replacement_preview"
CHOICE_SEAL = "gmi_choice_seal"
CHOICE_DECISION = "gmi_choice_decision"
CHOICE_PREVIEW = "gmi_choice_preview"
EXECUTION_SEAL = "gmi_execution_seal"
EXECUTION_DECISION = "gmi_execution_decision"
EXECUTION_PREVIEW = "gmi_execution_preview"
PANEL_RECOVERY_SEAL = "gmi_panel_recovery_seal"
PANEL_RECOVERY_DECISION = "gmi_panel_recovery_decision"
PANEL_RECOVERY_PREVIEW = "gmi_panel_recovery_preview"
PANEL_INLINE_SEAL = "gmi_panel_inline_seal"
PANEL_INLINE_DECISION = "gmi_panel_inline_decision"
PANEL_INLINE_PREVIEW = "gmi_panel_inline_preview"
PANEL_BLOCKS_SEAL = "gmi_panel_blocks_seal"
PANEL_BLOCKS_DECISION = "gmi_panel_blocks_decision"
PANEL_BLOCKS_PREVIEW = "gmi_panel_blocks_preview"
PANEL_RENEWAL_SEAL = "gmi_panel_renewal_seal"
PANEL_RENEWAL_DECISION = "gmi_panel_renewal_decision"
PANEL_RENEWAL_PREVIEW = "gmi_panel_renewal_preview"
PANEL_RETIREMENT = "gmi_panel_retirement"
STANDING_FOLLOWON = "gmi_standing_followon"
REVIEW_PREPARATION = "gmi_review_preparation"
OBSERVATION_VALIDITY = "gmi_observation_validity"
STANDING_FINAL = "gmi_standing_final"
STANDING_CONTINUATION = "gmi_standing_continuation"
STANDING_SUCCESSOR = "gmi_standing_successor"
STANDING_RESUME = "gmi_standing_resume"
STANDING_REENTRY = "gmi_standing_reentry"
STANDING_RETURN = "gmi_standing_return"
POSITION_ZERO = "gmi_position_zero"
STANDING_TENTH = "gmi_standing_tenth"
STANDING_ELEVENTH = "gmi_standing_eleventh"
STANDING_TWELFTH = "gmi_standing_twelfth"
STANDING_SUCCESSIONS = "gmi_standing_successions"
STANDING_EXPIRED = "gmi_standing_expired"
STANDING_REPLACEMENT = "gmi_standing_replacement"


def _distinct_pins(seal: str, decision: str) -> bool:
    pins = (seal, decision)
    return all(type(pin) is str and checksum(pin) for pin in pins) and seal != decision


def _require_panel_writer(config: Config) -> None:
    connection = config.attributes.get("connection")
    reserved = (
        PANEL_SEAL,
        PANEL_DECISION,
        COMBINED_SEAL,
        COMBINED_DECISION,
        ORDERED_SEAL,
        ORDERED_DECISION,
        CITATION_SEAL,
        CITATION_DECISION,
        REPLACEMENT_SEAL,
        REPLACEMENT_DECISION,
        REPLACEMENT_PREVIEW,
        CHOICE_SEAL,
        CHOICE_DECISION,
        CHOICE_PREVIEW,
        EXECUTION_SEAL,
        EXECUTION_DECISION,
        EXECUTION_PREVIEW,
        PANEL_RECOVERY_SEAL,
        PANEL_RECOVERY_DECISION,
        PANEL_RECOVERY_PREVIEW,
        PANEL_INLINE_SEAL,
        PANEL_INLINE_DECISION,
        PANEL_INLINE_PREVIEW,
        PANEL_BLOCKS_SEAL,
        PANEL_BLOCKS_DECISION,
        PANEL_BLOCKS_PREVIEW,
        PANEL_RENEWAL_SEAL,
        PANEL_RENEWAL_DECISION,
        PANEL_RENEWAL_PREVIEW,
        PANEL_RETIREMENT,
        STANDING_FOLLOWON,
        REVIEW_PREPARATION,
        OBSERVATION_VALIDITY,
        STANDING_FINAL,
        STANDING_CONTINUATION,
        STANDING_SUCCESSOR,
        STANDING_RESUME,
        STANDING_REENTRY,
        STANDING_RETURN,
        POSITION_ZERO,
        STANDING_TENTH,
        STANDING_ELEVENTH,
        STANDING_TWELFTH,
        STANDING_SUCCESSIONS,
        STANDING_EXPIRED,
        STANDING_REPLACEMENT,
    )
    if (
        any(key in config.attributes for key in reserved)
        or not isinstance(connection, Connection)
        or connection.closed
        or connection.invalidated
        or not connection.in_transaction()
    ):
        raise Denied


@dataclass(frozen=True)
class PanelUpgrade(HostedUpgrade):
    """One withdrawn predecessor, with no change to its financial exposure."""

    predecessor_seal: str = field(repr=False)
    isolation_decision: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            frozen_segments_catalog,
            independent_panel_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not PanelUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != frozen_segments_catalog.REVISION
            or self.after.revision != independent_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.isolation_decision)
        ):
            raise Denied

    def bind_isolation(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel(target, ticket, until)
        config.attributes[PANEL_SEAL] = self.predecessor_seal
        config.attributes[PANEL_DECISION] = self.isolation_decision


@dataclass(frozen=True)
class CombinedUpgrade(HostedUpgrade):
    """Bind the settled R2 predecessor without repeating the R1 isolation."""

    predecessor_seal: str = field(repr=False)
    settlement_decision: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            combined_panel_catalog,
            independent_panel_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not CombinedUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != independent_panel_catalog.REVISION
            or self.after.revision != combined_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.settlement_decision)
        ):
            raise Denied

    def bind_combined(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_combined(target, ticket, until)
        config.attributes[COMBINED_SEAL] = self.predecessor_seal
        config.attributes[COMBINED_DECISION] = self.settlement_decision


@dataclass(frozen=True)
class OrderedUpgrade(HostedUpgrade):
    """Bind only the closed R3 settlement. Earlier grants cannot authorize R4."""

    predecessor_seal: str = field(repr=False)
    settlement_decision: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            combined_panel_catalog,
            ordered_panel_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not OrderedUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != combined_panel_catalog.REVISION
            or self.after.revision != ordered_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.settlement_decision)
        ):
            raise Denied

    def bind_ordered(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_ordered(target, ticket, until)
        config.attributes[ORDERED_SEAL] = self.predecessor_seal
        config.attributes[ORDERED_DECISION] = self.settlement_decision


@dataclass(frozen=True)
class CitationUpgrade(HostedUpgrade):
    """Bind the closed R4 settlement to its approved R5 continuation."""

    predecessor_seal: str = field(repr=False)
    settlement_decision: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            citation_panel_catalog,
            ordered_panel_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not CitationUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != ordered_panel_catalog.REVISION
            or self.after.revision != citation_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.settlement_decision)
        ):
            raise Denied

    def bind_citation(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_citation(target, ticket, until)
        config.attributes[CITATION_SEAL] = self.predecessor_seal
        config.attributes[CITATION_DECISION] = self.settlement_decision


def _preview_receipt(
    plan: ReplacementUpgrade
    | ChoiceUpgrade
    | ExecutionUpgrade
    | PanelRecoveryUpgrade
    | PanelInlineUpgrade
    | PanelBlocksUpgrade
    | PanelRenewalUpgrade,
) -> str:
    """Bind the exact preview identifiers, projection and UTC cutoff to this plan."""
    record = asdict(plan)
    permit = record["preview"]
    for key in ("owner", "study", "task"):
        permit[key] = str(permit[key])
    permit["cutoff"] = plan.preview.cutoff.isoformat()
    if isinstance(plan, PanelRenewalUpgrade):
        record["originals"] = [
            (r.operation.hex, r.day.isoformat(), r.contact.hex, r.seal, r.isolation)
            for r in plan.originals
        ]
    return digest(record)


@dataclass(frozen=True)
class ReplacementUpgrade(HostedUpgrade):
    """Bind the withdrawn R5 panel, historical R4 decision and restricted preview."""

    predecessor_seal: str = field(repr=False)
    settlement_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        """Keep typed IDs and the exact UTC cutoff in the SC166 plan digest."""
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            citation_panel_catalog,
            replacement_panel_catalog,
        )
        from game_market_intel.storage.postgresql.replacement_panel_upgrade import (
            Preview,
        )

        if (
            type(self) is not ReplacementUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != citation_panel_catalog.REVISION
            or self.after.revision != replacement_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.settlement_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.settlement_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_replacement(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_replacement(target, ticket, until)
        config.attributes[REPLACEMENT_SEAL] = self.predecessor_seal
        config.attributes[REPLACEMENT_DECISION] = self.settlement_decision
        config.attributes[REPLACEMENT_PREVIEW] = self.preview


@dataclass(frozen=True)
class ChoiceUpgrade(HostedUpgrade):
    """Bind the withdrawn R5 successor and a separate, read-only R6 preview."""

    predecessor_seal: str = field(repr=False)
    settlement_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        """Bind the R6 projection and exact UTC cutoff to the SC167 plan."""
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            choice_panel_catalog,
            replacement_panel_catalog,
        )
        from game_market_intel.storage.postgresql.choice_panel_upgrade import Preview

        if (
            type(self) is not ChoiceUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != replacement_panel_catalog.REVISION
            or self.after.revision != choice_panel_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.settlement_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.settlement_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_choice(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_choice(target, ticket, until)
        config.attributes[CHOICE_SEAL] = self.predecessor_seal
        config.attributes[CHOICE_DECISION] = self.settlement_decision
        config.attributes[CHOICE_PREVIEW] = self.preview


@dataclass(frozen=True)
class ExecutionUpgrade(HostedUpgrade):
    """Isolate the withdrawn R6 attempt while preserving both unresolved holds."""

    predecessor_seal: str = field(repr=False)
    isolation_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            choice_panel_catalog,
            panel_execution_catalog,
        )
        from game_market_intel.storage.postgresql.panel_execution_upgrade import (
            Preview,
        )

        if (
            type(self) is not ExecutionUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != choice_panel_catalog.REVISION
            or self.after.revision != panel_execution_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.isolation_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.isolation_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_execution(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_execution(target, ticket, until)
        config.attributes[EXECUTION_SEAL] = self.predecessor_seal
        config.attributes[EXECUTION_DECISION] = self.isolation_decision
        config.attributes[EXECUTION_PREVIEW] = self.preview


@dataclass(frozen=True)
class PanelRecoveryUpgrade(HostedUpgrade):
    """Bind only the unstarted and withdrawn execution to a new preview."""

    predecessor_seal: str = field(repr=False)
    closure_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            panel_execution_catalog,
            panel_recovery_catalog,
        )
        from game_market_intel.storage.postgresql.panel_recovery_upgrade import (
            Preview,
        )

        if (
            type(self) is not PanelRecoveryUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_execution_catalog.REVISION
            or self.after.revision != panel_recovery_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.closure_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.closure_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_panel_recovery(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel_recovery(target, ticket, until)
        config.attributes[PANEL_RECOVERY_SEAL] = self.predecessor_seal
        config.attributes[PANEL_RECOVERY_DECISION] = self.closure_decision
        config.attributes[PANEL_RECOVERY_PREVIEW] = self.preview


@dataclass(frozen=True)
class PanelInlineUpgrade(HostedUpgrade):
    """Bind a withdrawn confirmed contact to its isolation and new preview."""

    predecessor_seal: str = field(repr=False)
    closure_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            panel_inline_catalog,
            panel_recovery_catalog,
        )
        from game_market_intel.storage.postgresql.panel_inline_upgrade import (
            Preview,
        )

        if (
            type(self) is not PanelInlineUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_recovery_catalog.REVISION
            or self.after.revision != panel_inline_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.closure_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.closure_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_panel_inline(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel_inline(target, ticket, until)
        config.attributes[PANEL_INLINE_SEAL] = self.predecessor_seal
        config.attributes[PANEL_INLINE_DECISION] = self.closure_decision
        config.attributes[PANEL_INLINE_PREVIEW] = self.preview


@dataclass(frozen=True)
class PanelBlocksUpgrade(HostedUpgrade):
    """Bind the fourth unresolved contact and the restricted blocks preview."""

    predecessor_seal: str = field(repr=False)
    closure_decision: str = field(repr=False)
    preview: Preview = field(repr=False)

    def receipt(self) -> str:
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            panel_blocks_catalog,
            panel_inline_catalog,
        )
        from game_market_intel.storage.postgresql.panel_blocks_upgrade import (
            Preview,
        )

        if (
            type(self) is not PanelBlocksUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_inline_catalog.REVISION
            or self.after.revision != panel_blocks_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.closure_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        try:
            self.preview.validate(self.predecessor_seal, self.closure_decision)
        except ValueError:
            raise Denied from None
        super().validate(authority)

    def bind_panel_blocks(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel_blocks(target, ticket, until)
        config.attributes[PANEL_BLOCKS_SEAL] = self.predecessor_seal
        config.attributes[PANEL_BLOCKS_DECISION] = self.closure_decision
        config.attributes[PANEL_BLOCKS_PREVIEW] = self.preview


@dataclass(frozen=True)
class PanelRenewalUpgrade(HostedUpgrade):
    """Close SC171 first. Bind a separate assessment after Owner conservation."""

    predecessor_seal: str = field(repr=False)
    closure_decision: str = field(repr=False)
    preview: RenewalPreview = field(repr=False)
    assessment_decision: str = field(repr=False)
    originals: tuple[Original, ...] = field(repr=False)

    @property
    def reserve(self) -> int:
        """Include both 100-second tickets within the original authority."""
        return self.hosting.reserve + 200

    def receipt(self) -> str:
        return _preview_receipt(self)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            evaluation_panel_assessment,
            panel_blocks_catalog,
            panel_renewal_catalog,
        )
        from game_market_intel.storage.postgresql.panel_renewal_upgrade import Preview

        if (
            type(self) is not PanelRenewalUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_blocks_catalog.REVISION
            or self.after.revision != panel_renewal_catalog.REVISION
            or not _distinct_pins(self.predecessor_seal, self.closure_decision)
            or not _distinct_pins(self.assessment_decision, self.closure_decision)
            or type(self.preview) is not Preview
        ):
            raise Denied
        permit = self.preview
        try:
            permit.validate(self.predecessor_seal, self.closure_decision)
            evaluation_panel_assessment._approved(
                permit.owner, self.assessment_decision, self.originals
            )
        except (TypeError, ValueError):
            raise Denied from None
        last = self.originals[-1]
        if (
            last.seal != self.predecessor_seal
            or last.isolation != self.closure_decision
            or self.assessment_decision
            in (
                permit.seal,
                permit.history,
                permit.projection,
                permit.ledger,
                permit.reader,
                permit.fingerprint,
            )
            or any(
                {r.operation, r.contact} & {permit.study, permit.task}
                for r in self.originals
            )
        ):
            raise Denied
        super().validate(authority)

    def bind_panel_renewal(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel_renewal(target, ticket, until)
        config.attributes[PANEL_RENEWAL_SEAL] = self.predecessor_seal
        config.attributes[PANEL_RENEWAL_DECISION] = self.closure_decision
        config.attributes[PANEL_RENEWAL_PREVIEW] = self.preview

    def assess(
        self,
        c: Connection,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        """Consume the post-conservation ticket in the adapter's own transaction."""
        from game_market_intel.storage.postgresql import evaluation_panel_assessment

        self.validate(authority)
        if (
            not isinstance(c, Connection)
            or c.closed
            or c.invalidated
            or not c.in_transaction()
            or c.in_nested_transaction()
            or min(until, self.preview.cutoff) - datetime.now(UTC)
            <= timedelta(seconds=70)
        ):
            raise Denied
        transaction = c.get_transaction()
        if transaction is None:
            raise Denied
        with authority._assessment(target, ticket, until):
            evaluation_panel_assessment.assess(
                c, self.preview.owner, self.assessment_decision, self.originals
            )
            if (
                c.get_transaction() is not transaction
                or c.closed
                or c.invalidated
                or c.in_nested_transaction()
                or datetime.now(UTC) >= self.preview.cutoff
            ):
                raise Denied


DISPATCH_CLOSEOUT = "gmi_dispatch_closeout_seal"


@dataclass(frozen=True)
class DispatchUpgrade(HostedUpgrade):
    """Bind one approved SC154 closeout without changing any earlier plan digest."""

    closeout_seal: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            citation_recovery_catalog,
            dispatch_recovery_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not DispatchUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != citation_recovery_catalog.REVISION
            or self.after.revision != dispatch_recovery_catalog.REVISION
            or type(self.closeout_seal) is not str
            or not checksum(self.closeout_seal)
        ):
            raise Denied

    def bind_closeout(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        """Recheck the reviewed plan at the writer, immediately before upgrade."""
        self.validate(authority)
        connection = config.attributes.get("connection")
        if (
            DISPATCH_CLOSEOUT in config.attributes
            or not isinstance(connection, Connection)
            or connection.closed
            or connection.invalidated
        ):
            raise Denied
        authority.bind_dispatch(target, ticket, until)
        config.attributes[DISPATCH_CLOSEOUT] = self.closeout_seal


@dataclass(frozen=True)
class StandingUpgrade(HostedUpgrade):
    """One reviewed renewal inside the same transaction as its schema change."""

    renewal: str = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            registered_recovery_catalog,
            standing_extension_catalog,
        )

        super().validate(authority)
        if (
            type(self) is not StandingUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != registered_recovery_catalog.REVISION
            or self.after.revision != standing_extension_catalog.REVISION
            or type(self.renewal) is not str
            or not checksum(self.renewal)
        ):
            raise Denied

    def append_renewal(
        self,
        c: Connection,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
        decision: Extension,
        previous: Interval,
    ) -> None:
        from tools.database_standing_extension import install

        self.validate(authority)
        if (
            authority.in_flight(target, Role.MIGRATION, until) != (ticket, "upgrade")
            or authority.renewal_bound
            or type(decision) is not Extension
            or type(previous) is not Interval
            or previous != decision.amendment.previous
            or decision.evidence != self.renewal
            or not isinstance(c, Connection)
            or c.closed
            or c.invalidated
            or not c.in_transaction()
            or c.in_nested_transaction()
        ):
            raise Denied
        # The pinned writer has already verified the connected project, prior
        # catalog, locks and actual Alembic script on this connection.
        identity = c.exec_driver_sql(
            "SELECT current_database(),session_user,current_user=session_user,"
            "(SELECT version_num FROM public.gmi_alembic_version)"
        ).one()
        expected = (target.database, target.migration, True, self.after.revision)
        if tuple(identity) != expected:
            raise Denied
        tx = c.get_transaction()
        if tx is None:
            raise Denied
        authority.bind_renewal(target, ticket, until)
        install(c, decision, reviewed=self.renewal, previous=previous)
        if (
            c.get_transaction() is not tx
            or c.in_nested_transaction()
            or c.invalidated
            or authority.in_flight(target, Role.MIGRATION, until) != (ticket, "upgrade")
        ):
            raise Denied

    def confirm_renewal(
        self,
        c: Connection,
        authority: Authority,
        target: Target,
        until: datetime,
        decision: Extension,
    ) -> str:
        """Independent evidence for this Owner observation only."""
        self.validate(authority)
        if type(decision) is not Extension or decision.evidence != self.renewal:
            raise Denied
        return authority.observe_renewal(c, target, until, decision, self.renewal)


@dataclass(frozen=True)
class PanelRetirementUpgrade(HostedUpgrade):
    """Withdraw only the stopped operation. Never authorize another panel."""

    withdrawal: Withdrawal = field(repr=False)
    prior_journal: str = field(repr=False)
    final_journal: str = field(repr=False)

    def receipt(self) -> str:
        record = asdict(self)
        record["withdrawal"]["owner"] = self.withdrawal.owner.hex
        return digest(record)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            panel_renewal_catalog,
            panel_retirement_catalog,
        )
        from game_market_intel.storage.postgresql.panel_retirement_scope import (
            Withdrawal,
        )

        if (
            type(self) is not PanelRetirementUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_renewal_catalog.REVISION
            or self.after.revision != panel_retirement_catalog.REVISION
            or type(self.withdrawal) is not Withdrawal
            or not _distinct_pins(self.prior_journal, self.final_journal)
        ):
            raise Denied
        try:
            self.withdrawal.validate()
        except (TypeError, ValueError):
            raise Denied from None
        super().validate(authority)

    def bind_panel_retirement(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        self.validate(authority)
        _require_panel_writer(config)
        authority.bind_panel_retirement(target, ticket, until)
        config.attributes[PANEL_RETIREMENT] = (self.withdrawal, until)


@dataclass(frozen=True)
class StandingFollowOnUpgrade(HostedUpgrade):
    """One SC173 to SC174 maintenance, with no second writer or new intake."""

    history: StandingHistory = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            panel_retirement_catalog,
            standing_followon_catalog,
        )
        from game_market_intel.storage.postgresql.standing_followon_upgrade import (
            History,
        )

        if (
            type(self) is not StandingFollowOnUpgrade
            or not authority.scope.controlled_upgrade
            or self.before.revision != panel_retirement_catalog.REVISION
            or self.after.revision != standing_followon_catalog.REVISION
            or type(self.history) is not History
        ):
            raise Denied
        try:
            self.history.validate()
        except (TypeError, ValueError):
            raise Denied from None
        super().validate(authority)

    @property
    def renewal(self) -> str:
        return self.history.evidence

    def _match(self, decision: FollowOn) -> None:
        h = self.history
        if (
            type(decision) is not FollowOn
            or h.original != decision.renewal.original
            or h.predecessor != decision.renewal.evidence
            or h.decision != decision.amendment.decision
            or h.evidence != decision.evidence
        ):
            raise Denied

    def apply_followon(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
        decision: FollowOn,
        previous: Interval,
    ) -> None:
        """Run once on the reviewed adapter's transaction. Never commit here."""
        from alembic import command
        from game_market_intel.storage.postgresql import standing_followon_upgrade

        self.validate(authority)
        self._match(decision)
        _require_panel_writer(config)
        c = config.attributes["connection"]
        if (
            not isinstance(c, Connection)
            or c.in_nested_transaction()
            or any(k.startswith("gmi_") for k in config.attributes)
        ):
            raise Denied
        tx = c.get_transaction()
        if tx is None:
            raise Denied
        change = StandingFollowOnWrite(
            self, authority, target, ticket, until, decision, previous, c, tx
        )
        with authority._followon(target, ticket, until):
            change.check(c, self.before.revision)
            config.attributes[STANDING_FOLLOWON] = change
            try:
                command.upgrade(config, self.after.revision)
                if STANDING_FOLLOWON in config.attributes or not change.used:
                    raise Denied
            finally:
                config.attributes.pop(STANDING_FOLLOWON, None)
            # Alembic stamps the version only after the revision body returns.
            # Recheck the same transaction and row. Do not append a second time.
            change.check(c, self.after.revision)
            standing_followon_upgrade.require_installed(c, self.history, until)
            change.check(c, self.after.revision)

    def confirm_followon(
        self,
        c: Connection,
        authority: Authority,
        target: Target,
        until: datetime,
        decision: FollowOn,
    ) -> str:
        self.validate(authority)
        self._match(decision)
        return authority.observe_renewal(
            c, target, until, decision, self.history.evidence
        )


@dataclass(slots=True, repr=False)
class StandingFollowOnWrite:
    """Internal capability for this one Alembic call, never a supplied callback."""

    plan: StandingFollowOnUpgrade
    authority: Authority
    target: Target
    ticket: UUID
    until: datetime
    decision: FollowOn
    previous: Interval
    connection: Connection
    transaction: object
    used: bool = field(default=False, init=False)

    def check(self, c: Connection, revision: str) -> None:
        self.plan.validate(self.authority)
        self.plan._match(self.decision)
        if (
            not self.authority.followon_bound
            or self.authority.in_flight(self.target, Role.MIGRATION, self.until)
            != (self.ticket, "upgrade")
            or self.connection is not c
            or c.closed
            or c.invalidated
            or c.in_nested_transaction()
            or not c.in_transaction()
            or c.get_transaction() is not self.transaction
        ):
            raise Denied
        identity = c.exec_driver_sql(
            "SELECT current_database(),session_user,current_user=session_user,"
            "(SELECT version_num FROM public.gmi_alembic_version)"
        ).one()
        expected = self.target.database, self.target.migration, True, revision
        if tuple(identity) != expected or self.authority.in_flight(
            self.target, Role.MIGRATION, self.until
        ) != (self.ticket, "upgrade"):
            raise Denied
        self.decision.before_install(
            self.plan.history.evidence, self.previous, datetime.now(UTC)
        )

    def append(self, c: Connection) -> None:
        from tools.database_standing_followon import install

        if self.used:
            raise Denied
        self.used = True
        self.check(c, self.plan.before.revision)
        install(
            c,
            self.decision,
            reviewed=self.plan.history.evidence,
            previous=self.previous,
        )
        self.check(c, self.plan.before.revision)


@dataclass(frozen=True)
class _HistoryUpgrade(HostedUpgrade):
    """One controlled installation preserving the frozen SC175 history."""

    history: PreparationHistory = field(repr=False)

    def validate(self, authority: Authority) -> None:
        from game_market_intel.storage.postgresql import (
            observation_validity_catalog,
            position_zero_catalog,
            review_preparation_catalog,
            standing_continuation_catalog,
            standing_eleventh_catalog,
            standing_expired_catalog,
            standing_expired_upgrade,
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
        from game_market_intel.storage.postgresql.review_preparation_upgrade import (
            History,
        )

        if type(self) is ReviewPreparationUpgrade:
            before = standing_followon_catalog.REVISION
            after = review_preparation_catalog.REVISION
        elif type(self) is ObservationValidityUpgrade:
            before = review_preparation_catalog.REVISION
            after = observation_validity_catalog.REVISION
        elif type(self) is StandingFinalUpgrade:
            before = observation_validity_catalog.REVISION
            after = standing_final_catalog.REVISION
        elif type(self) is StandingContinuationUpgrade:
            before = standing_final_catalog.REVISION
            after = standing_continuation_catalog.REVISION
        elif type(self) is StandingSuccessorUpgrade:
            before = standing_continuation_catalog.REVISION
            after = standing_successor_catalog.REVISION
        elif type(self) is StandingResumeUpgrade:
            before = standing_successor_catalog.REVISION
            after = standing_resume_catalog.REVISION
        elif type(self) is StandingReentryUpgrade:
            before = standing_resume_catalog.REVISION
            after = standing_reentry_catalog.REVISION
        elif type(self) is StandingReturnUpgrade:
            before = standing_reentry_catalog.REVISION
            after = standing_return_catalog.REVISION
        elif type(self) is PositionZeroUpgrade:
            before = standing_return_catalog.REVISION
            after = position_zero_catalog.REVISION
        elif type(self) is StandingTenthUpgrade:
            before = position_zero_catalog.REVISION
            after = standing_tenth_catalog.REVISION
        elif type(self) is StandingEleventhUpgrade:
            before = standing_tenth_catalog.REVISION
            after = standing_eleventh_catalog.REVISION
        elif type(self) is StandingTwelfthUpgrade:
            before = standing_eleventh_catalog.REVISION
            after = standing_twelfth_catalog.REVISION
        elif type(self) is StandingSuccessionsUpgrade:
            before = standing_twelfth_catalog.REVISION
            after = standing_successions_catalog.REVISION
        elif type(self) is StandingExpiredUpgrade:
            before = standing_successions_catalog.REVISION
            after = standing_expired_catalog.REVISION
        elif type(self) is StandingReplacementUpgrade:
            before = standing_expired_catalog.REVISION
            after = standing_replacement_catalog.REVISION
        else:
            raise Denied
        witness = (
            standing_expired_upgrade.History
            if type(self) in (StandingExpiredUpgrade, StandingReplacementUpgrade)
            else History
        )
        if (
            not authority.scope.controlled_upgrade
            or self.before.revision != before
            or self.after.revision != after
            or type(self.history) is not witness
        ):
            raise Denied
        try:
            self.history.validate()
        except (TypeError, ValueError):
            raise Denied from None
        super().validate(authority)

    def _apply(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        """Keep the original migration transaction through the post-stamp check."""
        from alembic import command

        self.validate(authority)
        _require_panel_writer(config)
        c = config.attributes["connection"]
        if (
            not isinstance(c, Connection)
            or c.in_nested_transaction()
            or any(k.startswith("gmi_") for k in config.attributes)
        ):
            raise Denied
        tx = c.get_transaction()
        if tx is None:
            raise Denied
        change: (
            ReviewPreparationWrite
            | ObservationValidityWrite
            | StandingFinalWrite
            | StandingContinuationWrite
            | StandingSuccessorWrite
            | StandingResumeWrite
            | StandingReentryWrite
            | StandingReturnWrite
            | PositionZeroWrite
            | StandingTenthWrite
            | StandingEleventhWrite
            | StandingTwelfthWrite
            | StandingSuccessionsWrite
            | StandingExpiredWrite
            | StandingReplacementWrite
        )
        if type(self) is ReviewPreparationUpgrade:
            key = REVIEW_PREPARATION
            change = ReviewPreparationWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._review_preparation(change)
        elif type(self) is ObservationValidityUpgrade:
            key = OBSERVATION_VALIDITY
            change = ObservationValidityWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._observation_validity(change)
        elif type(self) is StandingFinalUpgrade:
            key = STANDING_FINAL
            change = StandingFinalWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_final(change)
        elif type(self) is StandingContinuationUpgrade:
            key = STANDING_CONTINUATION
            change = StandingContinuationWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._standing_continuation(change)
        elif type(self) is StandingSuccessorUpgrade:
            key = STANDING_SUCCESSOR
            change = StandingSuccessorWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._standing_successor(change)
        elif type(self) is StandingResumeUpgrade:
            key = STANDING_RESUME
            change = StandingResumeWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_resume(change)
        elif type(self) is StandingReentryUpgrade:
            key = STANDING_REENTRY
            change = StandingReentryWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_reentry(change)
        elif type(self) is StandingReturnUpgrade:
            key = STANDING_RETURN
            change = StandingReturnWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_return(change)
        elif type(self) is PositionZeroUpgrade:
            key = POSITION_ZERO
            change = PositionZeroWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._position_zero(change)
        elif type(self) is StandingTenthUpgrade:
            key = STANDING_TENTH
            change = StandingTenthWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_tenth(change)
        elif type(self) is StandingEleventhUpgrade:
            key = STANDING_ELEVENTH
            change = StandingEleventhWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._standing_eleventh(change)
        elif type(self) is StandingTwelfthUpgrade:
            key = STANDING_TWELFTH
            change = StandingTwelfthWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_twelfth(change)
        elif type(self) is StandingSuccessionsUpgrade:
            key = STANDING_SUCCESSIONS
            change = StandingSuccessionsWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._standing_successions(change)
        elif type(self) is StandingExpiredUpgrade:
            key = STANDING_EXPIRED
            change = StandingExpiredWrite(self, authority, target, ticket, until, c, tx)
            bound = authority._standing_expired(change)
        elif type(self) is StandingReplacementUpgrade:
            key = STANDING_REPLACEMENT
            change = StandingReplacementWrite(
                self, authority, target, ticket, until, c, tx
            )
            bound = authority._standing_replacement(change)
        else:
            raise Denied
        with bound:
            change.check(c, self.before.revision)
            config.attributes[key] = change
            try:
                command.upgrade(config, self.after.revision)
                if (
                    not change.used
                    or config.attributes.get("connection") is not c
                    or any(k.startswith("gmi_") for k in config.attributes)
                ):
                    raise Denied
            finally:
                config.attributes.pop(key, None)


@dataclass(frozen=True)
class ReviewPreparationUpgrade(_HistoryUpgrade):
    """One empty SC175 installation. No renewal, enrollment or payment."""

    def apply_review_preparation(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not ReviewPreparationUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_review_preparation(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        """Verify the empty installation and its history in this Owner snapshot."""
        return authority.observe_review_preparation(c, target, until, self)


@dataclass(frozen=True)
class ObservationValidityUpgrade(_HistoryUpgrade):
    """One SC176 validity correction. SC175 stays empty and disabled."""

    def apply_observation_validity(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not ObservationValidityUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_observation_validity(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_observation_validity(c, target, until, self)


@dataclass(frozen=True)
class StandingFinalUpgrade(_HistoryUpgrade):
    """Install the SC177 final route without activating or debiting it."""

    def apply_standing_final(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingFinalUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_final(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_final(c, target, until, self)


@dataclass(frozen=True)
class StandingContinuationUpgrade(_HistoryUpgrade):
    """Install the SC178 fifth round without activating or debiting it."""

    def apply_standing_continuation(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingContinuationUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_continuation(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_continuation(c, target, until, self)


@dataclass(frozen=True)
class StandingSuccessorUpgrade(_HistoryUpgrade):
    """Install the SC179 sixth round without activating or debiting it."""

    def apply_standing_successor(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingSuccessorUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_successor(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_successor(c, target, until, self)


@dataclass(frozen=True)
class StandingResumeUpgrade(_HistoryUpgrade):
    """Install the SC180 seventh round without activating or debiting it."""

    def apply_standing_resume(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingResumeUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_resume(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_resume(c, target, until, self)


@dataclass(frozen=True)
class StandingReentryUpgrade(_HistoryUpgrade):
    """Install the SC181 eighth round without activating or debiting it."""

    def apply_standing_reentry(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingReentryUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_reentry(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_reentry(c, target, until, self)


@dataclass(frozen=True)
class StandingReturnUpgrade(_HistoryUpgrade):
    """Install the SC182 ninth round without activating or debiting it."""

    def apply_standing_return(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingReturnUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_return(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_return(c, target, until, self)


@dataclass(frozen=True)
class PositionZeroUpgrade(_HistoryUpgrade):
    """Install the empty SC183 projection without issuing a preview."""

    installation: position_zero.Installation = field(repr=False)

    def validate(self, authority: Authority) -> None:
        try:
            position_zero.reviewed(self.installation)
        except (ValueError, OSError):
            raise Denied from None
        super().validate(authority)

    def apply_position_zero(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not PositionZeroUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_position_zero(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_position_zero(c, target, until, self)


@dataclass(frozen=True)
class StandingTenthUpgrade(_HistoryUpgrade):
    """Install the SC184 tenth round without activating or debiting it."""

    def apply_standing_tenth(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingTenthUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_tenth(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_tenth(c, target, until, self)


@dataclass(frozen=True)
class StandingEleventhUpgrade(_HistoryUpgrade):
    """Install the SC185 eleventh round without activating or debiting it."""

    def apply_standing_eleventh(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingEleventhUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_eleventh(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_eleventh(c, target, until, self)


@dataclass(frozen=True)
class StandingTwelfthUpgrade(_HistoryUpgrade):
    """Install SC186 without activating a receiver or spending its allowance."""

    def apply_standing_twelfth(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingTwelfthUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_twelfth(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_twelfth(c, target, until, self)


@dataclass(frozen=True)
class StandingSuccessionsUpgrade(_HistoryUpgrade):
    """Install SC187 with no successor authorization or receiver activation."""

    def apply_standing_successions(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingSuccessionsUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_successions(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_successions(c, target, until, self)


@dataclass(frozen=True)
class StandingExpiredUpgrade(_HistoryUpgrade):
    """Preserve stopped successors and expired first tasks without admitting work."""

    history: ExpiredHistory = field(repr=False)

    def apply_standing_expired(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingExpiredUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_expired(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_expired(c, target, until, self)


@dataclass(frozen=True)
class StandingReplacementUpgrade(_HistoryUpgrade):
    """Add an empty replacement register while preserving prior grants."""

    history: ExpiredHistory = field(repr=False)

    def apply_standing_replacement(
        self,
        config: Config,
        authority: Authority,
        target: Target,
        ticket: UUID,
        until: datetime,
    ) -> None:
        if type(self) is not StandingReplacementUpgrade:
            raise Denied
        self._apply(config, authority, target, ticket, until)

    def confirm_standing_replacement(
        self, c: Connection, authority: Authority, target: Target, until: datetime
    ) -> str:
        return authority.observe_standing_replacement(c, target, until, self)


@dataclass(frozen=True, slots=True, repr=False)
class _HistoryWrite:
    """Bind the revision body and its receipt to one live connection and ticket."""

    plan: (
        ReviewPreparationUpgrade
        | ObservationValidityUpgrade
        | StandingFinalUpgrade
        | StandingContinuationUpgrade
        | StandingSuccessorUpgrade
        | StandingResumeUpgrade
        | StandingReentryUpgrade
        | StandingReturnUpgrade
        | PositionZeroUpgrade
        | StandingTenthUpgrade
        | StandingEleventhUpgrade
        | StandingTwelfthUpgrade
        | StandingSuccessionsUpgrade
        | StandingExpiredUpgrade
        | StandingReplacementUpgrade
    )
    authority: Authority
    target: Target
    ticket: UUID
    until: datetime
    connection: Connection
    transaction: object
    used: bool = field(default=False, init=False)

    def _active(self, c: Connection) -> None:
        if (
            self.authority._preparation_write is not self
            or self.authority.in_flight(self.target, Role.MIGRATION, self.until)
            != (self.ticket, "upgrade")
            or self.connection is not c
            or c.closed
            or c.invalidated
            or c.in_nested_transaction()
            or not c.in_transaction()
            or c.get_transaction() is not self.transaction
        ):
            raise Denied

    def check(self, c: Connection, revision: str) -> None:
        expected_plan: type[_HistoryUpgrade]
        if type(self) is ReviewPreparationWrite:
            expected_plan = ReviewPreparationUpgrade
        elif type(self) is ObservationValidityWrite:
            expected_plan = ObservationValidityUpgrade
        elif type(self) is StandingFinalWrite:
            expected_plan = StandingFinalUpgrade
        elif type(self) is StandingContinuationWrite:
            expected_plan = StandingContinuationUpgrade
        elif type(self) is StandingSuccessorWrite:
            expected_plan = StandingSuccessorUpgrade
        elif type(self) is StandingResumeWrite:
            expected_plan = StandingResumeUpgrade
        elif type(self) is StandingReentryWrite:
            expected_plan = StandingReentryUpgrade
        elif type(self) is StandingReturnWrite:
            expected_plan = StandingReturnUpgrade
        elif type(self) is PositionZeroWrite:
            expected_plan = PositionZeroUpgrade
        elif type(self) is StandingTenthWrite:
            expected_plan = StandingTenthUpgrade
        elif type(self) is StandingEleventhWrite:
            expected_plan = StandingEleventhUpgrade
        elif type(self) is StandingTwelfthWrite:
            expected_plan = StandingTwelfthUpgrade
        elif type(self) is StandingSuccessionsWrite:
            expected_plan = StandingSuccessionsUpgrade
        elif type(self) is StandingExpiredWrite:
            expected_plan = StandingExpiredUpgrade
        elif type(self) is StandingReplacementWrite:
            expected_plan = StandingReplacementUpgrade
        else:
            raise Denied
        if (
            type(self.plan) is not expected_plan
            or revision != (self.plan.after if self.used else self.plan.before).revision
        ):
            raise Denied
        self.plan.validate(self.authority)
        self._active(c)
        identity = c.exec_driver_sql(
            "SELECT current_database(),session_user,current_user=session_user,"
            "(SELECT version_num FROM public.gmi_alembic_version)"
        ).one()
        self._active(c)
        expected = self.target.database, self.target.migration, True, revision
        if tuple(identity) != expected:
            raise Denied

    def consume(self, c: Connection) -> None:
        if self.used:
            raise Denied
        self.check(c, self.plan.before.revision)
        object.__setattr__(self, "used", True)

    def verify_installed(self) -> None:
        from game_market_intel.storage.postgresql import (
            observation_validity_upgrade,
            position_zero_upgrade,
            review_preparation_upgrade,
            standing_continuation_upgrade,
            standing_eleventh_upgrade,
            standing_expired_upgrade,
            standing_final_upgrade,
            standing_reentry_upgrade,
            standing_replacement_upgrade,
            standing_resume_upgrade,
            standing_return_upgrade,
            standing_successions_upgrade,
            standing_successor_upgrade,
            standing_tenth_upgrade,
            standing_twelfth_upgrade,
        )

        c = self.connection
        self.check(c, self.plan.after.revision)
        if type(self) is ReviewPreparationWrite:
            review_preparation_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is ObservationValidityWrite:
            observation_validity_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is StandingFinalWrite:
            standing_final_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingContinuationWrite:
            standing_continuation_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is StandingSuccessorWrite:
            standing_successor_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is StandingResumeWrite:
            standing_resume_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingReentryWrite:
            standing_reentry_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingReturnWrite:
            standing_return_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is PositionZeroWrite:
            position_zero_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingTenthWrite:
            standing_tenth_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingEleventhWrite:
            standing_eleventh_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is StandingTwelfthWrite:
            standing_twelfth_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingSuccessionsWrite:
            standing_successions_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        elif type(self) is StandingExpiredWrite:
            standing_expired_upgrade.require_installed(c, self.plan.history, self.until)
        elif type(self) is StandingReplacementWrite:
            standing_replacement_upgrade.require_installed(
                c, self.plan.history, self.until
            )
        else:
            raise Denied
        self.check(c, self.plan.after.revision)


@dataclass(frozen=True, slots=True, repr=False)
class ReviewPreparationWrite(_HistoryWrite):
    plan: ReviewPreparationUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class ObservationValidityWrite(_HistoryWrite):
    plan: ObservationValidityUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingFinalWrite(_HistoryWrite):
    plan: StandingFinalUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingContinuationWrite(_HistoryWrite):
    plan: StandingContinuationUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingSuccessorWrite(_HistoryWrite):
    plan: StandingSuccessorUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingResumeWrite(_HistoryWrite):
    plan: StandingResumeUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingReentryWrite(_HistoryWrite):
    plan: StandingReentryUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingReturnWrite(_HistoryWrite):
    plan: StandingReturnUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class PositionZeroWrite(_HistoryWrite):
    plan: PositionZeroUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingTenthWrite(_HistoryWrite):
    plan: StandingTenthUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingEleventhWrite(_HistoryWrite):
    plan: StandingEleventhUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingTwelfthWrite(_HistoryWrite):
    plan: StandingTwelfthUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingSuccessionsWrite(_HistoryWrite):
    plan: StandingSuccessionsUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingExpiredWrite(_HistoryWrite):
    plan: StandingExpiredUpgrade


@dataclass(frozen=True, slots=True, repr=False)
class StandingReplacementWrite(_HistoryWrite):
    plan: StandingReplacementUpgrade


@dataclass(frozen=True)
class Observation:
    """One new database snapshot for the assigned read step."""

    connection: UUID
    target_hash: str
    role: Role
    catalog: Catalog
    deployment: str
    controls: str
    protected: str
    fees: str
    history: str
    audit: str
    pending: int
    risk: int
    clients: int
    online: bool
    worker_ready: bool


@dataclass(frozen=True)
class RenewalObservation(Observation):
    """An Owner verified the original grant and the new row in this read."""

    renewal_proof: str = field(repr=False)


@dataclass(frozen=True)
class ReviewPreparationObservation(Observation):
    """One SC175 readback bound to the current Owner ticket."""

    preparation_proof: str = field(repr=False)


@dataclass(frozen=True)
class ObservationValidityObservation(Observation):
    """One SC176 readback bound to the current Owner ticket."""

    validity_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingFinalObservation(Observation):
    """One SC177 readback bound to the current Owner ticket."""

    standing_final_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingContinuationObservation(Observation):
    """One SC178 readback bound to the current Owner ticket."""

    standing_continuation_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingSuccessorObservation(Observation):
    """One SC179 readback bound to the current Owner ticket."""

    standing_successor_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingResumeObservation(Observation):
    """One SC180 readback bound to the current Owner ticket."""

    standing_resume_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingReentryObservation(Observation):
    """One SC181 readback bound to the current Owner ticket."""

    standing_reentry_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingReturnObservation(Observation):
    """One SC182 readback bound to the current Owner ticket."""

    standing_return_proof: str = field(repr=False)


@dataclass(frozen=True)
class PositionZeroObservation(Observation):
    """One SC183 readback bound to the current Owner ticket."""

    position_zero_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingTenthObservation(Observation):
    """One SC184 readback bound to the current Owner ticket."""

    standing_tenth_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingEleventhObservation(Observation):
    """One SC185 readback bound to the current Owner ticket."""

    standing_eleventh_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingTwelfthObservation(Observation):
    """One SC186 readback bound to the current Owner ticket."""

    standing_twelfth_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingSuccessionsObservation(Observation):
    """One SC187 readback bound to the current Owner ticket."""

    standing_successions_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingExpiredObservation(Observation):
    """SC188 preserved history bound to one independent Owner snapshot."""

    standing_expired_proof: str = field(repr=False)


@dataclass(frozen=True)
class StandingReplacementObservation(Observation):
    """SC189 history and empty register in one independent Owner snapshot."""

    standing_replacement_proof: str = field(repr=False)


@dataclass(frozen=True)
class RetirementObservation(Observation):
    """Verified journal projection and complete rows, including actual times."""

    journal: str = field(repr=False)
    complete: str = field(repr=False)


class Adapter(Protocol):
    """Only reviewed code may implement these ports.

    An observation is a new role-checked, read-only transaction. The hashes
    cover normalized projections with separately verified expected changes.
    The writer must recheck the exact preimage under its own lock and consume
    the durable operation ID. It must return only after commit acknowledgement.
    Service actions require independently verified platform readback.
    """

    async def observe(self, role: Role, until: datetime) -> Observation: ...

    async def change(
        self, action: str, ticket: UUID, previous: Observation, until: datetime
    ) -> Verified | None: ...


def adapter_pin(adapter: Adapter) -> str:
    """Bind both methods to one reviewed, regular file in the trusted launcher.

    The caller checks dependencies and pins the source before importing it.
    This extra check detects a different adapter at the time of use.
    """
    cls = type(adapter)
    path = inspect.getsourcefile(cls)
    if not path or not Path(path).is_absolute() or Path(path).is_symlink():
        raise Denied
    for method in (adapter.observe, adapter.change):
        if (
            not inspect.ismethod(method)
            or method.__self__ is not adapter
            or inspect.getsourcefile(method) != path
            or not inspect.iscoroutinefunction(method)
        ):
            raise Denied
    return digest(
        [cls.__qualname__, hashlib.sha256(Path(path).read_bytes()).hexdigest()]
    )


@dataclass(frozen=True)
class Receipt:
    scope: str
    before: str
    after: str
    protected: str
    history: str
    fees: str
    connections: int


class Coordinator:
    """One bounded run, including conservation and restoration of prior controls."""

    def __init__(
        self,
        target: Target,
        authority: Authority,
        plan: Upgrade,
        adapter: Adapter,
        *,
        scope_pin: str | None = None,
        reconciliation: RecoveryEvidence | None = None,
    ) -> None:
        plan.validate(authority)
        if authority.scope.controlled_upgrade:
            from game_market_intel.storage.postgresql import (
                choice_panel_catalog,
                citation_panel_catalog,
                combined_panel_catalog,
                independent_panel_catalog,
                ordered_panel_catalog,
                panel_blocks_catalog,
                panel_execution_catalog,
                panel_inline_catalog,
                panel_recovery_catalog,
                panel_renewal_catalog,
                panel_retirement_catalog,
                replacement_panel_catalog,
                standing_followon_catalog,
            )

            accepted = (
                HostedUpgrade,
                DispatchUpgrade,
                StandingUpgrade,
                StandingFollowOnUpgrade,
                ReviewPreparationUpgrade,
                ObservationValidityUpgrade,
                StandingFinalUpgrade,
                StandingContinuationUpgrade,
                StandingSuccessorUpgrade,
                StandingResumeUpgrade,
                StandingReentryUpgrade,
                StandingReturnUpgrade,
                PositionZeroUpgrade,
                StandingTenthUpgrade,
                StandingEleventhUpgrade,
                StandingTwelfthUpgrade,
                StandingSuccessionsUpgrade,
                StandingExpiredUpgrade,
                StandingReplacementUpgrade,
                PanelUpgrade,
                CombinedUpgrade,
                OrderedUpgrade,
                CitationUpgrade,
                ReplacementUpgrade,
                ChoiceUpgrade,
                ExecutionUpgrade,
                PanelRecoveryUpgrade,
                PanelInlineUpgrade,
                PanelBlocksUpgrade,
                PanelRenewalUpgrade,
                PanelRetirementUpgrade,
            )
            if (
                scope_pin is None
                or type(plan) not in accepted
                or (type(plan) is PanelUpgrade)
                != (plan.after.revision == independent_panel_catalog.REVISION)
                or (type(plan) is CombinedUpgrade)
                != (plan.after.revision == combined_panel_catalog.REVISION)
                or (type(plan) is OrderedUpgrade)
                != (plan.after.revision == ordered_panel_catalog.REVISION)
                or (type(plan) is CitationUpgrade)
                != (plan.after.revision == citation_panel_catalog.REVISION)
                or (type(plan) is ReplacementUpgrade)
                != (plan.after.revision == replacement_panel_catalog.REVISION)
                or (type(plan) is ChoiceUpgrade)
                != (plan.after.revision == choice_panel_catalog.REVISION)
                or (type(plan) is ExecutionUpgrade)
                != (plan.after.revision == panel_execution_catalog.REVISION)
                or (type(plan) is PanelRecoveryUpgrade)
                != (plan.after.revision == panel_recovery_catalog.REVISION)
                or (type(plan) is PanelInlineUpgrade)
                != (plan.after.revision == panel_inline_catalog.REVISION)
                or (type(plan) is PanelBlocksUpgrade)
                != (plan.after.revision == panel_blocks_catalog.REVISION)
                or (type(plan) is PanelRenewalUpgrade)
                != (plan.after.revision == panel_renewal_catalog.REVISION)
                or (type(plan) is PanelRetirementUpgrade)
                != (plan.after.revision == panel_retirement_catalog.REVISION)
                or (type(plan) is StandingFollowOnUpgrade)
                != (plan.after.revision == standing_followon_catalog.REVISION)
                or (
                    type(plan)
                    in (
                        PanelRetirementUpgrade,
                        ReviewPreparationUpgrade,
                        ObservationValidityUpgrade,
                        StandingFinalUpgrade,
                        StandingContinuationUpgrade,
                        StandingSuccessorUpgrade,
                        StandingResumeUpgrade,
                        StandingReentryUpgrade,
                        StandingReturnUpgrade,
                        PositionZeroUpgrade,
                        StandingTenthUpgrade,
                        StandingEleventhUpgrade,
                        StandingTwelfthUpgrade,
                        StandingExpiredUpgrade,
                        StandingReplacementUpgrade,
                    )
                    and reconciliation is not None
                )
                or (
                    reconciliation is not None
                    and (
                        (type(plan) is StandingFollowOnUpgrade)
                        != (type(reconciliation) is FollowOnReturn)
                        or (type(plan) is StandingSuccessionsUpgrade)
                        != (type(reconciliation) is SuccessionReturn)
                    )
                )
                or plan.plan != adapter_pin(adapter)
                or not checksum(plan.paused_controls)
                or len(
                    {
                        plan.recovery,
                        plan.compatibility,
                        plan.deployment,
                        plan.plan,
                        plan.paused_controls,
                        plan.before.access,
                        plan.after.access,
                        authority.scope.mapping_receipt,
                        authority.scope.fee_receipt,
                    }
                )
                != 9
            ):
                raise Denied
            if reconciliation is not None and (
                type(reconciliation)
                not in (
                    Reconciliation,
                    SuspensionRecovery,
                    ReleaseRecovery,
                    ConnectRecovery,
                    FollowOnReturn,
                    SuccessionReturn,
                    PanelReturn,
                    PanelQuiescenceReturn,
                )
                or plan.recovery != digest(asdict(reconciliation))
            ):
                raise Denied
            if isinstance(reconciliation, (PanelReturn, PanelQuiescenceReturn)):
                if type(plan) is not PanelBlocksUpgrade:
                    raise Denied
                reconciliation.require_transfer(authority._journal, plan)
            if isinstance(reconciliation, (FollowOnReturn, SuccessionReturn)):
                journal = authority._journal
                if (
                    not isinstance(
                        plan, (StandingFollowOnUpgrade, StandingSuccessionsUpgrade)
                    )
                    or journal is None
                    or reconciliation.history != digest(asdict(plan.history))
                ):
                    raise Denied
                claim = digest(
                    [
                        authority.scope.environment,
                        target.project,
                        target.branch,
                        target.database,
                        plan.after.revision,
                    ]
                )
                slot = journal.with_name(f"{claim}.reconciled-upgrade")
                if slot.exists() or slot.is_symlink():
                    raise Denied
                reconciliation.verify(slot.with_suffix(".upgrade"), authority.scope)
            authority._register_controlled(target, scope_pin, reconciliation)
        elif scope_pin is not None or reconciliation is not None:
            raise Denied
        self._target = target
        self._auth = authority
        self._plan = plan
        self._adapter = adapter
        self._paused = plan.paused_controls
        self._seen: set[UUID] = set()
        self._journals: dict[bool, str] = {}
        self._started = False
        self.uncertain: str | None = None
        self.last_read: Observation | None = None
        self.failures: tuple[Failure, ...] = ()
        self._stage = Stage.PREFLIGHT
        self._step_start = monotonic()

    def _issue(self, step: str, seconds: int) -> tuple[UUID, datetime]:
        end = datetime.now(UTC) + timedelta(seconds=seconds)
        ticket = self._auth.issue(
            self._target, self._auth.upgrade_roles[step], Purpose.MIGRATE, end, step
        )
        return ticket, end

    async def _observe(self, step: str) -> Observation:
        self._step_start = monotonic()
        self._stage = (
            Stage.RECONCILE
            if step == "reconcile"
            else Stage.READ
            if step in ("baseline", "precheck", "controls")
            else Stage.READBACK
        )
        with capture(self._stage):
            return await self._read(step)

    def _check_journal(
        self, step: str, row: Observation, plan: PanelRetirementUpgrade
    ) -> None:
        # The audit field still covers the control switches. Check the two
        # append-only journals separately, including across role changes.
        if step in ("baseline", "precheck", "controls", "drain", "quiescent"):
            after = False
        elif step in ("postcheck", "conservation", "readiness", "switches", "final"):
            after = True
        elif step == "reconcile" and row.catalog in (plan.before, plan.after):
            after = row.catalog == plan.after
        else:
            raise Denied
        if (
            type(row) is not RetirementObservation
            or row.journal != (plan.final_journal if after else plan.prior_journal)
            or not _distinct_pins(row.journal, row.complete)
            or (
                after
                and (
                    False not in self._journals or row.complete == self._journals[False]
                )
            )
            or self._journals.setdefault(after, row.complete) != row.complete
        ):
            raise Denied

    async def _read(self, step: str) -> Observation:
        # Issue once for the complete read, including journal verification.
        ticket, until = self._issue(step, 100)
        role = self._auth.upgrade_roles[step]
        try:
            with capture(self._stage):
                async with asyncio.timeout_at(
                    asyncio.get_running_loop().time()
                    + (until - datetime.now(UTC)).total_seconds()
                ):
                    row = await self._adapter.observe(role, until)
            if type(self._plan) is PanelRetirementUpgrade:
                self._check_journal(step, row, self._plan)
            if (
                datetime.now(UTC) >= until
                or row.connection in self._seen
                or not isinstance(row.connection, UUID)
                or row.role is not role
                or (
                    type(self._plan) is ReviewPreparationUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not ReviewPreparationObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_preparation(
                            ticket, step, self._plan.receipt(), row.preparation_proof
                        )
                    )
                )
                or (
                    type(self._plan) is ObservationValidityUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not ObservationValidityObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_validity(
                            ticket, step, self._plan.receipt(), row.validity_proof
                        )
                    )
                )
                or (
                    type(self._plan) is StandingFinalUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingFinalObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_final(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_final_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingContinuationUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingContinuationObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_continuation(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_continuation_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingSuccessorUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingSuccessorObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_successor(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_successor_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingResumeUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingResumeObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_resume(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_resume_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingReentryUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingReentryObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_reentry(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_reentry_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingReturnUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingReturnObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_return(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_return_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is PositionZeroUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not PositionZeroObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_position_zero(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.position_zero_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingTenthUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingTenthObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_tenth(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_tenth_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingEleventhUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingEleventhObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_eleventh(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_eleventh_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingTwelfthUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingTwelfthObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_twelfth(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_twelfth_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingSuccessionsUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingSuccessionsObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_successions(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_successions_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingExpiredUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingExpiredObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_expired(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_expired_proof,
                        )
                    )
                )
                or (
                    type(self._plan) is StandingReplacementUpgrade
                    and step in PREPARATION_CHECKS
                    and (
                        type(row) is not StandingReplacementObservation
                        or row.catalog != self._plan.after
                        or self._auth.in_flight(self._target, role, until)
                        != (ticket, step)
                        or not self._auth.observed_standing_replacement(
                            ticket,
                            step,
                            self._plan.receipt(),
                            row.standing_replacement_proof,
                        )
                    )
                )
                or (
                    isinstance(self._plan, (StandingUpgrade, StandingFollowOnUpgrade))
                    and step in RENEWAL_CHECKS
                    and (
                        type(row) is not RenewalObservation
                        or not self._auth.observed_renewal(
                            ticket, step, self._plan.renewal, row.renewal_proof
                        )
                    )
                )
                or row.target_hash != self._auth.scope.target_hash
                or row.deployment != self._plan.deployment
                or row.risk != 0
                or min(row.clients, row.pending) < 0
                or not all(
                    checksum(h)
                    for h in (
                        row.protected,
                        row.history,
                        row.fees,
                        row.audit,
                        row.controls,
                    )
                )
            ):
                raise Denied
        except (Exception, asyncio.CancelledError) as exc:
            self._auth.finish(ticket, diagnose(exc, Stage.READ)[0])
            raise Denied from None
        self._seen.add(row.connection)
        self.last_read = row
        self._auth.finish(ticket, Outcome.OK)
        return row

    async def _change(self, step: str, row: Observation) -> None:
        if self.uncertain is not None:
            raise Denied
        self._step_start = monotonic()
        self._stage = {
            "upgrade": Stage.UPGRADE,
            "restore": Stage.RESTORE,
            "resume": Stage.RESTORE,
        }.get(step, Stage.WRITE)
        policy = self._plan.hosting if isinstance(self._plan, HostedUpgrade) else None
        if step in ("suspend", "resume"):
            seconds = (
                policy.seconds("suspend" if step == "suspend" else "resume")
                if policy
                else 180
            )
        else:
            seconds = 100
        with capture(self._stage):
            ticket, until = self._issue(step, seconds)
        self.uncertain = step
        try:
            with capture(self._stage):
                async with asyncio.timeout((until - datetime.now(UTC)).total_seconds()):
                    proof = await self._adapter.change(step, ticket, row, until)
                kind = type(self._plan)
                if step == "upgrade" and (
                    self._auth.dispatch_bound != (kind is DispatchUpgrade)
                    or self._auth.renewal_bound != (kind is StandingUpgrade)
                    or self._auth.followon_bound != (kind is StandingFollowOnUpgrade)
                    or (
                        kind is StandingFollowOnUpgrade
                        and not self._auth.followon_checked(ticket)
                    )
                    or self._auth.review_preparation_bound
                    != (kind is ReviewPreparationUpgrade)
                    or (
                        kind is ReviewPreparationUpgrade
                        and not self._auth.review_preparation_checked(ticket)
                    )
                    or self._auth.observation_validity_bound
                    != (kind is ObservationValidityUpgrade)
                    or (
                        kind is ObservationValidityUpgrade
                        and not self._auth.observation_validity_checked(ticket)
                    )
                    or self._auth.standing_final_bound != (kind is StandingFinalUpgrade)
                    or (
                        kind is StandingFinalUpgrade
                        and not self._auth.standing_final_checked(ticket)
                    )
                    or self._auth.standing_continuation_bound
                    != (kind is StandingContinuationUpgrade)
                    or (
                        kind is StandingContinuationUpgrade
                        and not self._auth.standing_continuation_checked(ticket)
                    )
                    or self._auth.standing_successor_bound
                    != (kind is StandingSuccessorUpgrade)
                    or (
                        kind is StandingSuccessorUpgrade
                        and not self._auth.standing_successor_checked(ticket)
                    )
                    or self._auth.standing_resume_bound
                    != (kind is StandingResumeUpgrade)
                    or (
                        kind is StandingResumeUpgrade
                        and not self._auth.standing_resume_checked(ticket)
                    )
                    or self._auth.standing_reentry_bound
                    != (kind is StandingReentryUpgrade)
                    or (
                        kind is StandingReentryUpgrade
                        and not self._auth.standing_reentry_checked(ticket)
                    )
                    or self._auth.standing_return_bound
                    != (kind is StandingReturnUpgrade)
                    or (
                        kind is StandingReturnUpgrade
                        and not self._auth.standing_return_checked(ticket)
                    )
                    or self._auth.position_zero_bound != (kind is PositionZeroUpgrade)
                    or (
                        kind is PositionZeroUpgrade
                        and not self._auth.position_zero_checked(ticket)
                    )
                    or self._auth.standing_tenth_bound != (kind is StandingTenthUpgrade)
                    or (
                        kind is StandingTenthUpgrade
                        and not self._auth.standing_tenth_checked(ticket)
                    )
                    or self._auth.standing_eleventh_bound
                    != (kind is StandingEleventhUpgrade)
                    or (
                        kind is StandingEleventhUpgrade
                        and not self._auth.standing_eleventh_checked(ticket)
                    )
                    or self._auth.standing_twelfth_bound
                    != (kind is StandingTwelfthUpgrade)
                    or (
                        kind is StandingTwelfthUpgrade
                        and not self._auth.standing_twelfth_checked(ticket)
                    )
                    or self._auth.standing_successions_bound
                    != (kind is StandingSuccessionsUpgrade)
                    or (
                        kind is StandingSuccessionsUpgrade
                        and not self._auth.standing_successions_checked(ticket)
                    )
                    or self._auth.standing_expired_bound
                    != (kind is StandingExpiredUpgrade)
                    or (
                        kind is StandingExpiredUpgrade
                        and not self._auth.standing_expired_checked(ticket)
                    )
                    or self._auth.standing_replacement_bound
                    != (kind is StandingReplacementUpgrade)
                    or (
                        kind is StandingReplacementUpgrade
                        and not self._auth.standing_replacement_checked(ticket)
                    )
                    or self._auth.panel_bound != (kind is PanelUpgrade)
                    or self._auth.combined_bound != (kind is CombinedUpgrade)
                    or self._auth.ordered_bound != (kind is OrderedUpgrade)
                    or self._auth.citation_bound != (kind is CitationUpgrade)
                    or self._auth.replacement_bound != (kind is ReplacementUpgrade)
                    or self._auth.choice_bound != (kind is ChoiceUpgrade)
                    or self._auth.execution_bound != (kind is ExecutionUpgrade)
                    or self._auth.panel_recovery_bound != (kind is PanelRecoveryUpgrade)
                    or self._auth.panel_inline_bound != (kind is PanelInlineUpgrade)
                    or self._auth.panel_blocks_bound != (kind is PanelBlocksUpgrade)
                    or self._auth.panel_renewal_bound != (kind is PanelRenewalUpgrade)
                    or self._auth.panel_retirement_bound
                    != (kind is PanelRetirementUpgrade)
                ):
                    raise Denied
                if step == "assess" and (
                    kind is not PanelRenewalUpgrade
                    or not self._auth.assessment_applied(ticket)
                    or proof is not None
                ):
                    raise Denied
                if policy and step in ("suspend", "resume"):
                    verify_confirmation(
                        proof,
                        policy,
                        step,
                        ticket,
                        until,
                        self._plan.deployment,
                        datetime.now(UTC),
                    )
                if datetime.now(UTC) >= until:
                    raise Denied
        except (Exception, asyncio.CancelledError):
            self._auth.finish(ticket, Outcome.UNKNOWN)
            # Independent inspection only. Do not infer commit or reissue.
            await self._observe("reconcile")
            raise Denied from None
        self._auth.finish(ticket, Outcome.ACK)
        self.uncertain = None

    async def _require(
        self,
        step: str,
        baseline: Observation,
        catalog: Catalog,
        controls: str,
        online: bool,
    ) -> Observation:
        row = await self._observe(step)
        if (
            row.catalog != catalog
            or row.controls != controls
            or row.online is not online
            or row.worker_ready is not online
            or row.pending
            or (not online and row.clients)
            or (row.protected, row.history, row.fees)
            != (baseline.protected, baseline.history, baseline.fees)
            or (
                controls == baseline.controls
                and step in ("controls", "precheck")
                and row.audit != baseline.audit
            )
            or (step in ("drain", "switches") and row.audit == baseline.audit)
        ):
            raise Denied
        return row

    async def run(self) -> Receipt:
        if self._started:
            raise Denied
        self._started = True
        with collect_diagnostics() as events:
            try:
                return await self._sequence()
            except (Exception, asyncio.CancelledError) as exc:
                if not events:
                    record_failure(exc, self._stage, self._step_start, frozenset())
                raise
            finally:
                self.failures = tuple(events)
                # Even a successful read may fail its subsequent comparison.
                if self._auth.scope.controlled_upgrade:
                    self._auth.revoke()

    async def _sequence(self) -> Receipt:
        self._plan.validate(self._auth)
        if self._auth.scope.controlled_upgrade and self._plan.plan != adapter_pin(
            self._adapter
        ):
            raise Denied
        old, new = self._plan.before, self._plan.after
        initial = await self._observe("baseline")
        prior = initial.controls
        paused = self._paused
        if (
            initial.catalog != old
            or initial.online is not True
            or initial.worker_ready is not True
            or initial.pending
            or initial.fees != self._auth.scope.fee_receipt
            or prior == paused
            or not checksum(paused)
        ):
            raise Denied
        await self._require("precheck", initial, old, prior, True)
        controls = await self._require("controls", initial, old, prior, True)
        # Reserve sufficient time before changing intake. Never roll this
        # reservation forward on a slow deploy, lost connection or restart.
        reserve = (
            self._plan.hosting.reserve
            if isinstance(self._plan, HostedUpgrade)
            else 1460
        )
        if isinstance(self._plan, PanelRenewalUpgrade):
            if self._auth.scope.valid_until - datetime.now(UTC) < timedelta(
                seconds=self._plan.reserve
            ):
                raise Denied
        elif (
            self._auth.scope.valid_until - datetime.now(UTC)
        ).total_seconds() < reserve:
            raise Denied
        self._auth.claim_upgrade(self._target, new.revision)
        await self._change("pause", controls)
        drained = await self._require("drain", initial, old, paused, True)
        await self._change("suspend", drained)
        quiet = await self._require("quiescent", initial, old, paused, False)
        if quiet.audit != drained.audit:
            raise Denied
        await self._change("upgrade", quiet)
        check = await self._require("postcheck", initial, new, paused, False)
        verified = await self._require("conservation", initial, new, paused, False)
        if check.audit != quiet.audit or verified.audit != quiet.audit:
            raise Denied
        if type(self._plan) is PanelRenewalUpgrade:
            await self._change("assess", verified)
            assessed = await self._require("assessed", initial, new, paused, False)
            if assessed.audit == verified.audit:
                raise Denied
            verified = assessed
        await self._change("resume", verified)
        ready = await self._require("readiness", initial, new, paused, True)
        if ready.audit != verified.audit:
            raise Denied
        await self._change("restore", ready)
        switches = await self._require("switches", initial, new, prior, True)
        final = await self._require("final", initial, new, prior, True)
        if final.audit != switches.audit or final.audit == ready.audit:
            raise Denied
        return Receipt(
            self._auth.scope.key,
            digest({**asdict(initial), "connection": initial.connection.hex}),
            digest({**asdict(final), "connection": final.connection.hex}),
            final.protected,
            final.history,
            final.fees,
            len(self._seen),
        )

"""Owner-bound short transactions for remote execution evidence."""

from __future__ import annotations

import json
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_abandonment import ModelRequestAbandonment
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.storage.postgresql.daily_product_admission import (
    admit_product_transaction,
)
from game_market_intel.storage.postgresql.market_version_schema import (
    CONTRACT as MARKET_VERSION_CONTRACT,
)
from game_market_intel.storage.postgresql.paired_report_schema import (
    CONTRACT as PAIRED_REPORT_CONTRACT,
)
from game_market_intel.storage.postgresql.quality_study_schema import (
    CONTRACT as QUALITY_STUDY_CONTRACT,
)
from game_market_intel.storage.postgresql.report_stage_recovery_catalog import CONTRACT
from game_market_intel.storage.postgresql.request_site_schema import (
    CONTRACT as REQUEST_SITE_CONTRACT,
)
from game_market_intel.storage.postgresql.verified_site_catalog import (
    CONTRACT as VERIFIED_SITE_CONTRACT,
)


class PostgresqlModelExecutionRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def _bound(self) -> None:
        self._assert_active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def record(
        self,
        kind: ExecutionKind,
        binding: ModelRequestBinding,
        observation: ModelExecutionObservation | None = None,
    ) -> None:
        self._bound()
        if observation is not None and observation.binding != binding:
            raise ResearchCostUnavailable()
        if observation is not None and observation.review_interruption is not None:
            if kind != "news":
                raise ResearchCostUnavailable()
            if admit_product_transaction(self._session) not in (
                CONTRACT,
                VERIFIED_SITE_CONTRACT,
                REQUEST_SITE_CONTRACT,
                MARKET_VERSION_CONTRACT,
                QUALITY_STUDY_CONTRACT,
                PAIRED_REPORT_CONTRACT,
                "gml-security-v75-price-refresh",
                "gml-security-v76-paired-followup",
                "gml-security-v77-eligible-price-refresh",
                "gml-security-v78-site-claim-binding",
                "gml-security-v79-late-usage-wait",
                "gml-security-v80-closed-source-fees",
                "gml-security-v81-event-reservation",
                "gml-security-v82-post-review-study",
                "gml-security-v83-saved-quality-study",
                "gml-security-v84-reader-final-study",
                "gml-security-v85-reader-item-study",
                "gml-security-v86-second-game-study",
                "gml-security-v87-corrected-game-study",
                "gml-security-v88-factorio-study",
                "gml-security-v89-hollow-knight-study",
                "gml-security-v90-language-finals",
                "gml-security-v91-final-repair",
                "gml-security-v92-receipt-binding",
                "gml-security-v93-traditional-final",
                "gml-security-v94-simplified-repair",
                "gml-security-v95-traditional-repair",
                "gml-security-v96-reviewed-reading",
                "gml-security-v97-cohort-study",
                "gml-security-v98-valley-review",
                "gml-security-v99-valley-redelivery",
                "gml-security-v100-valley-pdf-delivery",
                "gml-security-v101-valley-quote-review",
                "gml-security-v102-returned-steam-readings",
                "gml-security-v103-scoped-language-finals",
                "gml-security-v104-scoped-reading",
                "gml-security-v105-remaining-language-finals",
                "gml-security-v106-first-editions",
                "gml-security-v107-attribution-finals",
                "gml-security-v108-save-feedback-final",
                "gml-security-v109-remaining-editions",
                "gml-security-v110-valley-passage-repair",
                "gml-security-v111-factorio-synthesis",
                "gml-security-v112-factorio-comparison",
                "gml-security-v113-qualified-feedback",
                "gml-security-v114-literal-feedback",
                "gml-security-v115-blind-editions",
                "gml-security-v116-after-final",
                "gml-security-v117-edition-scope",
                "gml-security-v118-first-delivery",
                "gml-security-v119-reading-history",
                "gml-security-v120-closed-edition-reading",
                "gml-security-v121-saved-reading-amendment",
                "gml-security-v122-reading-continuation",
                "gml-security-v123-verified-reading",
                "gml-security-v124-reading-recovery",
                "gml-security-v125-coverage-editions",
                "gml-security-v126-controlled-pairs",
                "gml-security-v127-source-checkpoints",
                "gml-security-v128-application-lookup",
                "gml-security-v129-provider-turns",
                "gml-security-v130-search-observation",
                "gml-security-v131-product-observation",
                "gml-security-v132-provider-intervals",
                "gml-security-v133-provider-disposition",
                "gml-security-v134-provider-intake",
                "gml-security-v135-study-continuation",
                "gml-security-v136-cited-custody",
                "gml-security-v137-source-review",
                "gml-security-v138-study-transfer",
                "gml-security-v139-acquisition-lease",
                "gml-security-v140-retained-draft",
                "gml-security-v141-draft-recheck",
                "gml-security-v142-review-resume",
                "gml-security-v143-review-revisit",
                "gml-security-v144-inventory-transfer",
                "gml-security-v145-review-transfer",
                "gml-security-v146-key-order",
                "gml-security-v147-scoped-review",
                "gml-security-v148-client-delivery",
                "gml-security-v149-sealed-pair",
                "gml-security-v150-lookup-retry",
                "gml-security-v151-source-lease",
                "gml-security-v152-observer-retry",
                "gml-security-v153-comparison-resume",
                "gml-security-v154-citation-recovery",
                "gml-security-v155-dispatch-recovery",
                "gml-security-v156-registered-recovery",
                "gml-security-v157-standing-extension",
                "gml-security-v158-operator-recovery",
                "gml-security-v159-seal-recovery",
                "gml-security-v160-third-recovery",
                "gml-security-v161-frozen-segments",
                "gml-security-v162-independent-panel",
                "gml-security-v163-combined-panel",
                "gml-security-v164-ordered-panel",
                "gml-security-v165-citation-panel",
                "gml-security-v166-replacement-panel",
                "gml-security-v167-choice-panel",
                "gml-security-v168-panel-execution",
                "gml-security-v169-panel-recovery",
                "gml-security-v170-panel-inline",
                "gml-security-v171-panel-blocks",
                "gml-security-v172-panel-renewal",
                "gml-security-v173-panel-assessment",
                "gml-security-v174-standing-followon",
                "gml-security-v175-review-preparation",
                "gml-security-v176-observation-validity",
                "gml-security-v177-standing-final",
                "gml-security-v178-standing-continuation",
                "gml-security-v179-standing-successor",
                "gml-security-v180-standing-resume",
                "gml-security-v181-standing-reentry",
                "gml-security-v182-standing-return",
                "gml-security-v183-position-zero",
                "gml-security-v184-standing-tenth",
                "gml-security-v185-standing-eleventh",
                "gml-security-v186-standing-twelfth",
                "gml-security-v187-standing-successions",
                "gml-security-v188-standing-expired",
                "gml-security-v189-standing-replacement",
            ):
                # Older catalogs store four receipt fields and settle the original call.
                observation = observation.model_copy(
                    update={"review_interruption": None}
                )
        value = self._session.execute(
            text(
                "SELECT gmi.record_model_execution(:owner,:kind,:operation,:stage,"
                "CAST(:binding AS jsonb),CAST(:observation AS jsonb))"
            ),
            {
                "owner": self._owner,
                "kind": kind,
                "operation": binding.operation_id,
                "stage": binding.stage,
                "binding": binding.model_dump_json(),
                "observation": (
                    observation.model_dump_json() if observation is not None else None
                ),
            },
        ).scalar_one()
        if value is not True:
            raise ResearchCostUnavailable()

    def abandon_before_invocation(
        self, kind: ExecutionKind, binding: ModelRequestBinding
    ) -> ModelRequestAbandonment:
        """Internal pre-create attestation; caller commits with its daily journal."""
        self._bound()
        raw = self._session.scalar(
            text(
                "SELECT gmi.abandon_model_request(:owner,:kind,:operation,:stage,"
                "CAST(:binding AS jsonb))"
            ),
            {
                "owner": self._owner,
                "kind": kind,
                "operation": binding.operation_id,
                "stage": binding.stage,
                "binding": binding.model_dump_json(),
            },
        )
        receipt = ModelRequestAbandonment.model_validate_json(json.dumps(raw))
        if receipt.kind != kind or receipt.binding != binding:
            raise ResearchCostUnavailable()
        return receipt

    def finish(self, kind: ExecutionKind, operation: UUID) -> bool:
        self._bound()
        value = self._session.execute(
            text("SELECT gmi.release_model_execution(:owner,:kind,:operation)"),
            {"owner": self._owner, "kind": kind, "operation": operation},
        ).scalar_one()
        if type(value) is not bool:
            raise ResearchCostUnavailable()
        return value

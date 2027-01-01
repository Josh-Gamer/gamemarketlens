"""Operator-only trial arming; deadlines are attached by the durable start."""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.joint_contract import (
    STREAMS,
    JointStop,
    Reference,
    SourceUseVersion,
    Stream,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.postgresql.joint_registry import (
    JointPermissionSnapshot,
    Provider,
)


class TrialSourceUse(Closed):
    stream: Stream
    version: Reference
    storage: bool
    model_text: bool
    model_metrics: bool
    display: bool
    export: bool

    def with_deadline(self, deadline: datetime | None) -> SourceUseVersion:
        return SourceUseVersion(**self.model_dump(), retention_until=deadline)


class TrialSourceAllowance(Closed):
    provider: Provider
    account_reference: Reference
    permission_snapshot: JointPermissionSnapshot
    request_limit: int = Field(strict=True, ge=1, le=100000)
    byte_limit: int = Field(strict=True, ge=1, le=10737418240)

    @model_validator(mode="after")
    def source_permission(self) -> Self:
        permission = self.permission_snapshot
        allowed = (
            {"steam_store", "steam_reviews"}
            if self.provider == "steam"
            else {self.provider}
        )
        if not set(permission.use_versions).issubset(allowed):
            raise ValueError("Trial allowance belongs to another provider.")
        if self.provider in ("steam", "wikidata") and (
            self.account_reference != "not_applicable"
            or permission.entitlement != "public_no_account"
            or permission.plan != "not_applicable"
        ):
            raise ValueError("Public sources have no account or plan.")
        return self


class TrialArmDocument(Closed):
    identity_streams: ClassVar[frozenset[Stream]] = frozenset({"igdb"})

    trial_id: UUID
    owner_user_id: UUID
    spend_policy: Literal["unlimited_total"] = "unlimited_total"
    use_versions: tuple[TrialSourceUse, ...] = Field(min_length=1, max_length=6)
    sources: tuple[TrialSourceAllowance, ...] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def consistent_permissions(self) -> Self:
        versions = {use.stream: use for use in self.use_versions}
        providers = {source.provider for source in self.sources}
        if (
            self.trial_id.int == 0
            or self.owner_user_id.int == 0
            or len(providers) != len(self.sources)
            or tuple(versions) != tuple(s for s in STREAMS if s in versions)
            or len(versions) != len(self.use_versions)
        ):
            raise ValueError("Trial source configuration is inconsistent.")
        permitted: set[Stream] = set()
        for source in self.sources:
            for stream, version in source.permission_snapshot.use_versions.items():
                use = versions.get(stream)
                if use is None or use.version != version:
                    raise ValueError("Trial source use version differs.")
                permitted.add(stream)
        if set(versions) != permitted or not any(
            use.stream in self.identity_streams
            and all((use.storage, use.display, use.export))
            for use in versions.values()
        ):
            raise ValueError("Trial discovery requires approved identity use.")
        return self


class NativeArmDocument(TrialArmDocument):
    """Operator-only successor; the database must admit the exact native profile."""

    identity_streams: ClassVar[frozenset[Stream]] = frozenset(
        {"igdb", "wikidata", "steam_store"}
    )


def arm_research_trial(session: Session, document: TrialArmDocument) -> None:
    if type(document) is NativeArmDocument:
        from game_market_intel.storage.postgresql.native_identity_catalog import (
            admit_native_catalog,
        )
        from game_market_intel.storage.postgresql.security_contract import (
            latest_security_profile,
        )
        from game_market_intel.storage.postgresql.wikidata_response_catalog import (
            WIKIDATA_SECURITY_CONTRACT,
            admit_wikidata_catalog,
        )

        connection = session.connection()
        profile = latest_security_profile(connection)
        if profile in {
            "gml-security-v26-administration",
            "gml-security-v27-controlled-policy",
            "gml-security-v28-account-restoration",
            "gml-security-v29-administration-notifications",
            "gml-security-v31-competition",
            "gml-security-v32-competition-product",
            "gml-security-v33-automatic-research",
            "gml-security-v35-ordinary-research",
            "gml-security-v36-product-expiry",
            "gml-security-v37-strategy-timing",
            "gml-security-v38-semantic-validation",
            "gml-security-v39-product-queue",
            "gml-security-v40-model-capacity",
            "gml-security-v41-historical-risk",
            "gml-security-v42-durable-artwork",
            "gml-security-v43-news-product",
            "gml-security-v44-administration-freshness",
            "gml-security-v45-product-outcomes",
            "gml-security-v46-commercial-product",
            "gml-security-v47-official-events",
            "gml-security-v48-continuing-web",
            "gml-security-v49-web-wait",
            "gml-security-v50-wait-verification",
            "gml-security-v51-news-recovery",
            "gml-security-v52-strategic-wait",
            "gml-security-v53-event-semantics",
            "gml-security-v54-commercial-regeneration",
            "gml-security-v55-root-wait",
            "gml-security-v56-password-probe",
            "gml-security-v57-saved-read-locks",
            "gml-security-v58-model-followup",
            "gml-security-v60-selected-sites",
            "gml-security-v61-site-accounting",
            "gml-security-v62-event-funding",
            "gml-security-v63-event-review-output",
            "gml-security-v64-saved-event-review",
            "gml-security-v65-saved-review-budget",
            "gml-security-v66-event-source-isolation",
            "gml-security-v67-device-sessions",
            "gml-security-v68-historical-search",
            "gml-security-v69-report-stage-recovery",
            "gml-security-v70-verified-official-sites",
            "gml-security-v71-request-site-refresh",
            "gml-security-v72-market-differences",
            "gml-security-v73-quality-study",
            "gml-security-v74-paired-report-trial",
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
            "gml-security-v34-report-custody",
            "gml-security-v30-bound-completion",
        }:
            from game_market_intel.storage.postgresql.controlled_policy_catalog import (
                admit_administration_version,
            )

            admit_administration_version(connection)
        elif profile == "gml-security-v25-session-idle60":
            from game_market_intel.storage.postgresql import session_idle60_catalog

            session_idle60_catalog.admit_session_idle60_catalog(connection)
        elif profile == "gml-security-v24-session-intent":
            from game_market_intel.storage.postgresql import session_intent_read_catalog

            session_intent_read_catalog.admit_session_intent_catalog(connection)
        elif profile == "gml-security-v23-source-schedule":
            from game_market_intel.storage.postgresql import source_schedule_catalog

            source_schedule_catalog.admit_source_schedule_catalog(connection)
        elif profile == "gml-security-v22-queue-budget":
            from game_market_intel.storage.postgresql import model_queue_budget_catalog

            model_queue_budget_catalog.admit_queue_budget_catalog(connection)
        elif profile == "gml-security-v21-daily-product":
            from game_market_intel.storage.postgresql import daily_product_catalog

            daily_product_catalog.admit_daily_product_catalog(connection)
        elif profile == "gml-security-v20-auto-recovery":
            from game_market_intel.storage.postgresql import automatic_recovery_catalog

            automatic_recovery_catalog.admit_automatic_recovery(connection)
        elif profile == "gml-security-v19-cost-input":
            from game_market_intel.storage.postgresql import cost_input_catalog

            cost_input_catalog.admit_cost_input_catalog(connection)
        elif profile == "gml-security-v18-finite-risk":
            from game_market_intel.storage.postgresql import finite_model_risk_catalog

            finite_model_risk_catalog.admit_finite_risk_catalog(connection)
        elif profile == "gml-security-v17-model-queue":
            from game_market_intel.storage.postgresql import model_queue_catalog

            model_queue_catalog.admit_model_queue_catalog(connection)
        elif profile == "gml-security-v16-model-risk":
            from game_market_intel.storage.postgresql import model_risk_catalog

            model_risk_catalog.admit_model_risk_catalog(connection)
        elif profile == "gml-security-v15-model-execution":
            from game_market_intel.storage.postgresql import model_execution_catalog

            model_execution_catalog.admit_model_execution_catalog(connection)
        elif profile == "gml-security-v14-model-recovery":
            from game_market_intel.storage.postgresql import model_recovery_catalog

            model_recovery_catalog.admit_model_recovery_catalog(connection)
        elif profile == "gml-security-v13-strategic-research":
            from game_market_intel.storage.postgresql import strategy_catalog

            strategy_catalog.admit_strategy_catalog(connection)
        elif profile == "gml-security-v12-visual-read":
            from game_market_intel.storage.postgresql import visual_read_catalog

            visual_read_catalog.admit_visual_read_catalog(connection)
        elif profile == "gml-security-v11-language-versions":
            from game_market_intel.storage.postgresql import report_language_catalog

            report_language_catalog.admit_language_catalog(connection)
        elif profile == "gml-security-v10-joint-recovery":
            from game_market_intel.storage.postgresql import joint_recovery_catalog

            joint_recovery_catalog.admit_joint_recovery_catalog(connection)
        elif profile == "gml-security-v9-report-translation":
            from game_market_intel.storage.postgresql import report_translation_catalog

            report_translation_catalog.admit_translation_catalog(connection)
        elif profile == "gml-security-v8-discovery-alias":
            from game_market_intel.storage.postgresql import discovery_alias_catalog

            discovery_alias_catalog.admit_alias_catalog(connection)
        elif profile == "gml-security-v7-discovery-recovery":
            from game_market_intel.storage.postgresql import discovery_recovery_catalog

            discovery_recovery_catalog.admit_recovery_catalog(connection)
        elif profile == "gml-security-v6-native-visual":
            from game_market_intel.storage.postgresql.native_visual_catalog import (
                admit_native_visual_catalog,
            )

            admit_native_visual_catalog(connection)
        elif profile == WIKIDATA_SECURITY_CONTRACT:
            admit_wikidata_catalog(connection)
        else:
            admit_native_catalog(connection)
        checked: TrialArmDocument = NativeArmDocument.model_validate_json(
            document.model_dump_json()
        )
    else:
        checked = TrialArmDocument.model_validate_json(document.model_dump_json())
    result = session.execute(
        text("SELECT gmi.configure_research_trial('arm',CAST(:document AS jsonb))"),
        {"document": checked.model_dump_json()},
    ).scalar_one()
    if result != {"outcome": "armed"}:
        raise JointStop("use_policy")


def close_research_trial(session: Session, trial: UUID) -> None:
    result = session.execute(
        text(
            "SELECT gmi.configure_research_trial('close',"
            "jsonb_build_object('trial_id',CAST(:trial AS text)))"
        ),
        {"trial": str(trial)},
    ).scalar_one()
    if result != {"outcome": "closed"}:
        raise JointStop("use_policy")

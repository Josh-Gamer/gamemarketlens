"""C composition shares existing owners; no catalog, SQL or provider is bypassed."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from game_market_intel.api import bff_application_resources as application
from game_market_intel.api.bff_application_capabilities import application_capabilities
from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_news_runtime import build_news_report_phases
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.api.bff_report_continuation_runtime import (
    BffReportContinuationRuntime,
)
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_bff_competition_runtime import configuration
    from test_strategy_core import NOW
else:
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_bff_competition_runtime import configuration
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("capable", [False, True])
@pytest.mark.parametrize("commercial_capable", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("queued", [False, True])
def test_history_and_worker_share_c_owners_only_after_capability(
    capable: bool,
    commercial_capable: bool,
    enabled: bool,
    queued: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = replace(configuration(enabled), product_queue_enabled=queued)
    # Only this synthetic composition test supplies the candidate capability.
    # The real registry still rejects every unvalidated successor.
    capabilities = {
        "strategy",
        "trial",
        "model_execution",
        "model_queue",
        "daily_product",
        "source_schedule",
        "competition_product",
        "automatic_research",
        "product_queue",
    }
    if capable:
        capabilities.add("news_product")
    if commercial_capable:
        capabilities.add("commercial_product")
    monkeypatch.setattr(application, "application_capabilities", lambda _: capabilities)
    read_key = Mock(side_effect=AssertionError("Startup must not read source keys."))
    monkeypatch.setattr(JointKeySource, "_read", read_key)
    transport = Mock(
        return_value=httpx.MockTransport(
            lambda _: pytest.fail("Composition must not send source requests.")
        )
    )
    commercial_transport = Mock(
        return_value=httpx.MockTransport(
            lambda _: pytest.fail("Composition must not collect commercial data.")
        )
    )
    factories = replace(
        probe.factories(),
        gamalytic_transport=commercial_transport,
        utc_clock=lambda: NOW,
        joint_synthetic=True,
        joint_transport=lambda _: httpx.MockTransport(
            lambda _: pytest.fail("Composition must not collect B.")
        ),
        news_transport=transport,
    )
    owner = application.BffApplicationResources(config, factories)
    start, close = Mock(), AsyncMock()
    monkeypatch.setattr(BffProductJobWorker, "start", start)
    monkeypatch.setattr(BffProductJobWorker, "aclose", close)

    async def run() -> None:
        async with owner.history() as history:
            assert history.strategy is not None
            assert (history.strategy.news is not None) == capable
            if history.strategy.news is not None:
                # Saved reading survives closure of new work and has no client.
                assert history.strategy.news._clock is factories.utc_clock
                assert (
                    history.strategy.news._factory is history.strategy.service._factory
                )
            products = history.products
            assert products is not None and products.retained_jobs is not None
            phases = products.report_phases
            assert (phases is not None) == (capable and enabled and queued)
            assert products.retained_jobs.phases._clock is factories.utc_clock
            if phases is not None:
                assert history.strategy is not None
                assert phases._phases is products.retained_jobs.phases
                assert phases._completion is products.completion
                assert phases._competition is history.strategy.competition
                assert phases._sources._competition is phases._competition
                commercial = phases._sources._commercial
                assert (commercial is not None) == commercial_capable
                if commercial is not None:
                    assert commercial._factory is products.requests._factory
                    assert commercial._gate is owner._source_gate
                    assert commercial._clock is factories.utc_clock
                    assert callable(commercial._key)
                news = phases._sources._news
                assert news._gate is owner._source_gate and news._gate.scheduled
                assert news._models._queue is history.strategy.service._queue
                assert news._factory is products.requests._factory
                assert news._models._factory is products.requests._factory
                assert news._clock is news._models._clock is factories.utc_clock
            if enabled and queued:
                direct = Mock(spec=BffDirectResearchRuntime)
                direct.history, direct._trial = history, Mock()
                owner._direct = direct
                owner._continuation = Mock(spec=BffReportContinuationRuntime)
                async with owner.product_worker(direct) as worker:
                    assert isinstance(worker._operation, BffProductJobOperation)
                    assert worker._operation._report_phases is phases
                assert owner._queue_worker is None
                start.assert_called_once()
                close.assert_awaited_once()
                owner._direct = owner._continuation = None
            read_key.assert_not_called()
            assert "acquire:model" not in probe.events
            assert transport.call_count == int(phases is not None)
            assert commercial_transport.call_count == int(
                phases is not None and commercial_capable
            )
        assert not owner._commercial_product_schema
        assert not owner._news_product_schema
        assert not owner._product_queue_schema
        assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]

    asyncio.run(run())


@pytest.mark.parametrize(
    "missing", ["jobs", "competition", "queue", "scheduler", "synthetic", "transport"]
)
def test_incomplete_c_composition_stops_before_io(
    missing: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = replace(configuration(), product_queue_enabled=True)
    uow = Mock(side_effect=AssertionError("Construction must not open a transaction."))
    transport = Mock(side_effect=AssertionError("Invalid composition acquired IO."))
    factories = replace(
        probe.factories(),
        joint_synthetic=missing != "synthetic",
        news_transport=None if missing == "transport" else transport,
    )
    jobs = OwnedProductJobService(uow)
    with pytest.raises(RuntimeError, match="News application resources"):
        build_news_report_phases(
            config,
            factories,
            uow,
            None if missing == "jobs" else jobs,
            OwnedProductCompletionService(uow),
            None if missing == "competition" else Mock(),
            None if missing == "queue" else Mock(),
            SourceAcquisitionGate(scheduler=None if missing == "scheduler" else Mock()),
            on_change=Mock(),
        )
    transport.assert_not_called()
    uow.assert_not_called()
    assert not probe.events


@pytest.mark.parametrize("mode", ["closed", "queue_off", "no_controlled"])
def test_disabled_c_acquires_nothing(
    mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = ResourceProbe(monkeypatch)
    config = replace(configuration(mode != "closed"), product_queue_enabled=True)
    if mode == "queue_off":
        config = replace(config, product_queue_enabled=False)
    if mode == "no_controlled":
        config = replace(config, controlled_research=None)
    transport = Mock(side_effect=AssertionError("Disabled C acquired a transport."))
    factories = replace(probe.factories(), news_transport=transport)
    assert (
        build_news_report_phases(
            config,
            factories,
            Mock(),
            None,
            Mock(),
            None,
            None,
            SourceAcquisitionGate(),
            on_change=Mock(),
        )
        is None
    )
    transport.assert_not_called()
    assert not probe.events


def test_no_admitted_predecessor_grants_candidate_news_capability() -> None:
    from game_market_intel.api.bff_application_capabilities import _CAPABILITIES

    admitted = {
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
    }
    assert admitted <= _CAPABILITIES.keys()
    for profile, caps in _CAPABILITIES.items():
        assert ("news_product" in caps) == (profile in admitted)
    with pytest.raises(RuntimeError, match="capability profile"):
        application_capabilities("gml-security-v44-news-product")

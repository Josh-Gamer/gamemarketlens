"""Finish the initially selected language inside the paid generation owner."""

from __future__ import annotations

import asyncio
import threading
from functools import partial

from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_models import JointResult
from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    PreparedDirectReport,
)
from game_market_intel.api.bff_initial_strategy import execute_initial_strategy
from game_market_intel.api.bff_report_languages import LanguageSelection
from game_market_intel.api.bff_report_translation import _translation
from game_market_intel.api.bff_research_http_common import (
    _publish,
    completion_authorization,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.report_history_records import OwnedAutomaticReportSummary


async def publish_with_initial_language(
    runtime: BffDirectResearchRuntime,
    metadata: SessionMutationRequestMetadata,
    context: SafeAuthenticatedSessionContext,
    prepared: PreparedDirectReport,
    parent: OwnedAutomaticReportSummary | None = None,
    *,
    product: ProductStart | None = None,
) -> Response:
    # Generation has already exited its paid execution. Translation obtains its
    # own FIFO admission/reservation; it neither nests nor retains a model slot.
    published = await common.await_worker(
        partial(_publish, runtime, context, prepared, parent)
    )
    if published.status_code != 200:
        return published
    if product is not None and product.strategy_plan is not None:
        await common.await_worker(
            partial(
                execute_initial_strategy,
                runtime.history,
                product,
                prepared.result.run_metadata.report_id,
            )
        )
    if (
        not isinstance(prepared.result, JointResult)
        or prepared.result.json_export.descriptor.report_language is None
    ):
        if product is not None:
            if runtime.history.products is None:
                raise RuntimeError("Product completion is unavailable.")
            await common.await_worker(
                partial(
                    runtime.history.products.completion.finish, product.context, None
                )
            )
        return published
    selected = prepared.result.json_export.descriptor.report_language
    translation = runtime.history.translation
    selection = (
        LanguageSelection(language=selected)
        if translation is not None and translation.language_versions
        else None
    )
    cancelled = threading.Event()
    task = asyncio.create_task(
        common.await_worker(
            partial(
                _translation,
                runtime.history,
                metadata,
                prepared.result.run_metadata.report_id,
                "execute",
                None,
                cancelled,
                selection,
                "add" if selection else None,
                initial_context=context,
            )
        )
    )
    try:
        # The enclosing generation owner observes socket loss. Its paid marker
        # survives root settlement, so browser disconnect cannot cancel this step.
        translated = await asyncio.shield(task)
    except asyncio.CancelledError:
        cancelled.set()
        await common.await_owned(lambda: task, check_cancelled=False)
        raise
    finally:
        cancelled.set()
    if translated.status_code in (401, 403):
        return translated
    completed = await completion_authorization(runtime, metadata, context)
    if isinstance(completed, Response):
        return completed
    if product is not None:
        if runtime.history.products is None:
            raise RuntimeError("Product completion is unavailable.")
        await common.await_worker(
            partial(
                runtime.history.products.completion.finish, product.context, selected
            )
        )
    # A failed required stage leaves the original available; the SC21 completion
    # validator refuses success and the product owner records partial completion.
    # SC20 retains its existing saved-original response and language read status.
    return published

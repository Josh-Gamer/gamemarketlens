"""Read retained language material independently of news/strategy model success.

The surrounding repository authenticates the current report owner and captures
the immutable original/plan/collection in one transaction. This boundary proves
that graph after capture; it never starts work or renews historical authority.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self

from pydantic import model_validator

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.audience_presentation import (
    AudienceLanguageReading,
    ReaderChannel,
    present_audience_languages,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.sources.itad_projection import Closed


class AudienceReadSlot(Closed):
    state: Literal["saved", "not_saved"]
    material: AudienceLanguageReading | None

    @model_validator(mode="after")
    def saved_material(self) -> Self:
        if (self.state == "saved") != (self.material is not None):
            raise ValueError("Audience saved state differs from retained material.")
        return self


def present_owned_audience(
    payload: bytes | None,
    *,
    plan: AutomaticResearchPlan,
    attempt: ProductAttempt,
    canonical: bytes,
    channel: ReaderChannel,
    now: datetime,
    check: Callable[[], None],
) -> AudienceReadSlot | None:
    """Use frozen collection time only to prove past binding, not current access.

    Missing input is supplied only when SQL found no sealed collection. A sealed
    but corrupt/expired collection must fail capture rather than become missing.
    Access, retained-source expiry and display/export are checked at read time.
    """
    check()
    utc(now)
    if channel not in {"web", "pdf"}:
        raise ValueError("Audience read channel is unavailable.")
    if plan.policy.language_profile is None:
        if payload is not None:
            raise ValueError("Unselected audience source cannot be published.")
        check()
        return None
    if payload is None:
        check()
        return AudienceReadSlot(state="not_saved", material=None)
    # The envelope includes two bounded hex documents plus plan/binding journals.
    if type(payload) is not bytes or not 0 < len(payload) <= 5_242_880:
        raise ValueError("Audience capture exceeds its input boundary.")
    source = AutomaticNewsInput.capture(json.loads(payload))
    receipt, bundle = source.collection, source.bundle
    if (
        source.execution != plan
        or source.attempt != attempt
        or source.original_bytes != canonical
        or receipt is None
        or bundle is None
        or receipt.closed_at is None
        or receipt.updated_at != receipt.closed_at
        or receipt.closed_at > now
        or bundle.language_profiles is None
    ):
        raise ValueError("Audience source differs from its owned saved request.")
    source.require_collection(
        ProductExecutionContext(
            plan.owner_user_id, plan.attempt_id, plan.request_sha256
        ),
        plan.policy,
        now=receipt.closed_at,
    )
    # Reconstruction above proves an immutable historical act. It does not
    # extend storage rights or revive an expired execution/session at this time.
    if source.discovery is not None:
        source.discovery.require_retained(now)
    material = present_audience_languages(bundle, channel=channel, now=now, check=check)
    if material is None:
        raise ValueError("Selected audience source lacks its language record.")
    result = AudienceReadSlot(state="saved", material=material)
    check()
    return result

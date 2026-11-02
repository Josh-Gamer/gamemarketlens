"""Decode one owned database snapshot for the pre-report commercial phase.

No database query or provider call occurs here. The restricted register/dispatch
owner must recapture these exact records under live authority before accepting
the derived target. Missing input is not a zero-call commercial result.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_commands import (
    COMMAND_BYTES,
    STEAM_PROJECTION_BYTES,
    StoredProductCommand,
    canonical_json,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
    bind_gamalytic_target,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

_KEYS = {
    "execution",
    "execution_sha256",
    "attempt",
    "command",
    "command_sha256",
    "quote",
    "quote_sha256",
    "checkpoint",
    "checkpoint_sha256",
}


def _bytes(value: object, maximum: int) -> bytes:
    if type(value) is not str or not 0 < len(value) <= maximum * 2:
        raise ValueError("Commercial input bytes unavailable.")
    raw = bytes.fromhex(value)
    if raw.hex() != value:
        raise ValueError("Commercial input encoding differs.")
    return raw


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate checkpoint field.")
        result[key] = value
    return result


@dataclass(frozen=True, slots=True, repr=False)
class AutomaticGamalyticTargetInput:
    execution: AutomaticResearchPlan
    attempt: ProductAttempt
    quote: ProductJobQuote
    checkpoint: ProductJobCheckpoint
    stored: StoredProductCommand

    @classmethod
    def capture(cls, value: object) -> AutomaticGamalyticTargetInput:
        """Require complete canonical stored bytes and matching retained hashes."""
        try:
            if type(value) is not dict or set(value) != _KEYS:
                raise ValueError
            execution_bytes = _bytes(value["execution"], 65536)
            execution = AutomaticResearchPlan.model_validate_json(execution_bytes)
            quote_bytes = _bytes(value["quote"], 65536)
            quote = ProductJobQuote.model_validate_json(quote_bytes)
            checkpoint_bytes = _bytes(value["checkpoint"], 65536)
            checkpoint_document = json.loads(
                checkpoint_bytes, object_pairs_hook=_unique_object
            )
            checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
            if set(checkpoint_document) != set(type(checkpoint).model_fields):
                raise ValueError
            command_bytes = _bytes(
                value["command"], COMMAND_BYTES + STEAM_PROJECTION_BYTES + 1024
            )
            stored = StoredProductCommand.decode(command_bytes, value["command_sha256"])
            if (
                execution.sha256 != value["execution_sha256"]
                or hashlib.sha256(execution_bytes).hexdigest() != execution.sha256
                or quote.sha256 != value["quote_sha256"]
                or hashlib.sha256(quote_bytes).hexdigest() != quote.sha256
                # SQL owns checkpoint serialization; verify its retained hash,
                # not Python's whitespace, key ordering or UTC spelling.
                or hashlib.sha256(checkpoint_bytes).hexdigest()
                != value["checkpoint_sha256"]
                or type(value["attempt"]) is not dict
            ):
                raise ValueError
            attempt_bytes = canonical_json(value["attempt"])
            if len(attempt_bytes) > 65536:
                raise ValueError
            attempt = ProductAttempt.model_validate_json(attempt_bytes)
            if canonical_json(attempt.model_dump(mode="json")) != attempt_bytes:
                raise ValueError
            return cls(execution, attempt, quote, checkpoint, stored)
        except (ValueError, TypeError, UnicodeError, RecursionError):
            # Never include private command, supplemental text or server input.
            raise ValueError("Owned commercial input is unavailable.") from None

    def prepare(
        self,
        context: ProductExecutionContext,
        current_policy: UniformResearchPolicy,
        *,
        authorization: BusinessSessionAuthorization | None,
        now: datetime,
    ) -> AutomaticGamalyticTarget:
        return bind_gamalytic_target(
            self.execution,
            context,
            current_policy,
            self.attempt,
            self.quote,
            self.checkpoint,
            self.stored,
            authorization=authorization,
            now=now,
        )

"""Check prospective R5 requests locally before the first durable ballot step."""

from secrets import token_hex
from uuid import UUID, uuid5

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    Round,
    _request,
    _texts,
)

from .experiment_review import _checked_call


def check_remaining(
    panel: CitedPanel, ticket: UUID, policy: ResearchCostPolicy
) -> None:
    """No dispatch or reservation. Real nonces and gates remain per submission."""
    cell = panel.inherited
    if cell is None:
        raise ValueError("Missing authorized cell.")
    cell.check(panel.key, panel.cases[0])
    materials = panel._check(panel.key, panel.opened)
    stages: tuple[Round, ...] = ("first_visible", "raw")
    pos = 0
    for n, stage in enumerate(stages):
        for case, saved in zip(panel.cases, materials, strict=True):
            for index, language in enumerate(LOCALE):
                texts = _texts(saved, stage, language)
                start = 1 + (n * len(LOCALE) + index) * 3
                for offset, reviewer in enumerate(panel.reviewers):
                    pos += 1
                    if pos <= len(cell.references) or texts is None:
                        continue
                    # The codes are fixed-width. Include every possible arbitrator
                    # and the same mandatory metadata and byte checks as at send.
                    ordinal = start + offset
                    ask = _request(
                        case,
                        texts,
                        stage,
                        language,
                        reviewer,
                        ordinal,
                        token_hex(32),
                        cell.root,
                    )
                    _checked_call(
                        panel,
                        ask,
                        uuid5(ticket, f"blind-v1/{pos}"),
                        charges()[22 + ordinal],
                        policy,
                    )
    if pos != 36:
        raise ValueError("Changed panel scope.")

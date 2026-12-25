"""SC161. Synthetic, non-text second-lane use commitments."""

from datetime import timedelta

import pytest
import test_experiment_frozen_prefix as prior
from test_experiment_comparison_review import _uses as original_uses
from test_experiment_third_review import Review

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.services.experiment_continuation import Use
from tools.experiment_frozen_rights import _uses

pair = prior.pair
candidates = prior.candidates
case = prior.case
probe = prior.probe
review = prior.review
frozen = prior.frozen


def _grant(
    packet: Registration, pin: FrozenTransfer
) -> tuple[Registration, tuple[Use, ...]]:
    prefix, third = packet.comparison, packet.third
    link = packet.continuation
    assert prefix and third and link and link.lookup_retry
    first = (digest("first ledger row"), digest("second ledger row"))
    ledger = digest([prefix.prior_seal, prefix.head, list(first)])
    paid = prefix.model_copy(update={"ledger": ledger})
    retry = link.lookup_retry.model_copy(update={"comparison": paid})
    old = packet.model_copy(
        update={"continuation": link.model_copy(update={"lookup_retry": retry})}
    )
    items = original_uses(
        old.order.opens + timedelta(days=1),
        old.order.closes + timedelta(days=1, minutes=1),
        (*first, *prefix.checksums),
    )
    more = tuple(
        items[0].model_copy(
            update={
                "position": slot,
                "original": original,
                "permission": digest(["new use", slot]),
            }
        )
        for slot, original in enumerate((third.ledger, *pin.controls), 3)
    )
    return old, (*items, *more)


def test_independent_use_order_and_clocks(
    review: Review, frozen: FrozenTransfer
) -> None:
    old, uses = _grant(review[0], frozen)
    order = old.order.model_copy(
        update={
            "opens": old.order.opens + timedelta(days=1),
            "closes": old.order.closes + timedelta(days=1),
        }
    )
    preview = old.model_copy(update={"order": order})
    keys = _uses(frozen, old, preview, uses)
    prefix, third = old.comparison, old.third
    link = old.continuation
    assert prefix and third and link and link.lookup_retry
    retry = link.lookup_retry.model_copy(
        update={
            "comparison": prefix.model_copy(
                update={"authority": keys[0], "until": order.closes}
            ),
            "third": third.model_copy(update={"authority": keys[1]}),
        }
    )
    current = preview.model_copy(
        update={
            "continuation": link.model_copy(update={"lookup_retry": retry}),
            "frozen": frozen,
        }
    )
    assert _uses(frozen, old, current, uses) == keys
    with pytest.raises(PermissionError, match="prior settlement"):
        _uses(frozen, old, preview.model_copy(update={"frozen": frozen}), uses)
    with pytest.raises(PermissionError):
        _uses(frozen, old, current, uses[:-1])
    for index, row in enumerate(uses):
        for change in (
            {"original": digest("other ticket")},
            {"permission": uses[index - 1].permission},
            {"withdrawn": True},
            {"retention_end": order.closes - timedelta(seconds=1)},
            {"right_end": order.closes - timedelta(seconds=1)},
            {"valid_from": order.opens + timedelta(seconds=1)},
        ):
            broken = (*uses[:index], row.model_copy(update=change), *uses[index + 1 :])
            with pytest.raises(PermissionError):
                _uses(frozen, old, current, broken)
    for extra in ((*uses, uses[-1]), (*uses[:5], *reversed(uses[5:]))):
        with pytest.raises(PermissionError):
            _uses(frozen, old, current, extra)

"""Designated accounts bypass public products, while ordinary limits remain."""

from typing import Any
from uuid import UUID

import pytest

from game_market_intel.product_policy import (
    FEATURE_ACCESS,
    GENERATION_COUNT,
    PRODUCT_USAGE,
    QUALIFICATION_DEADLINE,
    SAVED_REPORT_CAPACITY,
    SUBSCRIPTION_TIER,
    AccountProductPolicy,
    PublicProductRule,
)

OWNER = UUID(int=2840)
RULES = (
    SAVED_REPORT_CAPACITY,
    GENERATION_COUNT,
    PRODUCT_USAGE,
    QUALIFICATION_DEADLINE,
    FEATURE_ACCESS,
    SUBSCRIPTION_TIER,
    PublicProductRule("future_public_rule.not_implemented_yet"),
)


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.key)
def test_current_and_future_public_restrictions_are_exempt_only_for_members(
    rule: PublicProductRule,
) -> None:
    member = AccountProductPolicy(OWNER, True)
    ordinary = AccountProductPolicy(UUID(int=2841), False)
    assert member.allows(rule, False)
    assert member.allows(rule, True)
    assert not ordinary.allows(rule, False)
    assert ordinary.allows(rule, True)
    for limit in (0, 1, 5, 10, None):
        assert member.limit(rule, limit) is None
        assert ordinary.limit(rule, limit) == limit


@pytest.mark.parametrize("value", [True, -1, 1.5, "5", object()])
def test_invalid_limits_cannot_be_hidden_by_the_exemption(value: Any) -> None:
    for member in (True, False):
        with pytest.raises(ValueError, match="Public product limit"):
            AccountProductPolicy(OWNER, member).limit(SAVED_REPORT_CAPACITY, value)


@pytest.mark.parametrize("value", [1, 0, None, "true"])
def test_invalid_ordinary_decisions_fail_even_for_members(value: Any) -> None:
    with pytest.raises(ValueError, match="Public product decision"):
        AccountProductPolicy(OWNER, True).allows(FEATURE_ACCESS, value)


@pytest.mark.parametrize("value", ["", "A", "not a rule", "a" * 81, None, 1])
def test_public_rule_keys_are_bounded(value: Any) -> None:
    with pytest.raises(ValueError, match="Public product rule"):
        PublicProductRule(value)


@pytest.mark.parametrize(
    "owner,member",
    [(UUID(int=0), True), (str(OWNER), True), (OWNER, 1), (OWNER, None)],
)
def test_untrusted_membership_values_cannot_construct_policy(
    owner: Any, member: Any
) -> None:
    with pytest.raises(ValueError, match="Account product policy"):
        AccountProductPolicy(owner, member)


def test_policy_repr_does_not_disclose_owner_or_membership() -> None:
    # Authentication and role isolation are tested against the real restricted
    # PostgreSQL functions, not a second boolean expression in this unit test.
    assert repr(AccountProductPolicy(OWNER, True)) == "AccountProductPolicy()"
    assert str(OWNER) not in str(AccountProductPolicy(OWNER, False))

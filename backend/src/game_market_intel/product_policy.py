"""Owner-specific public-product restrictions, independent of security/source gates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

PUBLIC_PRODUCT_POLICY_VERSION = "designated-test-accounts-v1"


@dataclass(frozen=True, slots=True)
class PublicProductRule:
    """Only public-product restrictions belong here; never operational guards."""

    key: str

    def __post_init__(self) -> None:
        if (
            type(self.key) is not str
            or re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", self.key) is None
        ):
            raise ValueError("Public product rule is invalid.")


SAVED_REPORT_CAPACITY = PublicProductRule("saved_report_capacity")
GENERATION_COUNT = PublicProductRule("generation_count")
PRODUCT_USAGE = PublicProductRule("product_usage")
QUALIFICATION_DEADLINE = PublicProductRule("qualification_deadline")
FEATURE_ACCESS = PublicProductRule("feature_access")
SUBSCRIPTION_TIER = PublicProductRule("subscription_tier")


@dataclass(frozen=True, slots=True, repr=False)
class AccountProductPolicy:
    """A trusted owner's policy snapshot; does not authenticate or authorize IO.

    Database membership, not client input, supplies the exemption. It has no
    expiry or rule allowlist: newly introduced public rules use the same decision.
    Authentication, isolation, source permissions and service limits are separate.
    """

    owner_user_id: UUID
    designated_test_account: bool
    enrolled_test_account: bool = False

    @property
    def may_have_exempt_reports(self) -> bool:
        return self.designated_test_account or self.enrolled_test_account

    def __post_init__(self) -> None:
        if (
            type(self.owner_user_id) is not UUID
            or self.owner_user_id.int == 0
            or type(self.designated_test_account) is not bool
            or type(self.enrolled_test_account) is not bool
        ):
            raise ValueError("Account product policy is unavailable.")

    def __repr__(self) -> str:
        return "AccountProductPolicy()"

    def allows(self, rule: PublicProductRule, ordinary_allowed: bool) -> bool:
        if type(rule) is not PublicProductRule or type(ordinary_allowed) is not bool:
            raise ValueError("Public product decision is invalid.")
        return self.designated_test_account or ordinary_allowed

    def limit(self, rule: PublicProductRule, ordinary_limit: int | None) -> int | None:
        if type(rule) is not PublicProductRule or (
            ordinary_limit is not None
            and (type(ordinary_limit) is not int or ordinary_limit < 0)
        ):
            raise ValueError("Public product limit is invalid.")
        return None if self.designated_test_account else ordinary_limit

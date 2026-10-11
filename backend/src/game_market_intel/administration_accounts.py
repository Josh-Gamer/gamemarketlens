"""Bounded account selection; directory labels never grant adjustment authority."""

from __future__ import annotations

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.daily_product_usage import require_utc

ACCOUNT_PAGE_SIZE = 20


def valid_search(value: str) -> bool:
    return (
        len(value.encode("utf-8")) <= 320
        and value == value.strip()
        and not any(ord(character) < 32 or ord(character) == 127 for character in value)
    )


class AdministrationAccountQuery(AdministrationRecord):
    search: str = Field(default="", repr=False)
    after_user_id: UUID | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def check_query(self) -> Self:
        if not valid_search(self.search) or (
            self.after_user_id is not None and not self.after_user_id.int
        ):
            raise ValueError("Account search is invalid.")
        return self


class AdministrationAccount(AdministrationRecord):
    user_id: UUID = Field(repr=False)
    verified_email: str | None = Field(repr=False)
    exempt: bool

    @model_validator(mode="after")
    def check_account(self) -> Self:
        if not self.user_id.int or (
            self.verified_email is not None
            and (
                not valid_search(self.verified_email)
                or self.verified_email.count("@") != 1
                or not all(self.verified_email.split("@"))
            )
        ):
            raise ValueError("Account projection is invalid.")
        return self


class AdministrationAccountPage(AdministrationRecord):
    observed_at: datetime
    search: str = Field(repr=False)
    after_user_id: UUID | None = Field(repr=False)
    items: tuple[AdministrationAccount, ...] = Field(max_length=ACCOUNT_PAGE_SIZE)
    next_user_id: UUID | None = Field(repr=False)
    policy_active: bool

    @model_validator(mode="after")
    def check_page(self) -> Self:
        require_utc(self.observed_at)
        AdministrationAccountQuery(search=self.search, after_user_id=self.after_user_id)
        ids = tuple(item.user_id for item in self.items)
        if (
            ids != tuple(sorted(set(ids)))
            or (
                self.after_user_id is not None
                and any(item <= self.after_user_id for item in ids)
            )
            or (
                self.next_user_id is not None
                and (len(ids) != ACCOUNT_PAGE_SIZE or self.next_user_id != ids[-1])
            )
        ):
            raise ValueError("Account page is invalid.")
        return self

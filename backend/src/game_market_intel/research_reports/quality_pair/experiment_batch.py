"""Cost and input gates for a new pair, separate from archived-control replay.

The caller must load the approval and availability independently. A quote cannot
issue a permit, settle an operation or authorize a dispatch.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.sources.steam_store_transport import STEAM_STORE_MAX_BYTES
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_MAX_RESPONSE_BYTES,
)

from ..competition_plan import CAPS
from ..cost_policy import LUNA_LONG_RATES, LUNA_MAX_INPUT
from ..joint_contract import REQUEST_CAPS
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .editions import LOCALE
from .experiment_freeze import Rules, pricing
from .experiment_fresh import Collection
from .experiment_protocol import MAXIMUM, SLOTS
from .graph import NODES

type Provider = Literal["igdb", "steam", "itad"]
_STREAMS = ("igdb", "steam_store", "steam_reviews", "itad")
_BLIND_OUTPUT = 32768


def source_limits() -> dict[Provider, tuple[int, ...]]:
    """Maximum response bytes in each authorized source request for one sample."""
    profile = (CAPS["token"], CAPS["validate"], CAPS["games"], CAPS["revoke"])
    # One identity lookup, one root, target discovery, up to five references.
    return {
        "igdb": profile * 8,
        "steam": (STEAM_STORE_MAX_BYTES,)
        + (STEAM_REVIEWS_MAX_RESPONSE_BYTES,) * REQUEST_CAPS["steam_reviews"],
        "itad": (65536, 262144, 131072, CAPS["history"]),
    }


def output_caps() -> tuple[int, ...]:
    """Caps in the same order as the per-operation price schedule."""
    return (
        tuple(n.output_cap for n in NODES[:7])
        + tuple(s.node.output_cap for s in SLOTS)
        + (_BLIND_OUTPUT,) * (2 * len(LOCALE) * 3)
    )


def charges() -> tuple[int, ...]:
    """Shared three, control four, independent candidate, then both review rounds."""
    upstream = tuple(n.reserve for n in NODES[:7])
    candidate = tuple(s.node.reserve for s in SLOTS)
    inputs, outputs = max(LUNA_LONG_RATES[:3]), LUNA_LONG_RATES[3]
    # Each language and round has two sealed primary ratings and one possible
    # disagreement. Other packets cannot consume an unused adjudication.
    review = (LUNA_MAX_INPUT * inputs + _BLIND_OUTPUT * outputs,) * (
        2 * len(LOCALE) * 3
    )
    return upstream + candidate + review


def quote_key() -> str:
    return digest(
        [
            "fresh-control-v1",
            pricing(),
            [n.role for n in NODES[:7]],
            list(LOCALE),
            charges(),
            source_limits(),
        ]
    )


class Availability(Frozen):
    """Net headroom, already net of every unsettled and assessed charge."""

    requests: int = Field(strict=True, ge=0)
    response_bytes: int = Field(strict=True, ge=0)
    no_overage: bool = Field(strict=True)
    unresolved: bool = Field(strict=True)


class Selection(Frozen):
    sample: UUID
    scope: Hash
    # Stable target identity is distinct from a query or a language-specific scope.
    igdb: int = Field(strict=True, gt=0, le=2147483647)
    steam: int = Field(strict=True, gt=0, le=4294967295)
    evidence_rights: Hash
    unseen: Hash


class Pending(Frozen):
    """The declaration precedes both provider identity resolution and results."""

    sample: UUID
    target: Hash
    steam: int = Field(strict=True, gt=0, le=4294967295)
    evidence_rights: Hash
    unseen: Hash


class _Envelope[T: Pending | Selection](Frozen):
    owner: UUID
    rules: Rules
    approval: Hash
    quote: Hash
    selections: tuple[T, ...] = Field(min_length=1, max_length=64)
    opens: datetime
    closes: datetime
    research_nano: int = Field(strict=True, gt=0)
    review_nano: int = Field(strict=True, gt=0)
    total_nano: int = Field(strict=True, gt=0)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def validate_caps(self) -> Self:
        """Recheck all nested pins, including copies made outside validation."""
        return type(self).model_validate_json(self.model_dump_json())

    @model_validator(mode="after")
    def _validate_caps(self) -> Self:
        require_utc(self.opens)
        require_utc(self.closes)
        n = len(self.selections)
        ids = {self.owner, self.rules.study, *(s.sample for s in self.selections)}
        slots = charges()
        research = sum(slots[:7]) + MAXIMUM
        review = sum(slots[7 + len(SLOTS) :])
        if (
            not all(i.int for i in ids)
            or len(ids) != n + 2
            or self.quote != quote_key()
            or len({s.steam for s in self.selections}) != n
            or self.research_nano != n * research
            or self.review_nano != n * review
            or self.total_nano != self.research_nano + self.review_nano
            or not timedelta(0)
            < self.closes - self.opens
            <= timedelta(seconds=(n + 1) * self.rules.max_seconds)
        ):
            raise ValueError(
                "Repeated sample, different quote or insufficient coverage."
            )
        return self

    def preflight(
        self,
        *,
        expected: str,
        owner: UUID,
        at: datetime,
        sources: dict[Provider, Availability],
        account_nano: int,
        site_nano: int,
        day_nano: int,
    ) -> None:
        """Each balance must cover the same exposure. Never sum the three balances."""
        require_utc(at)
        self.validate_caps()
        if (
            self.key != expected
            or self.owner != owner
            or not self.opens <= at < self.closes
            or set(sources) != set(source_limits())
            or any(
                type(x) is not int or x < self.total_nano
                for x in (account_nano, site_nano, day_nano)
            )
        ):
            raise ValueError("Insufficient independent batch coverage.")
        for name, amounts in source_limits().items():
            status = sources[name]
            n = len(self.selections)
            if (
                type(status.requests) is not int
                or type(status.response_bytes) is not int
                or status.no_overage is not True
                or status.unresolved is not False
                or status.requests < n * len(amounts)
                or status.response_bytes < n * sum(amounts)
            ):
                raise ValueError("Unconfirmed source capacity.")


class Order(_Envelope[Pending]):
    """Independent whole-study pins before the first source call."""

    version: Literal["serial-control-v1"]

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len({s.target for s in self.selections}) != len(self.selections):
            raise ValueError("Repeated declaration.")
        return self

    def require_prefix(
        self,
        resolved: tuple[Selection, ...],
        *,
        expected: str,
        owner: UUID,
        at: datetime,
    ) -> None:
        """Require the exact ordered prefix read independently from custody."""
        require_utc(at)
        self.validate_caps()
        n = len(resolved)
        if (
            self.key != expected
            or self.owner != owner
            or not self.opens <= at < self.closes
            or n > len(self.selections)
            or len({s.igdb for s in resolved}) != n
            or len({s.scope for s in resolved}) != n
        ):
            raise ValueError("Unrelated or expired sample order.")
        for p, s in zip(self.selections[:n], resolved, strict=True):
            if (p.sample, p.steam, p.unseen, p.evidence_rights) != (
                s.sample,
                s.steam,
                s.unseen,
                s.evidence_rights,
            ):
                raise ValueError("Changed selection or use.")

    def complete(
        self,
        resolved: tuple[Selection, ...],
        *,
        expected: str,
        owner: UUID,
        at: datetime,
    ) -> Batch:
        self.require_prefix(resolved, expected=expected, owner=owner, at=at)
        if len(resolved) != len(self.selections):
            raise ValueError("Not all targets resolved.")
        return Batch(
            version="new-control-v1",
            owner=self.owner,
            approval=self.approval,
            rules=self.rules,
            quote=self.quote,
            selections=resolved,
            opens=self.opens,
            closes=self.closes,
            research_nano=self.research_nano,
            review_nano=self.review_nano,
            total_nano=self.total_nano,
        )


class Batch(_Envelope[Selection]):
    """A bound set with confirmed provider identifiers."""

    version: Literal["new-control-v1"]

    @model_validator(mode="after")
    def distinct(self) -> Self:
        n = len(self.selections)
        if (
            len({s.igdb for s in self.selections}) != n
            or len({s.scope for s in self.selections}) != n
        ):
            raise ValueError("Repeated selection.")
        return self

    def verify_collection(
        self,
        data: Collection,
        *,
        expected: str,
        collection_key: str,
        at: datetime,
        synthetic: bool = False,
    ) -> None:
        """Verify the actual collection before the first shared model request."""
        require_utc(at)
        self.validate_caps()
        scope = data.descriptor.scope
        ids = {b.stream: b.provider_id for b in scope.bindings}
        sample = next((s for s in self.selections if s.sample == data.sample), None)
        if (
            self.key != expected
            or scope.edition_base is not None
            or data.owner != self.owner
            or data.study != self.rules.study
            or not self.opens <= data.generated <= at < self.closes
            or not sample
            or sample.scope != scope.sha256
            or tuple(scope.requested_streams) != _STREAMS
            or tuple(r.source.stream for r in data.sources) != _STREAMS
            or scope.research_object.canonical_source != "IGDB"
            or scope.research_object.canonical_source_id != str(sample.igdb)
            or ids.get("igdb") != str(sample.igdb)
            or ids.get("steam_store") != str(sample.steam)
            or ids.get("steam_reviews") != str(sample.steam)
            or any(r.source.retrieved_at < self.opens for r in data.sources)
            or any(
                o.authorized_dispatch_count
                != (REQUEST_CAPS[o.stream] if o.stream in _STREAMS else 0)
                or o.observed_response_count != o.authorized_dispatch_count
                or o.attempt_count != o.authorized_dispatch_count
                or o.requested != (o.stream in _STREAMS)
                for o in data.outcomes
            )
        ):
            raise ValueError("Unapproved fresh target or unresolved collection.")
        data.resolve(expected=collection_key, deadline=self.closes, synthetic=synthetic)

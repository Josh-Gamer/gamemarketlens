"""Versioned, data-only intake before the first shared report.

A name and store ID identify the approved lookup. They cannot independently
identify a main game or license a collection. Require the server's exact
identity selection, current manifest and independently reviewed use records.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.identity.igdb import candidate_selection_id
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityResolveData,
    NameIdentityRequest,
)
from game_market_intel.sources.itad_projection import ItadBinding, ItadSnapshot

from ..joint_contract import JointIdentityManifest
from ..model_recovery import canonical_sha256 as digest
from ..strategy_contract import Hash
from .claim_graph import Frozen
from .experiment_batch import Batch, Order, Selection, charges
from .experiment_fresh import Collection
from .experiment_release import ReleaseNotice, release_receipt
from .experiment_sources import Trace, schedule


class Target(Frozen):
    version: Literal["paired-target-v1"]
    sample: UUID
    title: str = Field(min_length=1, max_length=200, repr=False)
    steam: int = Field(strict=True, gt=0, le=4294967295)
    # Omitting the new receipt preserves every existing target and order pin.
    notice: ReleaseNotice | None = Field(
        default=None, exclude_if=lambda value: value is None, repr=False
    )

    def check_notice(
        self,
        owner: UUID,
        study: UUID,
        approval: Hash,
        opens: datetime,
        closes: datetime,
    ) -> None:
        if self.notice is not None:
            subject = ReleaseNotice.binding(
                owner, study, approval, self.sample, self.title, self.steam
            )
            self.notice.require(subject, approval, opens, closes)

    @classmethod
    def parse(cls, wire: bytes) -> Self:
        if not 0 < len(wire) <= 2048:
            raise ValueError("Invalid target size.")
        target = cls.model_validate_json(wire)
        if (
            not target.sample.int
            or wire != target.model_dump_json().encode()
            or target.request().game_name != target.title
        ):
            raise ValueError("Noncanonical target.")
        return target

    def request(self) -> NameIdentityRequest:
        return NameIdentityRequest(
            mode="name",
            game_name=self.title,
            platform="Windows",
            region="US",
            language="en",
        )

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))


class Lookup(Frozen):
    """Immutable decision read from custody. No choice of URL, code or pricing."""

    order: Hash
    owner: UUID
    study: UUID
    target: Hash
    approval: Hash
    unseen: Hash
    evidence_rights: Hash
    opens: datetime
    closes: datetime

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    @classmethod
    def start(
        cls,
        order: Order,
        target: Target,
        prior: tuple[Selection, ...],
        *,
        expected: str,
        owner: UUID,
        at: datetime,
    ) -> Self:
        """The authoritative store supplies prior closed research, never caller IDs."""
        order.require_prefix(prior, expected=expected, owner=owner, at=at)
        index = len(prior)
        if index >= len(order.selections):
            raise ValueError("No further samples.")
        p = order.selections[index]
        limit = timedelta(seconds=order.rules.max_seconds)
        end = min(at + limit, order.closes, order.opens + len(order.selections) * limit)
        if (p.sample, p.target, p.steam) != (
            target.sample,
            target.key,
            target.steam,
        ) or end <= at:
            raise ValueError("Different declaration or expired research.")
        result = cls(
            order=expected,
            owner=owner,
            study=order.rules.study,
            target=p.target,
            approval=order.approval,
            unseen=p.unseen,
            evidence_rights=p.evidence_rights,
            opens=at,
            closes=end,
        )
        result.check(target, expected=result.key, owner=owner, at=at)
        return result

    def bind(
        self,
        order: Order,
        target: Target,
        prior: tuple[Selection, ...],
        chosen: Selection,
        *,
        expected: str,
        owner: UUID,
        at: datetime,
    ) -> Batch:
        """Bind this research window. The study retains the total exposure."""
        if self != self.start(
            order, target, prior, expected=self.order, owner=owner, at=self.opens
        ):
            raise ValueError("Different research window.")
        self.check(target, expected=expected, owner=owner, at=at)
        order.require_prefix((*prior, chosen), expected=self.order, owner=owner, at=at)
        n = len(order.selections)
        return Batch(
            version="new-control-v1",
            owner=owner,
            approval=self.approval,
            rules=order.rules,
            quote=order.quote,
            selections=(chosen,),
            opens=self.opens,
            closes=self.closes,
            research_nano=order.research_nano // n,
            review_nano=order.review_nano // n,
            total_nano=sum(charges()),
        )

    def check(
        self, target: Target, *, expected: str, owner: UUID, at: datetime
    ) -> None:
        for stamp in (at, self.opens, self.closes):
            require_utc(stamp)
        if Target.parse(target.model_dump_json().encode()) != target:
            raise ValueError("Changed target.")
        target.check_notice(owner, self.study, self.approval, self.opens, self.closes)
        if (
            self.key != expected
            or self.owner != owner
            or self.target != target.key
            or len({self.owner, self.study, target.sample}) != 3
            or not self.owner.int
            or not self.study.int
            or self.closes - self.opens > timedelta(hours=3)
            or not self.opens <= at < self.closes
        ):
            raise ValueError("Inactive or unrelated lookup.")


class SelectionProof(Frozen):
    """Separate reviewed confirmation, never populated by an identity result."""

    lookup: Hash
    observation: Hash
    issued: Hash
    candidate: Hash
    main_game_basis: Hash
    # Present only when the approved independent record was needed.
    release_receipt: Hash | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    at: datetime
    revoked: bool = Field(strict=True)
    prior_use: bool = Field(strict=True)

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    def confirm(
        self,
        lookup: Lookup,
        target: Target,
        trace: Trace,
        found: IdentityResolveData,
        *,
        expected: str,
        approved_lookup: str,
        owner: UUID,
        at: datetime,
        _archived: bool = False,
    ) -> IdentityCandidate:
        lookup.check(target, expected=approved_lookup, owner=owner, at=at)
        require_utc(self.at)
        if (
            self.key != expected
            or self.lookup != approved_lookup
            or self.revoked
            or self.prior_use
            or trace.owner != owner
            or trace.sample != target.sample
            or trace.study != lookup.study
            or trace.approval != lookup.approval
            or not lookup.opens <= self.at <= at
            or found.request_mode != "name"
            or self.observation != digest(found.model_dump(mode="json"))
        ):
            raise ValueError("Unconfirmed identity or sample use.")
        trace.compare(
            schedule(0)[:4],
            expected=self.issued,
            bindings=(lookup.key,) * 4,
            seen=set(),
            start=lookup.opens,
            end=self.at,
        )
        candidates = [
            c
            for c in found.candidates
            if any(
                x.source.casefold() == "steam" and x.uid == str(target.steam)
                for x in c.external_ids
            )
        ]
        if len(candidates) != 1:
            raise ValueError("Missing or ambiguous store identity.")
        item = candidates[0]
        context = item.version_or_parent_context
        if (
            self.candidate != digest(item.model_dump(mode="json"))
            or item.candidate_id
            != candidate_selection_id(target.request(), item.source_game_id)
            or item.source_game_id != item.identity_provenance.source_game_id
            or not item.identity_provenance.entity_url
        ):
            raise ValueError("Different game identity or provenance.")
        if item.canonical_title.casefold() != target.title.casefold():
            raise ValueError("Different game title.")
        if "PC (Microsoft Windows)" not in item.platforms:
            raise ValueError("Different game platform.")
        if item.entity_class not in ("main/base game", "unknown"):
            raise ValueError("Different game class.")
        if context.version_title or context.parent_game or context.version_parent:
            raise ValueError("Different game edition.")
        required = release_receipt(item, target.notice, archived=_archived)
        if self.release_receipt != required:
            raise ValueError("Unconfirmed game release.")
        stores = {i.uid for i in item.external_ids if i.source.casefold() == "steam"}
        if stores != {str(target.steam)}:
            raise ValueError("Conflicting store identity.")
        if sum(c.source_game_id == item.source_game_id for c in found.candidates) != 1:
            raise ValueError("Repeated source identity.")
        return item

    def resolve(
        self,
        lookup: Lookup,
        target: Target,
        trace: Trace,
        found: IdentityResolveData,
        manifest: JointIdentityManifest,
        prices: ItadSnapshot,
        *,
        expected: str,
        approved_lookup: str,
        approved_manifest: str,
        acquired: str,
        owner: UUID,
        at: datetime,
        _archived: bool = False,
    ) -> Selection:
        """Bind one lookup/info/prices acquisition before the remaining streams."""
        calls = schedule(0)
        identity = trace.model_copy(
            update={"receipts": tuple(r for r in trace.receipts if r.call in calls[:4])}
        )
        item = self.confirm(
            lookup,
            target,
            identity,
            found,
            expected=expected,
            approved_lookup=approved_lookup,
            owner=owner,
            at=at,
            _archived=_archived,
        )
        manifest.require_current(at)
        trace.compare(
            calls[:4] + calls[13:16],
            expected=acquired,
            bindings=(lookup.key,) * 4 + (self.key,) * 3,
            seen=set(),
            start=lookup.opens,
            end=manifest.verified_at,
        )
        scope = manifest.scope
        bindings = {b.stream: b for b in scope.bindings}
        game = scope.research_object
        match = prices.binding
        if (
            approved_manifest != digest(manifest.model_dump(mode="json"))
            or not manifest.manifest_id.int
            or not self.at <= prices.retrieved_at <= manifest.verified_at
            or any(
                r.issued < self.at or r.issued > prices.retrieved_at
                for r in trace.receipts
                if r.call.provider == "itad"
            )
            or not isinstance(match, ItadBinding)
            or match.steam_app_id != target.steam
            or match.igdb_id != item.source_game_id
            or match.selection_revision != game.revision
            or any(o.price.currency != scope.currency for o in prices.offers)
            or prices.title.casefold() != item.canonical_title.casefold()
            or item.canonical_title != game.title
            or item.identity_provenance.entity_url != str(game.canonical_url)
            or game.canonical_source != "IGDB"
            or game.canonical_source_id != str(item.source_game_id)
            or scope.edition_base is not None
            or scope.steam_edition is not None
            or scope.requested_streams
            != ("igdb", "steam_store", "steam_reviews", "itad")
            or any(
                b.game_type != "base_game"
                or b.edition != "base_game"
                or b.platform != "Windows"
                or b.region != "US"
                for b in scope.bindings
                if b.stream in scope.requested_streams
            )
            or not set(scope.requested_streams) <= bindings.keys()
            or bindings["igdb"].provider_id != str(item.source_game_id)
            or bindings["itad"].provider_id != match.itad_id
            or scope.locale != "en"
            or scope.purchase_selection is not None
            or bindings["steam_store"].provider_id != str(target.steam)
            or bindings["steam_reviews"].provider_id != str(target.steam)
        ):
            raise ValueError("Different game, edition or cross-source identity.")
        return Selection(
            sample=target.sample,
            scope=scope.sha256,
            igdb=item.source_game_id,
            steam=target.steam,
            evidence_rights=lookup.evidence_rights,
            unseen=lookup.unseen,
        )


class Intake(Frozen):
    """Custodian's approved record of the first seven source observations.

    The issued pins must be independently retrieved. A submitted declaration
    never supplies an admission. The price projection stays in the collection.
    """

    target: Target = Field(repr=False)
    lookup: Lookup
    decision: SelectionProof
    found: IdentityResolveData = Field(repr=False)
    manifest: JointIdentityManifest = Field(repr=False)
    approved_lookup: Hash
    approved_decision: Hash
    approved_manifest: Hash
    acquired: Hash
    price_projection: Hash

    @property
    def key(self) -> str:
        return digest(self.model_dump(mode="json"))

    @property
    def historical_release(self) -> bool:
        """Existing sealed signatures may be read but cannot authorize new work."""
        return not any(
            item.release_context.assessment is not None
            and digest(item.model_dump(mode="json")) == self.decision.candidate
            for item in self.found.candidates
        )

    def select(
        self,
        trace: Trace,
        prices: ItadSnapshot,
        *,
        expected: str,
        owner: UUID,
        at: datetime,
        _archived: bool = False,
    ) -> Selection:
        if self.key != expected or self.price_projection != digest(
            prices.model_dump(mode="json")
        ):
            raise ValueError("Unrelated price or acquisition record.")
        return self.decision.resolve(
            self.lookup,
            self.target,
            trace,
            self.found,
            self.manifest,
            prices,
            expected=self.approved_decision,
            approved_lookup=self.approved_lookup,
            approved_manifest=self.approved_manifest,
            acquired=self.acquired,
            owner=owner,
            at=at,
            _archived=_archived,
        )

    def check(
        self,
        batch: Batch,
        data: Collection,
        trace: Trace,
        *,
        expected: str,
        at: datetime,
    ) -> None:
        trace.verify_target(batch, data)
        batch.validate_caps()
        prices = [s.prices for s in data.sources if s.source.stream == "itad"]
        if (
            self.manifest.scope != data.descriptor.scope
            or not batch.opens <= self.lookup.opens < self.lookup.closes <= batch.closes
            or not self.manifest.verified_at
            <= data.generated
            <= at
            < self.lookup.closes
            or len(prices) != 1
            or prices[0] is None
        ):
            raise ValueError("Unrelated price or acquisition record.")
        calls = schedule(0)[:16]
        subset = trace.model_copy(
            update={
                "receipts": tuple(
                    r for r in trace.receipts if r.call in calls[:4] + calls[13:16]
                )
            }
        )
        # Verify the historical mark without turning it into a new admission.
        selected = self.select(
            subset,
            prices[0],
            expected=expected,
            owner=batch.owner,
            at=at,
            _archived=True,
        )
        if selected not in batch.selections or any(
            r.issued < self.manifest.verified_at
            for r in trace.receipts
            if r.call in calls[4:13]
        ):
            raise ValueError("Unapproved selection or premature acquisition.")
        trace.compare(
            calls,
            expected=data.evidence,
            bindings=(self.approved_lookup,) * 4
            + (selected.scope,) * 9
            + (self.approved_decision,) * 3,
            seen=set(),
            start=self.lookup.opens,
            end=data.generated,
        )

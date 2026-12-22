"""Synthetic standing rights and the two original journal positions for renewal."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid5

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.core import Answer
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import Order
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_fresh import Collection
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    RetainedDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services.experiment_carry import Suffix
from game_market_intel.services.experiment_continuation import (
    Current,
    References,
    Use,
    strategy_uses,
)
from game_market_intel.services.experiment_handover import ROOT
from game_market_intel.services.experiment_incident import Readback
from game_market_intel.services.experiment_paid import CompletedPrefix
from game_market_intel.services.experiment_permissions import License, Terms
from game_market_intel.services.experiment_prefix_decision import terms
from game_market_intel.services.experiment_reference_rights import Citation

if TYPE_CHECKING:
    from test_experiment_custody import Consent
    from test_experiment_progress import POLICY, Storage, registration
else:
    from tests.unit.test_experiment_custody import Consent
    from tests.unit.test_experiment_progress import POLICY, Storage, registration


class LicensedHistory:
    """Pin licenses before signing. Only the standing terms span all tickets."""

    active: Terms
    root: Storage

    def __init__(self, data: Collection, paid: tuple[Answer, Answer]) -> None:
        self.data = data
        self.paid = paid
        self.licenses: dict[str, License] = {}

    def __call__(
        self, order: Order, previous: Registration | None = None, *, margin: int = 1
    ) -> Registration:
        packet = registration(order, previous)
        auth = Consent()
        auth.trial = packet.trial
        auth(packet.targets[0], packet.order)
        if previous is None:
            self.active = auth.data
        license = auth.rights.model_copy(
            update=dict(
                source_terms=self.active.key,
                valid_until=order.closes + timedelta(seconds=margin),
            )
        )
        self.licenses[license.key] = license
        choice = packet.order.selections[0].model_copy(
            update={"evidence_rights": license.key}
        )
        bound = packet.order.model_copy(update={"selections": (choice,)})
        packet = packet.model_copy(
            update=dict(
                order=bound, scope=bound.key, budget=Budget.quoted(bound, daily=None)
            )
        )
        if previous is None:
            self.root = Storage(bound, 1, digest("original ticket"))
            data = self.data
            self.root.append("collection", 0, data.model_dump_json().encode(), data.key)
            for answer in self.paid:
                action = prog.replay(
                    self.root.recover(),
                    data.sample,
                    data.root(expected=data.key, deadline=bound.closes),
                    POLICY,
                    1,
                    2,
                    [],
                )
                assert isinstance(action, prog.Action)
                self.root.record(action, answer.response_id, answer.value)
        else:
            link = packet.continuation
            assert link and self.root.order == previous.order
            first, second = self.root.rows
            link = link.model_copy(
                update=dict(
                    origin=self.root.ticket.ticket,
                    operations=(first.operation, second.operation),
                )
            )
            packet = packet.model_copy(update={"continuation": link})
        packet.pack()
        return packet

    def review(
        self,
        original: Registration,
        new: Registration,
        retained: RetainedDraft,
        common: str,
    ) -> tuple[Citation, Current]:
        """Supply synthetic archive metadata, outside live incident admission."""
        root, data = self.root, self.data
        link = new.continuation
        assert link and link.draft and link.draft.operation == retained.record.operation
        archived = self.licenses[original.order.selections[0].evidence_rights]
        order = new.order
        prior = Readback(
            now=order.opens,
            until=order.opens + timedelta(seconds=10),
            incident=digest("synthetic closure"),
            approved="0" * 64,
            registration=original,
            trace=Trace(
                version="paired-source-receipts-v1",
                owner=data.owner,
                study=data.study,
                sample=data.sample,
                approval=original.order.approval,
                receipts=(),
            ),
            records=tuple(root.rows),
            custody=tuple(r.binding() for r in root.rows),
            policy=POLICY,
            ordinary={r.operation: 0 for r in root.rows},
            day=None,
            third=retained.record,
        )
        prefix = CompletedPrefix(
            generated=data.generated,
            incident=prior.incident,
            ticket=root.ticket.ticket,
            operations=link.operations,
            collection=data.key,
            journal=root.recover().head,
            output=digest([r.response for r in root.rows]),
            contacts=digest([r.request for r in root.rows]),
            postings=digest([r.model_dump(mode="json") for r in root.rows]),
            rights=archived.key,
            evaluation=original.scope,
            fresh_until=original.order.closes,
        )
        projections = tuple(digest([data.key, slot]) for slot in sorted(ROOT))
        rows: list[tuple[str, int, str]] = [
            ("projection", slot, pin)
            for slot, pin in zip(sorted(ROOT), projections, strict=True)
        ]
        rows.extend(("settled", r.slot, r.binding()) for r in root.rows)
        rows.extend(strategy_uses(link))
        rows.append(("settled", 3, retained.record.binding()))
        decisions = References(
            version="completed-prefix-v1",
            carry=digest("new books"),
            ticket=link.ticket,
            prefix=prefix.key,
            protocol=order.rules.review_protocol,
            common=common,
            directory=digest("screened comparisons"),
            cutoff=prefix.generated,
            opens=order.opens,
            closes=order.closes,
            uses=tuple(
                Use.model_validate(
                    dict(
                        kind=kind,
                        position=position,
                        original=pin,
                        permission=digest(["separate use", pin, str(link.ticket)]),
                        purposes=archived.purposes,
                        valid_from=order.opens,
                        right_end=order.closes + timedelta(seconds=4),
                        retention_end=order.closes + timedelta(seconds=3),
                        withdrawn=False,
                    )
                )
                for kind, position, pin in rows
            ),
        )
        citation = Citation(
            data.owner,
            original.trial,
            archived,
            self.active,
            self.active,
            digest("new holder decision"),
            decisions,
        )
        link = link.model_copy(update={"terms": terms(citation)})
        packet = new.model_copy(update={"continuation": link})
        current = Current(
            prior=prior,
            suffix=Suffix(packet, (), (), {}, None),
            prefix=prefix,
            projections=projections,
            approved="0" * 64,
            protocol=decisions.protocol,
            common=common,
            directory=decisions.directory,
            cutoff=prefix.generated,
            ticket=link.ticket,
            deadline=order.closes,
            operation=uuid5(link.ticket, "control-v1/4"),
            sample=new.targets[0].sample,
            slot=4,
            used=0,
            ordinary=0,
        )
        approved = citation.intersect(current, synthetic=True)
        assert approved.closes == order.closes
        return citation, replace(current, approved=approved.key)

"""Project an independently verified control without replaying paid operations.

The caller verifies the old inventory, signature, input freeze and ledger against
the registration and the equivalent current-use authorization. Neither the old
grant nor the unsuccessful candidate observation is an input to this module.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from ..model_recovery import canonical_sha256 as digest
from .experiment_admission import Registration
from .experiment_delivery import Matched
from .experiment_frozen_prefix import FrozenTransfer
from .experiment_input import Prepared
from .experiment_journal import Journal
from .experiment_protocol import Spec
from .experiment_stream import Inputs

if TYPE_CHECKING:
    from .experiment_preparation import Rubric


def _transfer(registration: Registration, journal: Journal) -> FrozenTransfer:
    pin = registration.frozen
    ticket = journal.ticket
    marks = journal.checkpoints
    if (
        pin is None
        or ticket.lane != 2
        or len(registration.targets) != 2
        or len(marks) not in (3, 4, 5)
        or not pin.withdrawn <= registration.order.opens <= ticket.opens
        or pin.identities
        & {
            ticket.ticket,
            registration.order.rules.study,
            registration.targets[1].sample,
        }
        or len(journal.references) != 3
        or journal.references != ticket.references(registration)
        or journal.carried
        or journal.recovery_key is not None
        or journal.recheck_key is not None
        or journal.review_protocol != pin.protocol
        or journal.frozen_controls != (pin.operations if len(marks) >= 4 else ())
        or len(marks) == 3
        and (journal.steps or journal.head != marks[2].head or ticket.stopped)
    ):
        raise ValueError("Different frozen comparison or execution prefix.")
    return pin


def _project(inputs: Inputs, study: UUID, sample: UUID) -> Inputs:
    """Replace only the execution coordinates and their derived lineage."""
    spec = Spec.model_validate(
        inputs.spec.model_dump() | {"study": study, "sample": sample}
    )
    if inputs.strategy is None:
        raise ValueError("Missing frozen comparison strategy.")
    strategy = digest(inputs.strategy.model_dump(mode="json"))
    lineage = digest([spec.root, "control-v1", spec.workflow, strategy])
    return inputs.model_copy(update={"spec": spec, "lineage": lineage}, deep=True)


def original_inputs(registration: Registration, journal: Journal) -> Inputs:
    """Recover the original bytes from the current checkpoint, without old reads."""
    pin = _transfer(registration, journal)
    marks = journal.checkpoints
    if len(marks) < 4:
        raise ValueError("Missing projected input checkpoint.")
    entry = marks[3]
    entry.check()
    current = Inputs.model_validate_json(entry.content)
    if (
        entry.kind != "inputs"
        or entry.position != 7
        or entry.ticket != journal.ticket.ticket
        or entry.prior != marks[2].head
        or current.spec.study != registration.order.rules.study
        or current.spec.sample != registration.targets[1].sample
    ):
        raise ValueError("Different projected comparison.")
    old = _project(current, pin.study, pin.sample)
    restored = Inputs.restore(old.model_dump_json().encode(), pin.checksum, old.spec)
    projected = _project(restored, current.spec.study, current.spec.sample)
    if projected.model_dump_json().encode() != entry.content:
        raise ValueError("Changed projection or lineage.")
    return restored


def _verify_controls(original: Inputs, pin: FrozenTransfer) -> None:
    """Check all three edition roots against the seven original receipt digests."""
    spec = original.spec
    receipts = [*spec.upstream, *pin.controls]
    root = digest(["control-v1", spec.original_sha256, spec.evidence_sha256, receipts])
    for reading in original.baseline:
        expected = digest(
            [
                root,
                spec.original_sha256,
                reading.arm,
                reading.language,
                [s.model_dump(mode="json") for s in reading.sections],
                [e.model_dump(mode="json") for e in reading.evidence],
            ]
        )
        if reading.edition_sha256 != expected:
            raise ValueError("Different historical control receipts.")


def match_frozen(
    registration: Registration,
    journal: Journal,
    rubric: Rubric,
    original: Inputs,
    *,
    prepared: Prepared | None = None,
) -> Matched:
    """Use the same exact frozen comparison for live execution and closed replay."""
    pin = _transfer(registration, journal)
    order = registration.order
    entry = journal.checkpoints[2]
    entry.check()
    prior = rubric.prior
    excluded = rubric.excluded_inventory
    if (
        original.spec.study != pin.study
        or original.spec.sample != pin.sample
        or entry.ticket != journal.ticket.ticket
        or entry.kind != "inventory"
        or entry.position != 3
        or entry.prior != journal.checkpoints[1].head
        or entry.evidence != rubric.key
        or entry.content != rubric.pack()
        or prior.batch != order.key
        or prior.deadline != order.closes
        or not journal.inventory_start(registration) <= prior.at <= entry.recorded
        or excluded is None
        or rubric.inherited != digest(original.spec.upstream)
    ):
        raise ValueError("Different frozen inventory or historical input.")
    old = Inputs.restore(
        original.model_dump_json().encode(), pin.checksum, original.spec
    )
    _verify_controls(old, pin)
    third = registration.third
    strategy = old.strategy
    if (
        prior.collection != pin.collection
        or prior.strategy != pin.strategy
        or third is None
        or strategy is None
        or strategy.now != third.checked
        or strategy.bundle.collected_at != strategy.now
        or len(strategy.bundle.histories) != 1
    ):
        raise ValueError("Different historical strategy or approval.")
    price = strategy.bundle.histories[0].snapshot
    if (
        price.use.expires_at != pin.history_expiry
        or not price.retrieved_at <= strategy.now < pin.completed < pin.history_expiry
        or not (price.use.model_metrics and price.use.display and price.use.export)
    ):
        raise ValueError("Different historical price authority.")
    price.use.authorize(price.request, strategy.now)
    strategy.bundle.require_retained(order.closes)
    if prepared is None:
        if journal.ticket.stopped is None or len(journal.checkpoints) != 5:
            raise ValueError("Missing reconstructed common input.")
    elif (
        prepared.pins != old.spec.upstream
        or prepared.canonical != old.canonical
        or digest(prepared.packet) != digest(old.packet)
        or digest(prepared.excluded) != excluded
        or strategy.bundle != prepared.bundle
        or strategy.now != prepared.now
    ):
        raise ValueError("Changed common input or evidence.")
    inputs = _project(old, order.rules.study, registration.targets[1].sample)
    return rubric.pair(
        order.owner,
        excluded,
        (),
        inputs,
        order.rules,
        entry.recorded,
        verified_controls=pin.controls,
    )

"""Body-free, independent proof of an interrupted acquisition.

Use only a fresh read-only snapshot. The authority must pin the exact prior
decision and ledger separately. Reading the history cannot grant a transfer.
"""

import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    LookupRetry,
)
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql import (
    evaluation_draft,
    evaluation_prefix,
    evaluation_transfer,
    inventory_transfer_upgrade,
    key_order_upgrade,
    recheck_transfer_upgrade,
    recheck_upgrade,
    resume_upgrade,
    review_transfer_upgrade,
    revisit_upgrade,
)
from tools import experiment_sealed_transfer as sealed
from tools.database_plan import checksum
from tools.experiment_sealed_transfer import Retired as Retired
from tools.experiment_sealed_transfer import (
    comparison_inventory as comparison_inventory,
)
from tools.experiment_sealed_transfer import observer_inventory as observer_inventory
from tools.experiment_sealed_transfer import retired_inventory as retired_inventory
from tools.experiment_sealed_transfer import retry_inventory as retry_inventory
from tools.experiment_sealed_transfer import sealed_inventory as sealed_inventory


@dataclass(frozen=True, repr=False)
class Transfer:
    previous: UUID
    history: Hash
    settled: bool = False
    recheck_of: UUID | None = None
    prior_approval: Hash | None = None
    resume_of: UUID | None = None
    recheck_approval: Hash | None = None
    revisit_of: UUID | None = None
    resume_approval: Hash | None = None
    rebound_of: UUID | None = None
    signed_approval: Hash | None = None
    review_of: UUID | None = None
    rebound_approval: Hash | None = None
    recovery_of: UUID | None = None
    review_approval: Hash | None = None
    scoped_of: UUID | None = None
    recovery_approval: Hash | None = None
    sealed_of: UUID | None = None
    scoped_approval: Hash | None = None
    sealed_study: UUID | None = None
    sealed_inventory: Hash | None = None
    lookup_retry: LookupRetry | None = None
    sealed_approval: Hash | None = None
    lookup_approval: Hash | None = None
    observer_approval: Hash | None = None
    comparison_approval: Hash | None = None
    citation_approval: Hash | None = None
    registered_approval: Hash | None = None
    operator_approval: Hash | None = None
    seal_approval: Hash | None = None
    third_approval: Hash | None = None
    frozen: FrozenTransfer | None = None
    frozen_approval: Hash | None = None

    def check(self, decision: Decision) -> None:
        retry = self.lookup_retry
        frozen = self.frozen
        if (self.frozen_approval is None) != (frozen is None) or (
            frozen is not None
            and (
                not isinstance(retry, LookupRetry)
                or retry.third is None
                or not isinstance(frozen, FrozenTransfer)
                or FrozenTransfer.model_validate_json(frozen.model_dump_json())
                != frozen
                or frozen.identities & retry.identities
                or frozen.pins & retry.pins
                or frozen.completed <= retry.third.completed
                or frozen.withdrawn >= decision.expires
            )
        ):
            raise PermissionError("Different frozen comparison predecessor.")
        if retry is not None:
            if not isinstance(retry, LookupRetry):
                raise PermissionError("Different interrupted lookup approval.")
            reserved = {
                self.prior_approval,
                self.recheck_approval,
                self.resume_approval,
                self.signed_approval,
                self.rebound_approval,
                self.review_approval,
                self.recovery_approval,
                self.scoped_approval,
                decision.key,
                "0" * 64,
                *retry.pins,
            }
            earlier = {
                self.sealed_approval,
                self.lookup_approval,
                self.observer_approval,
            }
            for seal, (approval, kind) in zip(
                (*retry.attempts, retry.third, frozen),
                (
                    (self.comparison_approval, "unsigned citation"),
                    (self.citation_approval, "retired citation"),
                    (self.registered_approval, "registered predecessor"),
                    (self.operator_approval, "operator predecessor"),
                    (self.seal_approval, "signed predecessor"),
                    (self.third_approval, "paid third answer"),
                    (self.frozen_approval, "frozen comparison"),
                ),
                strict=True,
            ):
                if seal is None:
                    continue
                if (
                    not isinstance(approval, str)
                    or not checksum(approval)
                    or approval in reserved
                    or approval in earlier
                ):
                    raise PermissionError(f"Missing {kind} decision.")
                earlier.add(approval)
            if retry.comparison is not None and (
                not isinstance(self.observer_approval, str)
                or not checksum(self.observer_approval)
                or self.observer_approval in reserved
                or self.observer_approval
                in (
                    self.sealed_approval,
                    self.lookup_approval,
                )
                or retry.comparison.until != decision.expires
            ):
                raise PermissionError("Missing closed observer successor decision.")
            if retry.observer and (
                not isinstance(self.lookup_approval, str)
                or not checksum(self.lookup_approval)
                or self.lookup_approval in reserved
                or self.lookup_approval == self.sealed_approval
            ):
                raise PermissionError("Missing independent closed lookup decision.")
            if (
                self.sealed_of is None
                or LookupRetry.model_validate_json(retry.model_dump_json()) != retry
                or retry.history != self.sealed_inventory
                or not isinstance(self.sealed_approval, str)
                or not checksum(self.sealed_approval)
                or self.sealed_approval in reserved
                or (retry.identities | (frozen.identities if frozen else frozenset()))
                & {
                    self.previous,
                    self.recheck_of,
                    self.resume_of,
                    self.revisit_of,
                    self.rebound_of,
                    self.review_of,
                    self.recovery_of,
                    self.scoped_of,
                    self.sealed_of,
                    self.sealed_study,
                    decision.request,
                    decision.owner,
                    decision.origin,
                    decision.ticket,
                    *decision.operations,
                }
            ):
                raise PermissionError("Different interrupted lookup approval.")
        elif self.sealed_approval is not None:
            raise PermissionError("Unexpected interrupted lookup approval.")
        if self.lookup_approval is not None and (not retry or not retry.observer):
            raise PermissionError("Unexpected closed lookup decision.")
        if self.observer_approval is not None and (not retry or not retry.comparison):
            raise PermissionError("Unexpected closed observer successor decision.")
        if self.comparison_approval is not None and (
            not retry or retry.citation_retry is None
        ):
            raise PermissionError("Unexpected unsigned citation decision.")
        if self.citation_approval is not None and (
            not retry or retry.dispatch_retry is None
        ):
            raise PermissionError("Unexpected retired citation decision.")
        if self.registered_approval is not None and (
            not retry or retry.registered_retry is None
        ):
            raise PermissionError("Unexpected registered predecessor decision.")
        if self.operator_approval is not None and (
            not retry or retry.operator_retry is None
        ):
            raise PermissionError("Unexpected operator predecessor decision.")
        if self.seal_approval is not None and (not retry or retry.seal_retry is None):
            raise PermissionError("Unexpected signed predecessor decision.")
        if self.third_approval is not None and (not retry or retry.third is None):
            raise PermissionError("Unexpected paid third answer decision.")
        if self.sealed_of is not None:
            _check_recovery(
                self.sealed_of,
                decision,
                self.previous,
                self.recheck_of,
                self.resume_of,
                self.revisit_of,
                self.rebound_of,
                self.review_of,
                self.recovery_of,
                self.scoped_of,
                self.sealed_study,
            )
            if (
                not isinstance(self.scoped_approval, str)
                or not checksum(self.scoped_approval)
                or self.scoped_approval
                in (
                    "0" * 64,
                    decision.key,
                    self.prior_approval,
                    self.recheck_approval,
                    self.resume_approval,
                    self.signed_approval,
                    self.rebound_approval,
                    self.review_approval,
                    self.recovery_approval,
                )
                or not isinstance(self.sealed_inventory, str)
                or not checksum(self.sealed_inventory)
                or self.sealed_inventory in (self.scoped_approval, "0" * 64)
            ):
                raise PermissionError("Missing closed case or permit evidence.")
        elif any(
            pin is not None
            for pin in (self.scoped_approval, self.sealed_study, self.sealed_inventory)
        ):
            raise PermissionError("Unexpected closed case evidence.")
        if self.scoped_of is not None:
            _check_recovery(
                self.scoped_of,
                decision,
                self.previous,
                self.recheck_of,
                self.resume_of,
                self.revisit_of,
                self.rebound_of,
                self.review_of,
                self.recovery_of,
            )
        if (
            (self.scoped_of is None) != (self.recovery_approval is None)
            or self.recovery_approval is not None
            and (
                not isinstance(self.recovery_approval, str)
                or not checksum(self.recovery_approval)
                or self.recovery_approval
                in (
                    "0" * 64,
                    decision.key,
                    self.prior_approval,
                    self.recheck_approval,
                    self.resume_approval,
                    self.signed_approval,
                    self.rebound_approval,
                    self.review_approval,
                )
            )
        ):
            raise PermissionError("Different paid language predecessor.")
        if self.recovery_of is not None:
            _check_recovery(
                self.recovery_of,
                decision,
                self.previous,
                self.recheck_of,
                self.resume_of,
                self.revisit_of,
                self.rebound_of,
                self.review_of,
            )
        if (
            (self.recovery_of is None) != (self.review_approval is None)
            or self.review_approval is not None
            and (
                not isinstance(self.review_approval, str)
                or not checksum(self.review_approval)
                or self.review_approval
                in (
                    decision.key,
                    self.prior_approval,
                    self.recheck_approval,
                    self.resume_approval,
                    self.signed_approval,
                    self.rebound_approval,
                )
            )
            or (self.review_of is None) != (self.rebound_approval is None)
            or self.review_of is not None
            and (
                self.rebound_of is None
                or not isinstance(self.review_of, UUID)
                or not self.review_of.int
                or self.review_of
                in (
                    self.previous,
                    self.recheck_of,
                    self.resume_of,
                    self.revisit_of,
                    self.rebound_of,
                    decision.ticket,
                    decision.origin,
                    decision.request,
                    *decision.operations,
                )
                or not self.rebound_approval
                or not checksum(self.rebound_approval)
                or self.rebound_approval
                in (
                    "0" * 64,
                    decision.key,
                    self.prior_approval,
                    self.recheck_approval,
                    self.resume_approval,
                    self.signed_approval,
                )
            )
            or type(self.settled) is not bool
            or (self.rebound_of is None) != (self.signed_approval is None)
            or self.rebound_of is not None
            and (
                self.revisit_of is None
                or not isinstance(self.rebound_of, UUID)
                or not self.rebound_of.int
                or self.rebound_of
                in (
                    self.previous,
                    self.recheck_of,
                    self.resume_of,
                    self.revisit_of,
                    decision.ticket,
                    decision.origin,
                    decision.request,
                    *decision.operations,
                )
                or not self.signed_approval
                or not checksum(self.signed_approval)
                or self.signed_approval
                in (
                    "0" * 64,
                    decision.key,
                    self.prior_approval,
                    self.recheck_approval,
                    self.resume_approval,
                )
            )
            or (self.revisit_of is None) != (self.resume_approval is None)
            or self.revisit_of is not None
            and (
                self.resume_of is None
                or not isinstance(self.revisit_of, UUID)
                or not self.revisit_of.int
                or self.revisit_of
                in (
                    self.previous,
                    self.recheck_of,
                    self.resume_of,
                    decision.ticket,
                    decision.origin,
                    decision.request,
                    *decision.operations,
                )
                or not self.resume_approval
                or not checksum(self.resume_approval)
                or self.resume_approval
                in ("0" * 64, decision.key, self.prior_approval, self.recheck_approval)
            )
            or (self.resume_of is None) != (self.recheck_approval is None)
            or self.resume_of is not None
            and (
                self.recheck_of is None
                or not isinstance(self.resume_of, UUID)
                or not self.resume_of.int
                or self.resume_of
                in (
                    self.previous,
                    self.recheck_of,
                    decision.ticket,
                    decision.origin,
                    decision.request,
                    *decision.operations,
                )
                or not self.recheck_approval
                or not checksum(self.recheck_approval)
                or self.recheck_approval
                in ("0" * 64, decision.key, self.prior_approval)
            )
            or (self.recheck_of is None) != (self.prior_approval is None)
            or self.prior_approval is not None
            and (
                not checksum(self.prior_approval)
                or self.prior_approval in ("0" * 64, decision.key)
            )
            or (
                self.recheck_of is not None
                and (
                    not self.settled
                    or not isinstance(self.recheck_of, UUID)
                    or not self.recheck_of.int
                    or self.recheck_of
                    in (
                        self.previous,
                        decision.ticket,
                        decision.origin,
                        decision.request,
                        *decision.operations,
                    )
                )
            )
            or not self.previous.int
            or self.previous in (decision.ticket, decision.origin, decision.request)
            or not checksum(self.history)
            or self.history == "0" * 64
        ):
            raise PermissionError("Invalid previous destination.")


def _check_recovery(ticket: UUID, decision: Decision, *earlier: UUID | None) -> None:
    """SC145 must be separate from the full chain and the intended destination."""
    identities = (
        ticket,
        *earlier,
        decision.ticket,
        decision.origin,
        decision.request,
        *decision.operations,
    )
    if any(not isinstance(item, UUID) or not item.int for item in identities) or len(
        set(identities)
    ) != len(identities):
        raise PermissionError("Require the distinct paid replacement ticket.")


def audit_history(
    *,
    recheck: bool,
    resumed: bool = False,
    revisited: bool = False,
    rebound: bool = False,
    reviewed: bool = False,
    verified12: bool = False,
    rechecked19: bool = False,
) -> str:
    """Reproduce the database history without granting the internal function."""
    if (
        type(rechecked19) is not bool
        or rechecked19
        and not verified12
        or type(verified12) is not bool
        or verified12
        and not reviewed
        or type(reviewed) is not bool
        or reviewed
        and not rebound
        or type(rebound) is not bool
        or rebound
        and not revisited
        or type(revisited) is not bool
        or revisited
        and not resumed
        or type(resumed) is not bool
        or type(recheck) is not bool
        or resumed
        and not recheck
    ):
        raise PermissionError("Missing prior decision.")
    template = recheck_upgrade.HISTORY if recheck else evaluation_draft.HISTORY
    if rechecked19:
        template = recheck_transfer_upgrade.HISTORY
    elif verified12:
        template = key_order_upgrade.HISTORY
    elif reviewed:
        template = review_transfer_upgrade.HISTORY
    elif rebound:
        template = inventory_transfer_upgrade.HISTORY
    elif revisited:
        template = revisit_upgrade.HISTORY
    elif resumed:
        template = resume_upgrade.HISTORY
    call = (
        "gmi.evaluation_prefix_basis(\n"
        "        p_owner,a.trial_id,p_origin,p_previous,p_first,p_second)"
    )
    args = ("who", "trial", "origin", "destination", "first_op", "second_op")

    def bind(values: tuple[str, ...]) -> str:
        return re.sub(
            r"(?<!:):([a-z_]+)",
            lambda m: values[args.index(m[1])],
            evaluation_prefix.BASIS_QUERY,
        )

    stored = bind(tuple(f"${i + 1}" for i in range(len(args))))
    if (
        template.count(call) != 1
        or f"SET timezone='UTC' AS $basis$\n{stored}\n$basis$;"
        not in evaluation_prefix.internals()
    ):
        raise PermissionError("Unexpected reference verifier.")
    basis = bind(
        ("p_owner", "a.trial_id", "p_origin", "p_previous", "p_first", "p_second")
    )
    return template.replace(
        call,
        f"(SELECT ({basis}) WHERE current_setting('TimeZone') IN ('UTC','Etc/UTC'))",
    )


def history(
    reader: Connection,
    previous: UUID,
    decision: Decision,
    *,
    settled: bool = False,
    recheck_of: UUID | None = None,
    resume_of: UUID | None = None,
    revisit_of: UUID | None = None,
    rebound_of: UUID | None = None,
    review_of: UUID | None = None,
    recovery_of: UUID | None = None,
    scoped_of: UUID | None = None,
    sealed_of: UUID | None = None,
    citation_retry: bool = False,
    dispatch_retry: bool = False,
    registered_retry: bool = False,
    operator_retry: bool = False,
    seal_retry: bool = False,
    third_retry: bool = False,
    frozen_retry: bool = False,
) -> Hash:
    """Reproduce the requested predecessor, its settlements and verified product."""
    if (
        type(frozen_retry) is not bool
        or (frozen_retry and not third_retry)
        or type(citation_retry) is not bool
        or type(dispatch_retry) is not bool
        or type(registered_retry) is not bool
        or type(operator_retry) is not bool
        or type(seal_retry) is not bool
        or type(third_retry) is not bool
        or (third_retry and not seal_retry)
        or (seal_retry and not operator_retry)
        or (operator_retry and not registered_retry)
        or (registered_retry and not dispatch_retry)
        or (dispatch_retry and not citation_retry)
        or (citation_retry and sealed_of is None)
    ):
        raise PermissionError("Different sealed history mode.")
    if recovery_of is not None:
        _check_recovery(
            recovery_of,
            decision,
            previous,
            recheck_of,
            resume_of,
            revisit_of,
            rebound_of,
            review_of,
        )
    if scoped_of is not None:
        _check_recovery(
            scoped_of,
            decision,
            previous,
            recheck_of,
            resume_of,
            revisit_of,
            rebound_of,
            review_of,
            recovery_of,
        )
    if type(settled) is not bool:
        raise PermissionError("Missing transfer mode.")
    if reader.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on":
        raise PermissionError("Require a read-only auditor.")
    if sealed_of is not None:
        if not settled:
            raise PermissionError("Missing closed reference chain.")
        chain = (
            recheck_of,
            resume_of,
            revisit_of,
            rebound_of,
            review_of,
            recovery_of,
            scoped_of,
            sealed_of,
        )
        _check_recovery(sealed_of, decision, previous, *chain[:-1])
        return sealed.history(
            reader,
            previous,
            decision,
            chain,
            citation_retry=citation_retry,
            dispatch_retry=dispatch_retry,
            registered_retry=registered_retry,
            operator_retry=operator_retry,
            seal_retry=seal_retry,
            third_retry=third_retry,
            frozen_retry=frozen_retry,
        )
    source = audit_history(recheck=False) if settled else evaluation_transfer.HISTORY
    if recheck_of is not None:
        if not settled or not isinstance(recheck_of, UUID) or not recheck_of.int:
            raise PermissionError("Require a prior retained review.")
        source = audit_history(recheck=True) + " AND stopped.ticket=:abandoned"
    if resume_of is not None:
        if (
            recheck_of is None
            or not isinstance(resume_of, UUID)
            or not resume_of.int
            or resume_of in (previous, recheck_of, decision.ticket)
        ):
            raise PermissionError("Require two distinct retained reviews.")
        source = audit_history(recheck=True, resumed=True) + (
            " AND stopped.ticket=:abandoned AND later.ticket=:interrupted"
        )
    if revisit_of is not None:
        if (
            resume_of is None
            or not isinstance(revisit_of, UUID)
            or not revisit_of.int
            or revisit_of in (previous, recheck_of, resume_of, decision.ticket)
        ):
            raise PermissionError("Require three distinct retained reviews.")
        source = audit_history(recheck=True, resumed=True, revisited=True) + (
            " AND stopped.ticket=:abandoned AND later.ticket=:interrupted"
            " AND latest.ticket=:rotated"
        )
    if rebound_of is not None:
        if (
            revisit_of is None
            or not isinstance(rebound_of, UUID)
            or not rebound_of.int
            or rebound_of
            in (previous, recheck_of, resume_of, revisit_of, decision.ticket)
        ):
            raise PermissionError("Require the released fourth request.")
        source = audit_history(
            recheck=True,
            resumed=True,
            revisited=True,
            rebound=True,
            reviewed=review_of is not None,
            verified12=recovery_of is not None,
        ) + (
            " AND stopped.ticket=:abandoned AND later.ticket=:interrupted"
            " AND latest.ticket=:rotated AND signed.ticket=:signed"
        )
    if review_of is not None:
        if (
            rebound_of is None
            or not isinstance(review_of, UUID)
            or not review_of.int
            or review_of
            in (
                previous,
                recheck_of,
                resume_of,
                revisit_of,
                rebound_of,
                decision.ticket,
                decision.origin,
                decision.request,
                *decision.operations,
            )
        ):
            raise PermissionError("Require the closed review ticket.")
        source += " AND completed.ticket=:completed"
    if recovery_of is not None:
        source += " AND paid12.ticket=:paid12"
    if scoped_of is not None:
        # SC146's predecessor aliases are local to its nested history.
        # Bind all of them there, never against the outer successor.
        base = audit_history(
            recheck=True,
            resumed=True,
            revisited=True,
            rebound=True,
            reviewed=True,
            verified12=True,
        )
        scoped = audit_history(
            recheck=True,
            resumed=True,
            revisited=True,
            rebound=True,
            reviewed=True,
            verified12=True,
            rechecked19=True,
        )
        nested = base.replace(
            "successor.ticket=p_task", "successor.ticket=paid19.ticket"
        )
        if scoped.count(nested) != 1 or not source.startswith(base):
            raise PermissionError("Changed scoped history.")
        source = scoped.replace(nested, nested + source[len(base) :])
        source += " AND paid19.ticket=:paid19"
    row = reader.execute(
        text(
            """WITH pins AS (SELECT CAST(:previous AS uuid) p_previous,
                  CAST(:origin AS uuid) p_origin, CAST(:who AS uuid) p_owner,
                  CAST(:task AS uuid) p_task, CAST(:first_op AS uuid) p_first,
                  CAST(:second_op AS uuid) p_second)
                SELECT digest FROM pins
                CROSS JOIN LATERAL ("""
            + source
            + ") prior(digest)"
        ),
        {
            "previous": previous,
            "origin": decision.origin,
            "who": decision.owner,
            "task": decision.ticket,
            "first_op": decision.operations[0],
            "second_op": decision.operations[1],
            "abandoned": recheck_of,
            "interrupted": resume_of,
            "rotated": revisit_of,
            "signed": rebound_of,
            "completed": review_of,
            **({"paid12": recovery_of} if recovery_of is not None else {}),
            **({"paid19": scoped_of} if scoped_of is not None else {}),
        },
    ).scalar_one_or_none()
    if not isinstance(row, str) or not checksum(row):
        raise PermissionError("No closed acquisition.")
    return row


def inspect(
    reader: Connection, link: Transfer, decision: Decision, actor: Hash
) -> bool:
    link.check(decision)
    if (
        history(
            reader,
            link.previous,
            decision,
            settled=link.settled,
            recheck_of=link.recheck_of,
            resume_of=link.resume_of,
            revisit_of=link.revisit_of,
            rebound_of=link.rebound_of,
            review_of=link.review_of,
            recovery_of=link.recovery_of,
            scoped_of=link.scoped_of,
            sealed_of=link.sealed_of,
            citation_retry=link.comparison_approval is not None,
            dispatch_retry=link.citation_approval is not None,
            registered_retry=link.registered_approval is not None,
            operator_retry=link.operator_approval is not None,
            seal_retry=link.seal_approval is not None,
            third_retry=link.third_approval is not None,
            frozen_retry=link.frozen is not None,
        )
        != link.history
    ):
        raise PermissionError("Different predecessor history.")
    row = reader.execute(
        text(
            """SELECT d.ticket,d.predecessor,d.history,d.consent,d.basis,
                      d.rights,d.carry,d.actor,d.expires,t.binding,
                      d.approved<=clock_timestamp()
                      AND coalesce((to_jsonb(d)->>'recheck')::boolean,false)
                       =(CAST(:abandoned AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'resumed')::boolean,false)
                       =(CAST(:interrupted AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'revisited')::boolean,false)
                       =(CAST(:rotated AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'rebound')::boolean,false)
                       =(CAST(:signed AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'reviewed')::boolean,false)
                       =(CAST(:completed AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'verified12')::boolean,false)
                       =(CAST(:paid12 AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'rechecked19')::boolean,false)
                       =(CAST(:paid19 AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'sealed_pair')::boolean,false)
                       =(CAST(:sealed AS uuid) IS NOT NULL)
                      AND coalesce((to_jsonb(d)->>'lookup_retry')::boolean,false)
                       =CAST(:lookup_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'observer_retry')::boolean,false)
                       =CAST(:observer_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'comparison_retry')::boolean,false)
                       =CAST(:comparison_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'citation_retry')::boolean,false)
                       =CAST(:citation_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'dispatch_retry')::boolean,false)
                       =CAST(:dispatch_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'registered_retry')::boolean,false)
                       =CAST(:registered_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'operator_retry')::boolean,false)
                       =CAST(:operator_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'seal_retry')::boolean,false)
                       =CAST(:seal_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'third_retry')::boolean,false)
                       =CAST(:third_retry AS boolean)
                      AND coalesce((to_jsonb(d)->>'frozen_retry')::boolean,false)
                       =CAST(:frozen_retry AS boolean),
                      d.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
               FROM """
            + ("gmi.evaluation_drafts" if link.settled else "gmi.evaluation_transfers")
            + """ d
               JOIN gmi.evaluation_tickets t USING(ticket)
               WHERE d.ticket=:task OR (d.predecessor=:previous
                   AND coalesce((to_jsonb(d)->>'recheck')::boolean,false)
                       =(CAST(:abandoned AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'resumed')::boolean,false)
                       =(CAST(:interrupted AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'revisited')::boolean,false)
                       =(CAST(:rotated AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'rebound')::boolean,false)
                       =(CAST(:signed AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'reviewed')::boolean,false)
                       =(CAST(:completed AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'verified12')::boolean,false)
                       =(CAST(:paid12 AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'rechecked19')::boolean,false)
                       =(CAST(:paid19 AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'sealed_pair')::boolean,false)
                       =(CAST(:sealed AS uuid) IS NOT NULL)
                   AND coalesce((to_jsonb(d)->>'lookup_retry')::boolean,false)
                       =CAST(:lookup_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'observer_retry')::boolean,false)
                       =CAST(:observer_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'comparison_retry')::boolean,false)
                       =CAST(:comparison_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'citation_retry')::boolean,false)
                       =CAST(:citation_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'dispatch_retry')::boolean,false)
                       =CAST(:dispatch_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'registered_retry')::boolean,false)
                       =CAST(:registered_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'operator_retry')::boolean,false)
                       =CAST(:operator_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'seal_retry')::boolean,false)
                       =CAST(:seal_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'third_retry')::boolean,false)
                       =CAST(:third_retry AS boolean)
                   AND coalesce((to_jsonb(d)->>'frozen_retry')::boolean,false)
                       =CAST(:frozen_retry AS boolean))
                  OR d.consent=:consent OR d.basis=:basis OR d.rights=:rights
                  OR d.carry=:carry OR d.history=:history"""
        ),
        {
            "task": decision.ticket,
            "previous": link.previous,
            "abandoned": link.recheck_of,
            "interrupted": link.resume_of,
            "rotated": link.revisit_of,
            "signed": link.rebound_of,
            "completed": link.review_of,
            "paid12": link.recovery_of,
            "paid19": link.scoped_of,
            "sealed": link.sealed_of,
            "lookup_retry": link.lookup_retry is not None,
            "observer_retry": link.lookup_approval is not None,
            "comparison_retry": link.observer_approval is not None,
            "citation_retry": link.comparison_approval is not None,
            "dispatch_retry": link.citation_approval is not None,
            "registered_retry": link.registered_approval is not None,
            "operator_retry": link.operator_approval is not None,
            "seal_retry": link.seal_approval is not None,
            "third_retry": link.third_approval is not None,
            "frozen_retry": link.frozen is not None,
            "history": link.history,
            "consent": decision.request,
            "basis": decision.basis,
            "rights": decision.rights,
            "carry": decision.carry,
        },
    ).one_or_none()
    if row is None:
        return False
    if tuple(row) != (
        decision.ticket,
        link.previous,
        link.history,
        decision.request,
        decision.basis,
        decision.rights,
        decision.carry,
        actor,
        decision.expires,
        decision.head,
        True,
        True,
    ):
        raise PermissionError("Conflicting transfer.")
    return True

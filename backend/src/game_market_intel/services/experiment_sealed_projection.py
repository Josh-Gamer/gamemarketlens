"""Project an independently verified, closed first pair for blind review only.

The caller authenticates the original seal and closure, checks current custody
and revocation, and binds the projection to the new registration. No old grant,
lease, settlement or permission to dispatch is transferred by this function.
"""

from datetime import datetime, timedelta
from hashlib import sha256
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_freeze import (
    EvidenceUse,
    Freeze,
    Rules,
)
from game_market_intel.research_reports.quality_pair.experiment_intake import (
    Declaration,
)
from game_market_intel.research_reports.quality_pair.experiment_protocol import Spec
from game_market_intel.research_reports.quality_pair.experiment_replay import (
    FixedMaterial,
    Replay,
    replay,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import Case


def _outputs(result: Replay) -> tuple[tuple[str, str] | None, ...]:
    # A new Spec.root changes input pins, never the ordered decisions or skips.
    return tuple(
        (step.output_sha256, step.decision) if step else None for step in result.steps
    )


def _rebind(saved: FixedMaterial, spec: Spec) -> FixedMaterial:
    prior = saved.result
    audit = prior.audit
    if audit is None or tuple(f.language for f in audit.finals) != tuple(LOCALE):
        raise ValueError("Incomplete original language review.")
    rebuilt = replay(
        saved.canonical,
        spec,
        audit.first,
        saved.baseline,
        spec.upstream,
        audit.finals,
        revised=audit.revised,
        adjudication=audit.ruling,
        corrections=audit.corrections,
    )
    if (
        rebuilt.delivery != prior.delivery
        or rebuilt.editions != prior.editions
        or rebuilt.audit != audit
        or _outputs(rebuilt) != _outputs(prior)
    ):
        raise ValueError("Changed first delivery or decision history.")
    return saved.model_copy(update={"result": rebuilt})


def project(
    previous: Case,
    *,
    expected: str,
    closed: datetime,
    at: datetime,
    deadline: datetime,
    sample: UUID,
    rules: Rules,
    uses: tuple[EvidenceUse, ...],
) -> Case:
    """Rebuild a sealed two-game study's first case without executing either arm."""
    for stamp in (closed, at, deadline):
        require_utc(stamp)
    old = previous.inputs
    rules = Rules.model_validate(rules.model_dump())
    spec = Spec.model_validate(
        old.spec.model_dump() | {"study": rules.study, "sample": sample}
    )
    used = {old.spec.sample, old.spec.study, previous.custody.owner}
    if (
        previous.key != expected
        or not previous.plan.at <= closed < previous.plan.deadline
        or not closed <= at < deadline
        or deadline - at > timedelta(seconds=3 * rules.max_seconds)
        or {sample, rules.study} & used
        or rules.model_copy(update={"study": old.spec.study}) != previous.plan.rules
    ):
        raise ValueError("Different study scope or invalid projection window.")

    original = previous.custody.evidence
    if type(uses) is not tuple or len(uses) != len(original):
        raise ValueError("Incomplete rights for the sealed pair.")
    seen = {entry.license_sha256 for entry in original}
    for item, prior in zip(uses, original, strict=True):
        if type(item) is not EvidenceUse:
            raise ValueError("Invalid use receipt.")
        EvidenceUse.model_validate(item.model_dump()).check(deadline)
        if (
            item.key != prior.key
            or item.record != prior.record
            or item.license_sha256 == "0" * 64
            or item.license_sha256 in seen
        ):
            raise ValueError("Different evidence or missing use receipt.")
        seen.add(item.license_sha256)

    # Replay at the certified closure only after checking the new use period.
    saved = previous.restore(closed)
    strategy = digest(old.strategy.model_dump(mode="json")) if old.strategy else None
    lineage = digest([spec.root, "control-v1", spec.workflow, strategy])
    inputs = old.model_copy(update={"spec": spec, "lineage": lineage}, deep=True)
    if inputs.graph() != old.graph():
        raise ValueError("Changed common claim graph.")
    custody = previous.custody.model_copy(update={"evidence": uses})
    plan = Freeze(
        rules=rules,
        declaration=Declaration.for_execution(inputs),
        custody=custody.key,
        at=at,
        deadline=deadline,
        inventory=previous.plan.inventory,
    )
    projected = _rebind(saved, spec)
    body = projected.model_dump_json().encode()
    result = Case(
        plan, inputs, custody, previous.criteria, body, sha256(body).hexdigest()
    )
    if result.restore(at) != projected:
        raise ValueError("Unconfirmed blind review projection.")
    return result

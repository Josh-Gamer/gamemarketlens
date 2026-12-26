"""Offline sizing for both possible side assignments, without voting."""

from dataclasses import dataclass
from uuid import UUID, uuid5

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CITATION,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    Round,
    _request,
    _texts,
    require_dispatch,
)

from .experiment_review import _blueprint


@dataclass(frozen=True, slots=True)
class Measurement:
    candidates: int
    largest: int
    limit: int


def _sides(ticket: UUID, pos: int) -> tuple[str, str]:
    # Domain-separated probes, never stored as ballots. The positions, labels,
    # operation UUIDs, hashes and masked codes use fixed-width unescaped ASCII.
    sides: dict[int, str] = {}
    for n in range(128):
        nonce = digest(["size-only", str(ticket), pos, n])
        sides[int(digest(["side-v1", nonce])[:2], 16) % 2] = nonce
        if len(sides) == 2:
            return sides[1], sides[0]
    raise ValueError("Both orientations required.")


class PanelSchemaError(ValueError):
    """A rejected output contract, distinct from a changed request binding."""


def _schema(root: Row) -> None:
    """Bound the closed, nonrecursive citation schema independently of bytes."""
    fields = enums = 0
    definitions = root.get("$defs", {})
    names = sum(map(len, definitions))

    def inspect(node: Row, depth: int) -> None:
        nonlocal fields, enums, names
        if depth > 10 or "anyOf" in node:
            raise PanelSchemaError("Changed ballot schema.")
        if "$ref" in node:
            ref = node["$ref"]
            if not ref.startswith("#/$defs/") or ref[8:] not in definitions:
                raise PanelSchemaError("Unknown ballot reference.")
            inspect(definitions[ref[8:]], depth + 1)
            return
        if node.get("type") == "object":
            props = node["properties"]
            if node["additionalProperties"] is not False or set(
                node["required"]
            ) != set(props):
                raise PanelSchemaError("Unconstrained ballot object.")
            fields += len(props)
            names += sum(map(len, props))
            for value in props.values():
                inspect(value, depth + 1)
        elif node.get("type") == "array":
            inspect(node["items"], depth + 1)
        values = node.get("enum", ())
        amount = sum(len(v) for v in values if isinstance(v, str))
        if len(values) > 250 and amount > 15_000:
            raise PanelSchemaError("Ballot enum limit.")
        enums += len(values)
        names += amount + len(str(node.get("const", "")))

    inspect(root, 1)
    if (
        root.get("type") != "object"
        or fields > 5_000
        or names > 120_000
        or enums > 1_000
    ):
        raise PanelSchemaError("Ballot schema capacity.")


def check_remaining(
    panel: CitedPanel, ticket: UUID, policy: ResearchCostPolicy
) -> Measurement:
    """Post-open check still requires the three verified historical ballots."""
    require_dispatch(panel, synthetic=policy.synthetic)
    cell = panel.inherited
    if cell is None:
        raise ValueError("Missing authorized cell.")
    cell.check(panel.key, panel.cases[0])
    return measure(panel, ticket, policy)


def measure(panel: CitedPanel, ticket: UUID, policy: ResearchCostPolicy) -> Measurement:
    """No dispatch, reservation or old ballot access, even before enrollment."""
    if (
        panel.batch.rules.review_protocol != CITATION
        or panel.synthetic is not policy.synthetic
        or not ticket.int
        or len(panel.cases) != 2
    ):
        raise ValueError("Different review scope.")
    materials = panel._check(panel.key, panel.opened)
    stages: tuple[Round, ...] = ("first_visible", "raw")
    pos = count = largest = 0
    root = digest(["size-only", panel.key])
    for n, stage in enumerate(stages):
        for case, saved in zip(panel.cases, materials, strict=True):
            for index, language in enumerate(LOCALE):
                texts = _texts(saved, stage, language)
                start = 1 + (n * len(LOCALE) + index) * 3
                for offset, reviewer in enumerate(panel.reviewers):
                    pos += 1
                    if pos <= 3:
                        continue
                    if texts is None:
                        raise ValueError("Unavailable ballot material.")
                    ordinal = start + offset
                    op = uuid5(ticket, f"blind-v1/{pos}")
                    sides = set()
                    for nonce in _sides(ticket, pos):
                        ask = _request(
                            case, texts, stage, language, reviewer, ordinal, nonce, root
                        )
                        sides.add(ask.packet.assignment.candidate)
                        call = _blueprint(
                            panel, ask, op, charges()[22 + ordinal], policy
                        )
                        envelope = call.envelope()
                        _schema(envelope["text"]["format"]["schema"])
                        size = len(blind_wire.request_body(envelope))
                        largest = max(largest, size)
                    if sides != {"left", "right"}:
                        raise ValueError("Incomplete orientation coverage.")
                    count += 1
    if (pos, count) != (36, 33):
        raise ValueError("Changed panel scope.")
    return Measurement(count, largest, blind_wire.POLICY.limit)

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
    CHOICE,
    INHERITING,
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


def _choice_heads(branches: object) -> None:
    """R6 emits inline, mutually exclusive objects in every choice list."""
    if not isinstance(branches, list) or len(branches) < 2:
        raise PanelSchemaError("Missing ballot choices.")
    heads: set[str] = set()
    shapes: set[frozenset[str]] = set()
    for branch in branches:
        if not isinstance(branch, dict) or branch.get("type") != "object":
            raise PanelSchemaError("Expected a ballot choice object.")
        props = branch.get("properties")
        if not isinstance(props, dict) or not props:
            raise PanelSchemaError("Empty ballot choice.")
        head = next(iter(props))
        shape = frozenset(props)
        if head in heads or shape in shapes:
            raise PanelSchemaError("Ambiguous ballot choices.")
        heads.add(head)
        shapes.add(shape)


def _choice_leaf(node: Row) -> None:
    if node.get("type") == "array":
        bounds = (node.get("minItems"), node.get("maxItems"))
        if any(type(n) is not int for n in bounds):
            raise PanelSchemaError("Invalid empty-side bounds.")
        if node != {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 0,
            "maxItems": 0,
        }:
            raise PanelSchemaError("Only the unavailable side can be an array.")
        return
    lo, hi = node.get("minLength", 0), node.get("maxLength")
    values = node.get("enum", [])
    if (
        node.get("type") != "string"
        or node.keys() - {"type", "enum", "pattern", "minLength", "maxLength"}
        or type(lo) is not int
        or lo < 0
        or ("maxLength" in node and (type(hi) is not int or hi < lo))
        or not isinstance(node.get("pattern", ""), str)
        or not isinstance(values, list)
        or not all(isinstance(v, str) for v in values)
        or ("enum" in node and (not values or len(values) != len(set(values))))
    ):
        raise PanelSchemaError("Changed ballot values.")


def _schema(root: Row, *, choice: bool = False) -> None:
    """Count every use of a reference, including every possible branch."""
    if not isinstance(root, dict) or root.get("type") != "object":
        raise PanelSchemaError("Expected a ballot object.")
    fields = enums = 0
    definitions = root.get("$defs", {})
    if not isinstance(definitions, dict):
        raise PanelSchemaError("Invalid ballot definitions.")
    names = sum(map(len, definitions))
    referenced: set[str] = set()

    def inspect(node: Row, depth: int) -> None:
        nonlocal fields, enums, names
        if depth > 10 or not isinstance(node, dict):
            raise PanelSchemaError("Changed ballot schema.")
        if "anyOf" in node:
            if not choice or depth == 1 or len(node) != 1:
                raise PanelSchemaError("Unexpected ballot choices.")
            _choice_heads(node["anyOf"])
            for branch in node["anyOf"]:
                inspect(branch, depth + 1)
            return
        if "$ref" in node:
            ref = node["$ref"]
            if (
                not isinstance(ref, str)
                or not ref.startswith("#/$defs/")
                or ref[8:] not in definitions
                or (choice and (len(node) != 1 or "/" in ref[8:] or "~" in ref[8:]))
            ):
                raise PanelSchemaError("Unknown ballot reference.")
            referenced.add(ref[8:])
            inspect(definitions[ref[8:]], depth + 1)
            return
        if node.get("type") == "object":
            props = node.get("properties")
            required = node.get("required")
            if (
                not isinstance(props, dict)
                or not isinstance(required, list)
                or node.get("additionalProperties") is not False
                or not all(isinstance(k, str) for k in required)
                or set(required) != set(props)
            ):
                raise PanelSchemaError("Unconstrained ballot object.")
            if choice:
                keys = {"type", "properties", "additionalProperties", "required"}
                if depth == 1:
                    keys.add("$defs")
                if node.keys() != keys or required != list(props):
                    raise PanelSchemaError("Changed ballot field order.")
            fields += len(props)
            names += sum(map(len, props))
            if fields > 5_000:
                raise PanelSchemaError("Ballot field limit.")
            for value in props.values():
                inspect(value, depth + 1)
        else:
            if choice:
                _choice_leaf(node)
            if node.get("type") == "array":
                inspect(node["items"], depth + 1)
        values = node.get("enum", ())
        amount = sum(len(v) for v in values if isinstance(v, str))
        if len(values) > 250 and amount > 15_000:
            raise PanelSchemaError("Ballot enum limit.")
        enums += len(values)
        names += amount + len(str(node.get("const", "")))

    inspect(root, 1)
    if choice:
        # R6 issues menus in language order before deciding whether both
        # siblings can participate in a stable, fully supported judgment.
        for key in definitions.keys() - referenced:
            menu = definitions[key]
            if not isinstance(menu, dict) or menu.keys() != {
                "type",
                "minLength",
                "pattern",
            }:
                raise PanelSchemaError("Unexpected unused ballot definition.")
            _choice_leaf(menu)
    if names > 120_000 or enums > 1_000:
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
        panel.batch.rules.review_protocol not in INHERITING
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
                roster = panel.roster(stage, case.inputs.spec.sample, language)
                for offset, reviewer in enumerate(roster):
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
                        form = envelope["text"]["format"]
                        choice = panel.batch.rules.review_protocol == CHOICE
                        name = "ChoiceResponse" if choice else "CitationResponse"
                        if form.get("name") != name or form.get("strict") is not True:
                            raise PanelSchemaError("Wrong ballot format.")
                        _schema(form["schema"], choice=choice)
                        size = len(blind_wire.request_body(envelope))
                        largest = max(largest, size)
                    if sides != {"left", "right"}:
                        raise ValueError("Incomplete orientation coverage.")
                    count += 1
    if (pos, count) != (36, 33):
        raise ValueError("Changed panel scope.")
    return Measurement(count, largest, blind_wire.POLICY.limit)

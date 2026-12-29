"""Offline sizing for both possible side assignments, without voting."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID, uuid5

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import (
    experiment_panel_blocks,
    experiment_panel_choice,
)
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.editions import LOCALE
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    INHERITING,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
    Request,
    Round,
    _request,
    _texts,
    require_dispatch,
)

from .experiment_panel_block_check import canonical_references, equivalent
from .experiment_panel_comparison import Comparison, Shape, Summary
from .experiment_review import _blueprint


@dataclass(frozen=True, slots=True)
class Measurement:
    candidates: int
    largest: int
    limit: int
    summary: Summary | None = None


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


type PanelSchemaRule = Literal[
    "schema_choices",
    "schema_choice_object",
    "schema_choice_empty",
    "schema_choice_head",
    "schema_choice_shape",
    "schema_array_bounds",
    "schema_array",
    "schema_string",
    "schema_string_length",
    "schema_pattern",
    "schema_enum",
    "schema_root",
    "schema_definitions",
    "schema_depth",
    "schema_node",
    "schema_anyof",
    "schema_reference",
    "schema_object",
    "schema_keywords",
    "schema_field_order",
    "schema_field_limit",
    "schema_enum_limit",
    "schema_inline_unused",
    "schema_unused",
    "schema_name_capacity",
    "schema_enum_capacity",
    "schema_definition_order",
    "schema_expansion",
    "schema_inputs",
    "schema_instructions",
    "schema_request",
    "schema_binding",
    "schema_metrics_unavailable",
    "schema_format",
]


class PanelSchemaError(ValueError):
    """A fixed rejection code only. Never interpolate the offending input."""

    comparison_side: Literal["baseline", "candidate"] | None = None
    capacity_basis: Literal["internal_expanded", "published_capacity"] | None = None

    def __init__(self, code: PanelSchemaRule) -> None:
        super().__init__("Ballot schema rejected.")
        self.code = code


def _choice_heads(branches: object) -> None:
    """R6 emits inline, mutually exclusive objects in every choice list."""
    if not isinstance(branches, list) or len(branches) < 2:
        raise PanelSchemaError("schema_choices")
    heads: set[str] = set()
    shapes: set[frozenset[str]] = set()
    for branch in branches:
        if not isinstance(branch, dict) or branch.get("type") != "object":
            raise PanelSchemaError("schema_choice_object")
        props = branch.get("properties")
        if not isinstance(props, dict) or not props:
            raise PanelSchemaError("schema_choice_empty")
        head = next(iter(props))
        shape = frozenset(props)
        if head in heads:
            raise PanelSchemaError("schema_choice_head")
        if shape in shapes:
            raise PanelSchemaError("schema_choice_shape")
        heads.add(head)
        shapes.add(shape)


def _choice_leaf(node: Row) -> None:
    if node.get("type") == "array":
        bounds = (node.get("minItems"), node.get("maxItems"))
        if any(type(n) is not int for n in bounds):
            raise PanelSchemaError("schema_array_bounds")
        if node != {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 0,
            "maxItems": 0,
        }:
            raise PanelSchemaError("schema_array")
        return
    lo, hi = node.get("minLength", 0), node.get("maxLength")
    values = node.get("enum", [])
    if node.get("type") != "string" or node.keys() - {
        "type",
        "enum",
        "pattern",
        "minLength",
        "maxLength",
    }:
        raise PanelSchemaError("schema_string")
    if (
        type(lo) is not int
        or lo < 0
        or ("maxLength" in node and (type(hi) is not int or hi < lo))
    ):
        raise PanelSchemaError("schema_string_length")
    if not isinstance(node.get("pattern", ""), str):
        raise PanelSchemaError("schema_pattern")
    if (
        not isinstance(values, list)
        or not all(isinstance(v, str) for v in values)
        or ("enum" in node and (not values or len(values) != len(set(values))))
    ):
        raise PanelSchemaError("schema_enum")


def _schema(
    root: Row, *, choice: bool = False, inline: bool = False
) -> tuple[int, int, int]:
    """Count every use of a reference, including every possible branch."""
    if not isinstance(root, dict) or root.get("type") != "object":
        raise PanelSchemaError("schema_root")
    fields = enums = choices = nesting = 0
    definitions = root.get("$defs", {})
    if not isinstance(definitions, dict):
        raise PanelSchemaError("schema_definitions")
    names = sum(map(len, definitions))
    referenced: set[str] = set()

    def inspect(node: Row, depth: int, forks: int = 0) -> None:
        nonlocal fields, enums, names, choices, nesting
        if depth > (9 if inline else 10):
            raise PanelSchemaError("schema_depth")
        if not isinstance(node, dict):
            raise PanelSchemaError("schema_node")
        if "anyOf" in node:
            if not choice or depth == 1 or len(node) != 1:
                raise PanelSchemaError("schema_anyof")
            _choice_heads(node["anyOf"])
            choices += 1
            nesting = max(nesting, forks + 1)
            for branch in node["anyOf"]:
                inspect(branch, depth + 1, forks + 1)
            return
        if "$ref" in node:
            ref = node["$ref"]
            if (
                not isinstance(ref, str)
                or not ref.startswith("#/$defs/")
                or ref[8:] not in definitions
                or (choice and (len(node) != 1 or "/" in ref[8:] or "~" in ref[8:]))
            ):
                raise PanelSchemaError("schema_reference")
            referenced.add(ref[8:])
            inspect(definitions[ref[8:]], depth + 1, forks)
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
                raise PanelSchemaError("schema_object")
            if choice:
                keys = {"type", "properties", "additionalProperties", "required"}
                if depth == 1:
                    keys.add("$defs")
                if node.keys() != keys:
                    raise PanelSchemaError("schema_keywords")
                if required != list(props):
                    raise PanelSchemaError("schema_field_order")
            fields += len(props)
            names += sum(map(len, props))
            if fields > 5_000:
                raise PanelSchemaError("schema_field_limit")
            for value in props.values():
                inspect(value, depth + 1, forks)
        else:
            if choice:
                _choice_leaf(node)
            if node.get("type") == "array":
                inspect(node["items"], depth + 1, forks)
        values = node.get("enum", ())
        amount = sum(len(v) for v in values if isinstance(v, str))
        if len(values) > 250 and amount > 15_000:
            raise PanelSchemaError("schema_enum_limit")
        enums += len(values)
        names += amount + len(str(node.get("const", "")))

    inspect(root, 1)
    if inline and (not choice or definitions.keys() != referenced):
        raise PanelSchemaError("schema_inline_unused")
    if choice:
        # R6 issues menus in language order before deciding whether both
        # siblings can participate in a stable, fully supported judgment.
        for key, menu in definitions.items():
            if key in referenced:
                continue
            if not isinstance(menu, dict) or menu.keys() != {
                "type",
                "minLength",
                "pattern",
            }:
                raise PanelSchemaError("schema_unused")
            _choice_leaf(menu)
    if names > 120_000:
        raise PanelSchemaError("schema_name_capacity")
    if enums > 1_000:
        raise PanelSchemaError("schema_enum_capacity")
    return fields, choices, nesting


def _expanded(schema: Row) -> str:
    """Compare ordered JSON after the independent depth and capacity checks."""
    definitions = schema["$defs"]

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(definitions[node["$ref"][8:]])
            return {key: resolve(item) for key, item in node.items()}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return json.dumps(
        resolve({k: v for k, v in schema.items() if k != "$defs"}),
        ensure_ascii=False,
        allow_nan=False,
    )


def _verify_inline(body: str, envelope: Row) -> None:
    """Only the placement of R6 definitions and bound metadata may change."""
    original = experiment_panel_choice.payload(body)
    form = original["text"]["format"]
    before = form["schema"]
    after = envelope["text"]["format"]["schema"]
    _schema(before, choice=True)
    _schema(after, choice=True, inline=True)
    retained = [k for k in before["$defs"] if k in after["$defs"]]
    if retained != list(after["$defs"]):
        raise PanelSchemaError("schema_definition_order")
    if _expanded(before) != _expanded(after):
        raise PanelSchemaError("schema_expansion")
    form["schema"] = after
    actual = {k: v for k, v in envelope.items() if k != "metadata"}
    if original.get("input") != actual.get("input"):
        raise PanelSchemaError("schema_inputs")
    if original.get("instructions") != actual.get("instructions"):
        raise PanelSchemaError("schema_instructions")
    if json.dumps(original, ensure_ascii=False) != json.dumps(
        actual, ensure_ascii=False
    ):
        raise PanelSchemaError("schema_request")


def _published_limit(schema: Row) -> PanelSchemaRule | None:
    """Check the stored schema. Each definition has its own property allowance.

    Only direct children consume a section's allowance. Aggregate enum and
    text limits span sections. Never expand a reference in this count.
    """
    definitions = schema.get("$defs", {})
    letters = sum(map(len, definitions))
    # A malformed diagnostic input must not cause unbounded traversal.
    remaining = 524_288
    values = 0
    sections = (schema, *definitions.values())
    for section in sections:
        pending = [section]
        properties = 0
        while pending:
            remaining -= 1
            if remaining < 0:
                raise PanelSchemaError("schema_node")
            node = pending.pop()
            if "$ref" in node:
                continue
            props = node.get("properties", {})
            properties += len(props)
            if properties > 5_000:
                return "schema_field_limit"
            choices = node.get("enum", ())
            size = sum(len(s) for s in choices if isinstance(s, str))
            if len(choices) > 250 and size > 15_000:
                return "schema_enum_limit"
            values += len(choices)
            letters += sum(map(len, props)) + size + len(str(node.get("const", "")))
            pending.extend(props.values())
            pending.extend(node.get("anyOf", ()))
            if "items" in node:
                pending.append(node["items"])
    if letters > 120_000:
        return "schema_name_capacity"
    if values > 1_000:
        return "schema_enum_capacity"
    return None


def _block_schema(
    schema: Row, side: Literal["baseline", "candidate"]
) -> tuple[int, int, int]:
    try:
        shape = _schema(schema, choice=True, inline=True)
    except PanelSchemaError as exc:
        exc.comparison_side = side
        if exc.code in {
            "schema_field_limit",
            "schema_enum_limit",
            "schema_name_capacity",
            "schema_enum_capacity",
        }:
            try:
                published = _published_limit(schema)
                if published == exc.code:
                    exc.capacity_basis = "published_capacity"
                elif published is None:
                    exc.capacity_basis = "internal_expanded"
            except Exception:
                pass  # Preserve the first refusal even if attribution failed.
        raise
    limit = _published_limit(schema)
    if limit is not None:
        error = PanelSchemaError(limit)
        error.comparison_side = side
        error.capacity_basis = "published_capacity"
        raise error
    return shape


def _verify_blocks(
    body: str, envelope: Row, comparison: Comparison | None = None
) -> None:
    """Require the baseline and candidate independently, then check the pair."""
    original = experiment_panel_choice.payload(body, inline=True)
    before = original["text"]["format"]["schema"]
    after = envelope["text"]["format"]["schema"]
    old = _block_schema(before, "baseline")
    new = _block_schema(after, "candidate")
    if original["input"] != envelope.get("input"):
        raise PanelSchemaError("schema_inputs")
    expected = experiment_panel_blocks.template()
    if envelope.get("instructions") != expected["instructions"]:
        raise PanelSchemaError("schema_instructions")
    expected["input"] = original["input"]
    expected["text"]["format"]["schema"] = after
    actual = {k: v for k, v in envelope.items() if k != "metadata"}
    if json.dumps(expected, ensure_ascii=False) != json.dumps(
        actual, ensure_ascii=False
    ):
        raise PanelSchemaError("schema_request")
    if not canonical_references(after):
        raise PanelSchemaError("schema_definition_order")
    left, right = _expanded(before), _expanded(after)
    doc = json.loads(original["input"])
    if (
        new[0] >= old[0]
        or new[1] >= old[1]
        or new[2] > 1
        or not equivalent(doc, left, right)
    ):
        raise PanelSchemaError("schema_expansion")
    if comparison is not None:
        comparison.record(
            original,
            envelope,
            doc,
            Shape(*old, len(left.encode())),
            Shape(*new, len(right.encode())),
        )


def _contract(
    body: str,
    envelope: Row,
    *,
    choice: bool,
    inline: bool,
    blocks: bool = False,
    comparison: Comparison | None = None,
) -> None:
    if not isinstance(envelope.get("metadata"), dict):
        raise PanelSchemaError("schema_binding")
    text = envelope.get("text")
    form = text.get("format") if isinstance(text, dict) else None
    name = "ChoiceResponse" if choice else "CitationResponse"
    if (
        not isinstance(form, dict)
        or form.get("name") != name
        or form.get("strict") is not True
        or "schema" not in form
    ):
        raise PanelSchemaError("schema_format")
    if blocks:
        if inline or not choice:
            raise PanelSchemaError("schema_format")
        _verify_blocks(body, envelope, comparison)
    elif inline:
        _verify_inline(body, envelope)
    else:
        _schema(form["schema"], choice=choice)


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


def measure(
    panel: CitedPanel,
    ticket: UUID,
    policy: ResearchCostPolicy,
    *,
    comparison: Comparison | None = None,
) -> Measurement:
    """No dispatch, reservation or old ballot access, even before enrollment."""
    return _measure(panel, ticket, policy, comparison=comparison)


def _measure(
    panel: CitedPanel,
    ticket: UUID,
    policy: ResearchCostPolicy,
    *,
    comparison: Comparison | None = None,
    synthetic_check: Callable[[int, Request, Row, int], None] | None = None,
) -> Measurement:
    if synthetic_check is not None and (
        panel.synthetic is not True or policy.synthetic is not True
    ):
        raise PermissionError("Synthetic review only.")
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
                            case,
                            texts,
                            stage,
                            language,
                            reviewer,
                            ordinal,
                            nonce,
                            root,
                            inline=panel.inline,
                            blocks=panel.blocks,
                        )
                        sides.add(ask.packet.assignment.candidate)
                        call = _blueprint(
                            panel, ask, op, charges()[22 + ordinal], policy
                        )
                        envelope = call.envelope()
                        _contract(
                            ask.packet.body,
                            envelope,
                            choice=panel.batch.rules.review_protocol == CHOICE,
                            inline=panel.inline,
                            blocks=panel.blocks,
                            comparison=comparison,
                        )
                        if panel.blocks:
                            base = {
                                k: v for k, v in envelope.items() if k != "metadata"
                            }
                            if envelope.get("metadata") != {
                                "gml_operation_id": str(op),
                                "gml_stage": "synthesis",
                                "gml_request_sha256": digest(base),
                            }:
                                raise PanelSchemaError("schema_binding")
                        if comparison is not None:
                            comparison.check_limits(call.cost, envelope)
                            comparison.candidates[-1].update(
                                pos=pos,
                                side=ask.packet.assignment.candidate,
                                sources=len(case.inputs.packet["evidence"]),
                            )
                        size = len(blind_wire.request_body(envelope))
                        largest = max(largest, size)
                        if synthetic_check is not None:
                            synthetic_check(pos, ask, envelope, size)
                    if sides != {"left", "right"}:
                        raise ValueError("Incomplete orientation coverage.")
                    count += 1
    if (pos, count) != (36, 33):
        raise ValueError("Changed panel scope.")
    summary = comparison.summary() if comparison is not None else None
    return Measurement(count, largest, blind_wire.POLICY.limit, summary)

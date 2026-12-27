"""SC171. Compare the two representations without sending either one."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Literal

from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.cost_policy import (
    LUNA_CONTEXT,
    LUNA_MAX_INPUT,
    LUNA_MAX_OUTPUT,
    ResearchCostPolicy,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_panel_blocks import (
    FORMAT_PIN,
    template,
)

from .experiment_panel_pattern import measure
from .experiment_snapshot import Frame


@dataclass(frozen=True, slots=True)
class Shape:
    fields: int
    alternatives: int
    nesting: int
    expanded: int


@dataclass(frozen=True, slots=True)
class Summary:
    pairs: int
    larger: int
    max_growth: int
    old_max: int
    old_fields: int
    new_fields: int
    old_choices: int
    new_choices: int
    old_depth: int
    new_depth: int
    old_bytes: int
    new_bytes: int
    min_reduction: int
    old_schema_bytes: int | None
    new_schema_bytes: int | None
    old_definitions: int | None
    new_definitions: int | None
    old_patterns: int | None
    new_patterns: int | None
    old_longest_pattern: int | None
    new_longest_pattern: int | None
    old_pattern_bytes: int | None
    new_pattern_bytes: int | None
    old_alternations: int | None
    new_alternations: int | None
    old_field_choices: int | None
    new_field_choices: int | None
    old_path_bound: int | None
    new_path_bound: int | None
    old_regex_branches: int | None
    new_regex_branches: int | None
    old_regex_depth: int | None
    new_regex_depth: int | None
    old_regex_bits: int | None
    new_regex_bits: int | None
    old_measured: int
    new_measured: int
    measured_pairs: int
    definitions_grew: int
    longest_grew: int
    pattern_bytes_grew: int
    alternations_grew: int
    field_choices_grew: int
    path_bound_grew: int
    regex_branches_grew: int
    regex_depth_grew: int
    regex_bits_grew: int
    token_pairs_checked: int
    input_ceiling: int
    output_ceiling: int
    context_headroom: int
    reservation_nano: int
    body_max_ratio_milli: int
    pattern_bytes_max_growth: int | None
    pattern_bytes_max_ratio_milli: int | None
    pattern_bytes_zero_base: int
    pattern_bytes_from_zero: int
    regex_branches_max_growth: int | None
    regex_branches_max_ratio_milli: int | None
    regex_branches_zero_base: int
    regex_branches_from_zero: int
    regex_depth_max_growth: int | None
    regex_depth_max_ratio_milli: int | None
    regex_depth_zero_base: int
    regex_depth_from_zero: int
    regex_bits_max_growth: int | None
    regex_bits_max_ratio_milli: int | None
    regex_bits_zero_base: int
    regex_bits_from_zero: int
    body_max_reduction: int
    expanded_max_reduction: int
    expanded_grew: int
    expanded_max_growth: int
    expanded_max_ratio_milli: int
    expanded_zero_base: int
    expanded_from_zero: int
    nesting_max_reduction: int
    nesting_grew: int
    nesting_max_growth: int
    nesting_max_ratio_milli: int | None
    nesting_zero_base: int
    nesting_from_zero: int

    @staticmethod
    def nullable_metrics() -> tuple[str, ...]:
        return (
            *Summary.optional_metrics(),
            "nesting_max_ratio_milli",
            *(
                f"{metric}_{name}"
                for metric in _PAIRED
                for name in ("max_growth", "max_ratio_milli")
            ),
        )

    @staticmethod
    def optional_metrics() -> tuple[str, ...]:
        return tuple(
            f"{side}_{metric}"
            for side in ("old", "new")
            for metric in (
                "schema_bytes",
                "definitions",
                "patterns",
                "longest_pattern",
                "pattern_bytes",
                "alternations",
                "field_choices",
                "path_bound",
                "regex_branches",
                "regex_depth",
                "regex_bits",
            )
        )

    def valid_counts(self) -> bool:
        counts = {"old": self.old_measured, "new": self.new_measured}
        return (
            self.old_measured <= self.pairs
            and self.new_measured <= self.pairs
            and self.old_measured + self.new_measured - self.pairs
            <= self.measured_pairs
            <= min(self.old_measured, self.new_measured)
            and max(
                self.definitions_grew,
                self.longest_grew,
                self.pattern_bytes_grew,
                self.alternations_grew,
                self.field_choices_grew,
                self.path_bound_grew,
                self.regex_branches_grew,
                self.regex_depth_grew,
                self.regex_bits_grew,
            )
            <= self.measured_pairs
            and all(
                (getattr(self, name) is None) == (counts[name.partition("_")[0]] == 0)
                for name in self.optional_metrics()
            )
            and self.body_max_ratio_milli > 0
            and (self.body_max_ratio_milli > 1000) == (self.larger > 0)
            and (self.max_growth > 0) == (self.larger > 0)
            and 0 <= self.body_max_reduction < self.old_max
            and (self.larger < self.pairs or not self.body_max_reduction)
            and (self.body_max_ratio_milli >= 1000 or self.body_max_reduction > 0)
            and 0 < self.min_reduction <= self.old_bytes - self.new_bytes
            and self.expanded_max_reduction < self.old_bytes
            and not self.expanded_zero_base
            and 0 < self.expanded_max_ratio_milli <= 1000
            and self._valid_shape("expanded", self.old_bytes, self.new_bytes)
            and self._valid_shape("nesting", self.old_depth, self.new_depth)
            and all(
                self._valid_growth(metric, self.measured_pairs) for metric in _PAIRED
            )
        )

    def _valid_shape(self, metric: str, old: int, new: int) -> bool:
        # Shape is required for every orientation, even without regex statistics.
        reduction = getattr(self, metric + "_max_reduction")
        growth = getattr(self, metric + "_max_growth")
        ratio = getattr(self, metric + "_max_ratio_milli")
        zero = getattr(self, metric + "_zero_base")
        return (
            self._valid_growth(metric, self.pairs)
            and (zero == self.pairs) == (old == 0)
            and max(0, old - new) <= reduction <= old
            and max(0, new - old) <= growth <= new
            and (not reduction or getattr(self, metric + "_grew") < self.pairs)
            and (ratio is None or ratio >= 1000 or reduction > 0)
        )

    def _valid_growth(self, metric: str, measured: int) -> bool:
        zero = getattr(self, metric + "_zero_base")
        emerged = getattr(self, metric + "_from_zero")
        grew = getattr(self, metric + "_grew")
        growth = getattr(self, metric + "_max_growth")
        ratio = getattr(self, metric + "_max_ratio_milli")
        return (
            0 <= emerged <= zero <= measured
            and 0 <= grew - emerged <= measured - zero
            and (growth is None) == (measured == 0)
            and (ratio is None) == (measured == zero)
            and (ratio is None or (ratio > 1000) == (grew > emerged))
            and (growth is None or (growth > 0) == (grew > 0))
            and (
                metric not in _PAIRED
                or (
                    (growth is None or growth <= getattr(self, "new_" + metric))
                    and (zero == measured or getattr(self, "old_" + metric) > 0)
                )
            )
        )


_PAIRED = ("pattern_bytes", "regex_branches", "regex_depth", "regex_bits")


def _ratio_milli(old: int, new: int) -> int:
    """Round the pair's ratio up to one thousandth, without floats."""
    return (new * 1000 + old - 1) // old


def _growth(
    pairs: list[tuple[int, int]],
) -> tuple[int | None, int | None, int, int]:
    # Compare bit lengths directly. Their ratio is not a ratio of path counts.
    return (
        max((max(0, b - a) for a, b in pairs), default=None),
        max((_ratio_milli(a, b) for a, b in pairs if a), default=None),
        sum(a == 0 for a, _ in pairs),
        sum(a == 0 and b > 0 for a, b in pairs),
    )


@dataclass(frozen=True, slots=True)
class _Stored:
    schema_bytes: int
    definitions: int
    patterns: int
    longest: int
    pattern_bytes: int
    alternations: int
    field_choices: int
    path_bound: int
    regex_branches: int
    regex_depth: int
    regex_bits: int


def _stored(schema: Row) -> _Stored | None:
    try:
        return _count(schema)
    except Exception:
        return None


def _count(schema: Row) -> _Stored:
    """Count each serialized definition once, separately from its uses."""
    raw = json.dumps(schema, ensure_ascii=False, separators=(",", ":")).encode()
    lengths = []
    branches = regex_depth = bits = 0
    alternations = 0
    nodes = [schema]
    while nodes:
        node = nodes.pop()
        if isinstance(node, dict):
            if isinstance(node.get("pattern"), str):
                lengths.append(len(node["pattern"].encode()))
                # Neither frozen emitter uses escaped bars or bars in classes.
                alternations += node["pattern"].count("|")
                regex = measure(node["pattern"])
                branches += regex.branches
                regex_depth = max(regex_depth, regex.depth)
                bits = max(bits, regex.bits)
            nodes.extend(node.values())
        elif isinstance(node, list):
            nodes.extend(node)
    # Bound choices along one nested path, never multiply unrelated fields.
    # This is not a count of strings accepted by the regex or a model cost.
    widest = bound = 0
    stack = [(schema, 1, 0)]
    while stack:
        part, paths, depth = stack.pop()
        if depth > 32:
            raise ValueError("Unbounded diagnostic path.")
        if "$ref" in part:
            stack.append((schema["$defs"][part["$ref"][8:]], paths, depth + 1))
            continue
        options = part.get("anyOf", ())
        width = max(len(options), len(part.get("enum", ())))
        if width:
            widest = max(widest, width)
            paths *= width
            bound = max(bound, paths)
        for child in (*options, *part.get("properties", {}).values()):
            stack.append((child, paths, depth + 1))
        if "items" in part:
            stack.append((part["items"], paths, depth + 1))
    return _Stored(
        len(raw),
        len(schema["$defs"]),
        len(lengths),
        max(lengths, default=0),
        sum(lengths),
        alternations,
        widest,
        bound,
        branches,
        regex_depth,
        bits,
    )


def panel_request_metrics(body: bytes) -> dict[str, int | str]:
    """Use only the observed SDK wire. Never emit ids, choices, or schema text."""
    from .experiment_panel_preflight import _expanded, _schema

    try:
        if not 0 < len(body) <= blind_wire.POLICY.limit:
            return {}
        wire = json.loads(body)
        if wire["instructions"] != template()["instructions"]:
            return {}
        schema = wire["text"]["format"]["schema"]
        fields, choices, nesting = _schema(schema, choice=True, inline=True)
        stored = _count(schema)
        return {
            "format": "blocks",
            "body_bytes": len(body),
            "schema_bytes": stored.schema_bytes,
            "definitions": stored.definitions,
            "patterns": stored.patterns,
            "longest_pattern_bytes": stored.longest,
            "pattern_bytes": stored.pattern_bytes,
            "alternations": stored.alternations,
            "field_choices": stored.field_choices,
            "path_bound": stored.path_bound,
            "regex_branches": stored.regex_branches,
            "regex_depth": stored.regex_depth,
            "regex_bits": stored.regex_bits,
            "expanded_bytes": len(_expanded(schema).encode()),
            "expanded_fields": fields,
            "expanded_choices": choices,
            "choice_depth": nesting,
        }
    except Exception:
        return {}


def _minimal(doc: Row) -> Row:
    """Remove all text. Only set intersections and a contrary flag matter."""
    codes: dict[str, str] = {}

    def link(row: Row) -> Row:
        refs = [codes.setdefault(k, f"S{len(codes) + 1}") for k in row["supporting"]]
        return {"id": row["id"], "supporting": refs}

    def side(key: str) -> list[Row]:
        return [
            {
                "language": ed["language"],
                "sections": [
                    {"paragraphs": [link(p) for p in section["paragraphs"]]}
                    for section in ed["sections"]
                ],
            }
            for ed in doc[key]
        ]

    return {
        "packet": doc["packet"],
        "language": doc["language"],
        "rubric": [
            {**link(u), "contrary": ["C"] if u["contrary"] else []}
            for u in doc["rubric"]
        ],
        "left": side("left"),
        "right": side("right"),
    }


@dataclass(frozen=True, repr=False, slots=True)
class Unit:
    first: int
    largest: int
    pin: str
    document: str

    def projection(self) -> str:
        return self.pin + "\n" + self.document

    def receipt(self) -> tuple[str, int, int, Row, None]:
        binding = sha256(self.document.encode()).hexdigest()
        info = {"size": self.largest, "binding": binding}
        return "blocks_verified", self.first, 6, info, None


type ReceiptRule = Literal[
    "receipt_missing",
    "receipt_duplicate",
    "receipt_binding",
    "receipt_digest",
    "receipt_invalid",
]


class ReceiptError(PermissionError):
    """Preserve a fail-closed refusal without calling it a rights failure."""

    def __init__(self, code: ReceiptRule) -> None:
        self.code = code
        super().__init__("Unverified comparison receipt.")


def _receipt(unit: Unit, rows: tuple[Frame, ...], seen: set[int]) -> None:
    if not rows:
        raise ReceiptError("receipt_missing")
    if len(rows) != 1:
        raise ReceiptError("receipt_duplicate")
    if type(rows[0]) is not tuple or len(rows[0]) != 5:
        raise ReceiptError("receipt_invalid")
    name, first, count, fields, body = rows[0]
    if name != "blocks_verified" or body is not None or type(first) is not int:
        raise ReceiptError("receipt_invalid")
    if first in seen:
        raise ReceiptError("receipt_duplicate")
    if first != unit.first or type(count) is not int or count != 6:
        raise ReceiptError("receipt_binding")
    if (
        type(fields) is not dict
        or fields.keys() != {"size", "binding"}
        or type(fields["size"]) is not int
        or fields["size"] != unit.largest
    ):
        raise ReceiptError("receipt_binding")
    if rows[0] != unit.receipt():
        raise ReceiptError("receipt_digest")
    seen.add(first)


def attest(
    units: tuple[Unit, ...],
    read: Callable[[str], tuple[Frame, ...]],
    clock: Callable[[], datetime],
    until: datetime,
) -> None:
    """Each SQL call has its own 5s cap. The observation expires only once."""
    expected = tuple(range(4, 37, 3))
    starts = tuple(u.first for u in units)
    if len(set(starts)) != len(starts):
        raise ReceiptError("receipt_duplicate")
    if len(starts) < len(expected):
        raise ReceiptError("receipt_missing")
    if starts != expected:
        raise ReceiptError("receipt_binding")
    seen: set[int] = set()
    for unit in units:
        if clock() >= until:
            raise TimeoutError("Expired comparison.")
        _receipt(unit, read(unit.projection()), seen)
    if clock() >= until:
        raise TimeoutError("Expired comparison.")


@dataclass(repr=False, slots=True)
class Comparison:
    """Not a ballot or a credential. Only used within one preview call."""

    candidates: list[Row] = field(default_factory=list)
    sizes: list[tuple[int, int]] = field(default_factory=list)
    prior: list[Shape] = field(default_factory=list)
    revised: list[Shape] = field(default_factory=list)
    baseline_specs: list[_Stored | None] = field(default_factory=list)
    candidate_specs: list[_Stored | None] = field(default_factory=list)

    limits: list[tuple[int, int, int, int]] = field(default_factory=list)

    def check_limits(self, cost: ResearchCostPolicy, envelope: Row) -> None:
        """Verify both formats against the provider bound without estimating usage."""
        revised = (
            envelope["model"],
            envelope["truncation"],
            envelope["max_output_tokens"],
        )
        incoming, outgoing = cost.input_ceiling, cost.output_limit("synthesis")
        margin = LUNA_CONTEXT - incoming - outgoing
        if (
            revised != (cost.model, "disabled", outgoing)
            or incoming != LUNA_MAX_INPUT
            or outgoing > LUNA_MAX_OUTPUT
            or margin < 0
        ):
            raise ValueError("Different comparison limits.")
        self.limits.append((incoming, outgoing, margin, cost.reserve("synthesis")))

    def record(
        self, original: Row, envelope: Row, doc: Row, old: Shape, new: Shape
    ) -> None:
        # Use the same fixed-width operation and recompute only its old digest.
        keys = ("model", "truncation", "max_output_tokens")
        if any(original[k] != envelope[k] for k in keys):
            raise ValueError("Different comparison limits.")
        metadata = envelope["metadata"]
        baseline = {
            **original,
            "metadata": {**metadata, "gml_request_sha256": digest(original)},
        }
        try:
            size = len(blind_wire.request_body(envelope))
        except blind_wire.BlindWireError as exc:
            exc.comparison_side = "candidate"
            raise
        try:
            prior_size = len(blind_wire.request_body(baseline))
        except blind_wire.BlindWireError as exc:
            exc.comparison_side = "baseline"
            raise
        self.sizes.append((prior_size, size))
        self.prior.append(old)
        self.revised.append(new)
        self.baseline_specs.append(_stored(original["text"]["format"]["schema"]))
        self.candidate_specs.append(_stored(envelope["text"]["format"]["schema"]))
        # Serialize with the SDK twice. The second wire has no research text.
        # An independently encoded string must account for the entire delta.
        shell = blind_wire.request_body({**envelope, "input": ""})
        n = len(json.dumps(envelope["input"], ensure_ascii=False).encode("utf-8"))
        if len(shell) + n - 2 != size:
            raise ValueError("Inconsistent blind input encoding.")
        self.candidates.append(
            dict(doc=_minimal(doc), input_bytes=n, wire=json.loads(shell), size=size)
        )

    def binding(self, pin: str, *, renewed: bool = False) -> tuple[Unit, ...]:
        """One ordered pair per operation. Bind each complete unit separately."""
        if len(self.candidates) != 66 or len(pin) != 64:
            raise ValueError("Incomplete comparison.")
        units = []
        operations: set[str] = set()
        hashes: set[str] = set()
        for index in range(0, 66, 6):
            first = 4 + index // 2
            group = self.candidates[index : index + 6]
            for n, candidate in enumerate(group):
                metadata = candidate["wire"]["metadata"]
                op = metadata["gml_operation_id"]
                if n % 2 == 0:
                    operations.add(op)
                elif op != group[n - 1]["wire"]["metadata"]["gml_operation_id"]:
                    raise ValueError("Changed comparison operation.")
                hashes.add(metadata["gml_request_sha256"])
            document = json.dumps(
                dict(
                    version="independent-panel-v6e"
                    if renewed
                    else "independent-panel-v6d",
                    format=FORMAT_PIN,
                    sdk=blind_wire.SDK_VERSION,
                    limit=blind_wire.POLICY.limit,
                    first=first,
                    candidates=group,
                ),
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
            units.append(Unit(first, max(x["size"] for x in group), pin, document))
        if len(operations) != 33 or len(hashes) != 66:
            raise ValueError("Overlapping comparison.")
        return tuple(units)

    def summary(self) -> Summary:
        if (
            len(self.sizes) != 66
            or len(self.prior) != 66
            or len(self.revised) != 66
            or len(self.baseline_specs) != 66
            or len(self.candidate_specs) != 66
            or any(a <= 0 or b <= 0 for a, b in self.sizes)
            or len(self.limits) != 66
            or len(set(self.limits)) != 1
        ):
            raise ValueError("Incomplete orientation check.")
        shapes = list(zip(self.prior, self.revised, strict=True))
        expanded = [(a.expanded, b.expanded) for a, b in shapes]
        nesting = [(a.nesting, b.nesting) for a, b in shapes]
        if any(a <= 0 or b <= 0 for a, b in expanded) or any(
            a < 0 or b < 0 for a, b in nesting
        ):
            raise ValueError("Invalid comparison shape.")
        delta = [b - a for a, b in self.sizes]
        expanded_growth, expanded_ratio, zeros, appeared = _growth(expanded)
        nesting_growth, nesting_ratio, empty, emerged = _growth(nesting)
        if expanded_growth is None or expanded_ratio is None or nesting_growth is None:
            raise ValueError("Incomplete shape comparison.")
        prior = [s for s in self.baseline_specs if s is not None]
        revised = [s for s in self.candidate_specs if s is not None]
        measured = [
            (old, new)
            for old, new in zip(self.baseline_specs, self.candidate_specs, strict=True)
            if old is not None and new is not None
        ]
        return Summary(
            len(delta),
            sum(d > 0 for d in delta),
            max(0, max(delta)),
            max(a for a, _ in self.sizes),
            max(x.fields for x in self.prior),
            max(x.fields for x in self.revised),
            max(x.alternatives for x in self.prior),
            max(x.alternatives for x in self.revised),
            max(x.nesting for x in self.prior),
            max(x.nesting for x in self.revised),
            max(x.expanded for x in self.prior),
            max(x.expanded for x in self.revised),
            min(
                a.expanded - b.expanded
                for a, b in zip(self.prior, self.revised, strict=True)
            ),
            max((x.schema_bytes for x in prior), default=None),
            max((x.schema_bytes for x in revised), default=None),
            max((x.definitions for x in prior), default=None),
            max((x.definitions for x in revised), default=None),
            max((x.patterns for x in prior), default=None),
            max((x.patterns for x in revised), default=None),
            max((x.longest for x in prior), default=None),
            max((x.longest for x in revised), default=None),
            max((x.pattern_bytes for x in prior), default=None),
            max((x.pattern_bytes for x in revised), default=None),
            max((x.alternations for x in prior), default=None),
            max((x.alternations for x in revised), default=None),
            max((x.field_choices for x in prior), default=None),
            max((x.field_choices for x in revised), default=None),
            max((x.path_bound for x in prior), default=None),
            max((x.path_bound for x in revised), default=None),
            max((x.regex_branches for x in prior), default=None),
            max((x.regex_branches for x in revised), default=None),
            max((x.regex_depth for x in prior), default=None),
            max((x.regex_depth for x in revised), default=None),
            max((x.regex_bits for x in prior), default=None),
            max((x.regex_bits for x in revised), default=None),
            len(prior),
            len(revised),
            len(measured),
            sum(b.definitions > a.definitions for a, b in measured),
            sum(b.longest > a.longest for a, b in measured),
            sum(b.pattern_bytes > a.pattern_bytes for a, b in measured),
            sum(b.alternations > a.alternations for a, b in measured),
            sum(b.field_choices > a.field_choices for a, b in measured),
            sum(b.path_bound > a.path_bound for a, b in measured),
            sum(b.regex_branches > a.regex_branches for a, b in measured),
            sum(b.regex_depth > a.regex_depth for a, b in measured),
            sum(b.regex_bits > a.regex_bits for a, b in measured),
            len(self.limits),
            *self.limits[0],
            max(_ratio_milli(a, b) for a, b in self.sizes),
            *_growth([(a.pattern_bytes, b.pattern_bytes) for a, b in measured]),
            *_growth([(a.regex_branches, b.regex_branches) for a, b in measured]),
            *_growth([(a.regex_depth, b.regex_depth) for a, b in measured]),
            *_growth([(a.regex_bits, b.regex_bits) for a, b in measured]),
            body_max_reduction=max(0, -min(delta)),
            expanded_max_reduction=max(0, max(a - b for a, b in expanded)),
            expanded_grew=sum(a < b for a, b in expanded),
            expanded_max_growth=expanded_growth,
            expanded_max_ratio_milli=expanded_ratio,
            expanded_zero_base=zeros,
            expanded_from_zero=appeared,
            nesting_max_reduction=max(0, max(a - b for a, b in nesting)),
            nesting_grew=sum(a < b for a, b in nesting),
            nesting_max_growth=nesting_growth,
            nesting_max_ratio_milli=nesting_ratio,
            nesting_zero_base=empty,
            nesting_from_zero=emerged,
        )

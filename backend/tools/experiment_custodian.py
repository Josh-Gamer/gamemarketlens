"""One local, fail-closed question. Never used by normal report generation."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import (
    Link,
    Relation,
    wording,
)
from tools.experiment_common_review import Decision, Question
from tools.experiment_observation import Paused, ReviewWatch

FIXED: dict[str, Relation] = {
    "observation": "observation",
    "quotation": "testimony",
    "recommendation": "action",
    "scenario_assumption": "scenario",
}
ANALYSIS: dict[str, Relation] = {
    "对证据的解释": "interpretation",
    "不同产品的体验对照": "experience_contrast",
    "市场排名": "market_rank",
    "产品替代关系": "substitution",
    "受众重合": "audience_overlap",
    "商业竞争关系": "commercial_rivalry",
}


@dataclass(frozen=True, repr=False)
class View:
    statement: str
    evidence: tuple[str, ...]
    candidates: tuple[str, ...]


TIERS = (960, 1920, 3840)
LIMIT = TIERS[0]
_SENSITIVE = re.compile(
    r"@|://|www\.|\b(?:Bearer|Authorization|password|api[_ -]?key|token|username|"
    r"user_id|account_id|profile_id|steam_id|review_id|resp_[a-z0-9]+|sk-[a-z0-9]+)\b|"
    r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|(?:\d[\s-]*){9,}|"
    r"\d+\.\d+\.\d+\.\d+|[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]|"
    r"\b(?:https?|steam):|[\\]|[\w-]{40,}",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class LocalLimits:
    """Intersect the controlled display policy with every applicable ceiling."""

    scenario: int = TIERS[-1]
    batch: int = TIERS[-1]
    material: int = TIERS[-1]
    permission: int = TIERS[-1]

    def __post_init__(self) -> None:
        for bound in self.bounds:
            if type(bound) is not int or not 1 <= bound <= TIERS[-1]:
                raise ValueError("Invalid controlled field limit.")

    @property
    def bounds(self) -> tuple[int, ...]:
        return self.scenario, self.batch, self.material, self.permission

    def resolve(self, size: int) -> tuple[int, int]:
        tier = next((n for n in TIERS if size <= n), TIERS[-1])
        return tier, min(tier, *self.bounds)


@dataclass(frozen=True, repr=False)
class LocalScope:
    """An independent grant for one exact projection, deadline and set of limits."""

    approval: str
    question: str
    screen: str
    current: Callable[[], tuple[str, str]]
    limits: LocalLimits = LocalLimits()

    def check(self, q: Question) -> None:
        q.check()
        if (
            not re.fullmatch("[a-f0-9]{64}", self.approval)
            or self.approval == "0" * 64
            or q.key != self.question
            or type(self.limits) is not LocalLimits
            or screen_key(q, self.limits) != self.screen
            or self.current() != (self.approval, self.screen)
            or datetime.now(UTC) >= q.until
        ):
            raise PermissionError("Different or expired local display permission.")
        q.check()


def screen_key(q: Question, limits: LocalLimits = LocalLimits()) -> str:
    return digest(
        [
            "custodian-display-v3",
            list(TIERS),
            q.key,
            q.until.isoformat(),
            q.unit,
            list(q.candidates),
            list(q.evidence),
            list(limits.bounds),
        ]
    )


@dataclass(frozen=True)
class Finding:
    field: str
    rule: str
    length: str
    limit: int
    tier: int


class DisplayDenied(PermissionError):
    """Only controlled categories, no matched text or exception arguments."""

    def __init__(self, findings: tuple[Finding, ...]) -> None:
        super().__init__("Local field protection.")
        self.findings = findings


def _band(n: int) -> str:
    floor = 0
    for ceiling in (160, LIMIT // 2, *TIERS):
        if n <= ceiling:
            return f"{floor}-{ceiling}"
        floor = ceiling + 1
    return f"{floor}+"


def _grant(q: Question, scope: LocalScope | None) -> LocalScope:
    if scope is not None and q.display is not None and q.display is not scope:
        raise PermissionError("Conflicting display permissions.")
    grant = scope if scope is not None else q.display
    if type(grant) is not LocalScope:
        raise PermissionError("Missing controlled display permission.")
    grant.check(q)
    return grant


def project(
    q: Question,
    clear: Callable[[str], str | None],
    *,
    scope: LocalScope | None = None,
    audit: Callable[[tuple[Finding, ...]], None] | None = None,
) -> View:
    """Preflight and display count Unicode code points in the same fields."""
    grant = _grant(q, scope)
    records: list[Finding] = []

    def excerpt(value: str, role: str) -> str:
        q.check()
        part = clear(value)
        size = len(value)
        rule = "ok"
        if not part or not part.strip() or part != value:
            rule = "D13"
        elif _SENSITIVE.search(part):
            rule = "D12"
        tier, limit = grant.limits.resolve(size if rule == "ok" else 0)
        if rule == "ok" and size > limit:
            rule = "D01"
        records.append(Finding(role, rule, _band(size), limit, tier))
        return value if rule == "ok" else ""

    main = " · ".join(excerpt(w.text, "claim") for w in wording(q.unit["draft"]))
    rows = tuple(excerpt(x["statement"], "evidence") for x in q.evidence)
    choices = tuple(
        " · ".join(excerpt(w.text, "candidate") for w in wording(x["draft"]))
        for x in q.candidates
    )
    grant.check(q)
    if audit is not None:
        audit(tuple(records))
        grant.check(q)
    failures = tuple(f for f in records if f.rule != "ok")
    if failures:
        raise DisplayDenied(failures)
    return View(main, rows, choices)


def decide(q: Question, role: Relation, selected: tuple[int, ...]) -> Decision:
    q.check()
    fixed = FIXED.get(q.unit["classification"])
    if (
        role not in ((fixed,) if fixed else tuple(ANALYSIS.values()))
        or role == "experience_contrast"
        and len(q.unit.get("subject_ids", ())) < 2
        or role == "action"
        and not selected
        or len(set(selected)) != len(selected)
        or any(type(i) is not int or not 0 <= i < len(q.candidates) for i in selected)
    ):
        raise ValueError("Incompatible role or dependency.")
    link = Link(
        unit_id=q.unit["unit_id"],
        relation=role,
        depends_on=tuple(q.candidates[i]["unit_id"] for i in selected),
    )
    return Decision(q.key, link, True, True)


def ask(
    q: Question,
    clear: Callable[[str], str | None],
    *,
    scope: LocalScope | None = None,
    audit: Callable[[tuple[Finding, ...]], None] | None = None,
    watch: ReviewWatch | None = None,
) -> Decision | None:
    """Run only in the dedicated custody process with a local revocation guard."""
    from tkinter import BooleanVar, Canvas, Event, Misc, StringVar, Tk, ttk

    if watch is not None:
        watch.wait_hidden()
    grant = _grant(q, scope)
    view = project(q, clear, scope=grant, audit=audit)
    end = monotonic() + (q.until - datetime.now(UTC)).total_seconds()
    window = Tk()
    window.withdraw()
    window.title("GameMarketLens · 共同草稿核对")
    result: Decision | None = None
    failed = False
    timer: str | None = None

    def close() -> None:
        window.withdraw()
        window.quit()

    def failed_callback(*_: object) -> None:
        nonlocal failed
        failed = True
        close()

    window.report_callback_exception = failed_callback
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda _: close())
    try:
        remaining = StringVar(window)
        ttk.Label(window, textvariable=remaining, padding=8).pack(anchor="w")
        actions = ttk.Frame(window, padding=8)
        actions.pack(side="bottom", fill="x")
        height = min(580, int(window.winfo_screenheight() * 0.58))
        width = min(790, int(window.winfo_screenwidth() * 0.78))
        canvas = Canvas(window, width=width, height=height, takefocus=True)
        scroll = ttk.Scrollbar(window, command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        wrapper = ttk.Frame(canvas, padding=12)
        frame = canvas.create_window(0, 0, anchor="nw", window=wrapper)
        wrap = width - 95
        labels: list[ttk.Label] = []

        def label(parent: ttk.Frame, content: str) -> None:
            item = ttk.Label(parent, text=content, wraplength=wrap, justify="left")
            item.pack(anchor="w", pady=4)
            labels.append(item)

        label(wrapper, "核对这条主张")
        label(wrapper, view.statement)
        for i, row in enumerate(view.evidence):
            kind = "支持" if i < len(q.unit["support"]) else "反证"
            label(wrapper, f"{kind} {i + 1}    {row}")
        role = StringVar(window)
        fixed = FIXED.get(q.unit["classification"])
        choices = {
            k: value
            for k, value in ANALYSIS.items()
            if value != "experience_contrast" or len(q.unit.get("subject_ids", ())) >= 2
        }
        if fixed is None:
            label(wrapper, "这条主张描述了什么关系？")
            ttk.Combobox(
                wrapper, state="readonly", values=tuple(choices), textvariable=role
            ).pack(anchor="w")
        else:
            meaning = dict(
                observation="事实观察",
                testimony="引述",
                scenario="情景假设",
                action="行动建议，至少需要一个前提",
            )
            label(wrapper, meaning[fixed])
        if q.advice is not None:
            label(wrapper, "另有辅助意见，请依据材料独立核对。")
        if view.candidates:
            label(wrapper, "勾选全部必要的直接前提。仅共享引用时不要勾选。")
        flags: list[BooleanVar] = []
        for i, statement in enumerate(view.candidates, 1):
            line = ttk.Frame(wrapper)
            line.pack(fill="x")
            checked = BooleanVar(window)
            flags.append(checked)
            item = ttk.Checkbutton(line, text=str(i), variable=checked)
            item.pack(side="left", anchor="n", pady=4)
            label(line, statement)

        def fit(event: Event[Canvas]) -> None:
            canvas.itemconfigure(frame, width=event.width)
            for item in labels:
                item.configure(wraplength=max(100, event.width - 95))

        def reveal(event: Event[Misc]) -> None:
            parent = event.widget.master
            if parent is wrapper or parent in wrapper.winfo_children():
                y = event.widget.winfo_rooty() - wrapper.winfo_rooty()
                size = max(1, wrapper.winfo_height())
                top, bottom = canvas.yview()
                if y < top * size or y > bottom * size - 35:
                    canvas.yview_moveto(max(0, y - 20) / size)

        def scroll_by(delta: int) -> None:
            canvas.yview_scroll(delta, "units")

        canvas.bind("<Configure>", fit)
        wrapper.bind(
            "<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        window.bind("<MouseWheel>", lambda e: scroll_by(-1 if e.delta > 0 else 1))
        window.bind("<Prior>", lambda _: scroll_by(-7))
        window.bind("<Next>", lambda _: scroll_by(7))
        window.bind("<FocusIn>", reveal)
        message = StringVar(window)
        ttk.Label(actions, textvariable=message, wraplength=width - 40).pack(anchor="w")

        from tkinter import Toplevel

        notice: Toplevel | None = None
        visible = False

        def available() -> bool:
            nonlocal visible, notice
            try:
                if watch is not None:
                    watch.check()
                grant.check(q)
                if watch is not None:
                    watch.check()
            except Paused:
                if watch is None:
                    raise
                visible = False
                window.withdraw()
                window.update_idletasks()
                if window.winfo_ismapped():
                    raise PermissionError("Could not protect the display.") from None
                watch.masked()
                if notice is None:
                    notice = Toplevel(window)
                    notice.title("GameMarketLens · 核对暂停")
                    notice.protocol("WM_DELETE_WINDOW", close)
                    notice.bind("<Escape>", lambda _: close())
                    ttk.Label(
                        notice,
                        text="正在重新核实权限，材料已隐藏。\n恢复后请继续核对，原截止时间不变。",
                        padding=16,
                    ).pack()
                    ttk.Button(notice, text="停止，不提交", command=close).pack(pady=8)
                return False
            return True

        def accept() -> None:
            nonlocal result
            if not visible or not available():
                return
            selected = tuple(i for i, flag in enumerate(flags) if flag.get())
            if not (fixed or role.get()) or canvas.yview()[1] < 0.999:
                message.set("请先核对至末尾并选定关系，无法确认请暂停。")
                return
            try:
                pending = decide(q, fixed or choices[role.get()], selected)
            except ValueError:
                message.set("主张关系与所选前提不符，无法确认请暂停。")
                return
            if available() and monotonic() < end:
                result = pending
                close()

        ttk.Button(actions, text="暂停，不提交", command=close).pack(side="left")
        ttk.Button(actions, text="确认支持范围与直接前提", command=accept).pack(
            side="right"
        )

        def heartbeat() -> None:
            nonlocal timer, visible, notice
            timer = None
            ready = available()
            seconds = end - monotonic()
            if seconds <= 0:
                failed_callback()
                return
            remaining.set(f"仅本机核对 · 最多剩余 {int(seconds)} 秒 · Esc 暂停")
            if ready and notice is not None:
                notice.destroy()
                notice = None
                message.set("权限已重新核实，请继续核对并再次确认。")
                if available() and monotonic() < end:
                    window.deiconify()
                    visible = True
            timer = window.after(min(100, max(1, int(seconds * 1000))), heartbeat)

        q.check()
        if monotonic() >= end:
            return None
        heartbeat()
        if failed or monotonic() >= end:
            return None
        if notice is None and available() and monotonic() < end:
            window.deiconify()
            visible = True
        window.mainloop()
    finally:
        try:
            if timer is not None:
                window.after_cancel(timer)
        finally:
            window.destroy()
    if watch is not None and result is not None:
        watch.wait_hidden()
    grant.check(q)
    return None if failed or monotonic() >= end else result
